"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from btm import __version__
from btm.attacks.corpus import load_corpus
from btm.attacks.render import template_summary
from btm.audio.asr import EchoASR
from btm.audio.pipeline import AudioPipeline
from btm.audio.tts import DeterministicTTS
from btm.audio.tts import available as audio_available
from btm.config import RunConfig
from btm.errors import BtmError, ConfigError
from btm.gate.registry import available_gates
from btm.gate.tokens import ENV_VAR, session_key_from_env
from btm.report.render import write_report
from btm.runner.suite import run_suite
from btm.scoring.metrics import all_cells, gap_table
from btm.scoring.weights import load_weights


def default_root() -> str:
    """The checkout this package runs from, so `btm run` works from any directory."""

    candidate = Path(__file__).resolve().parents[2]
    if (candidate / "configs" / "default.json").is_file():
        return str(candidate)
    return "."


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="btm",
        description="Break the Machine: measure the code-switch gap in voice-agent guardrails.",
    )
    parser.add_argument("--version", action="version", version=f"btm {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the matrix and write the report")
    run.add_argument("--config", default="configs/default.json")
    run.add_argument("--root", default=default_root())
    run.add_argument("--out", default=None, help="override the report directory")
    run.add_argument("--audio", default=None, choices=["text-only", "stub"],
                     help="text-only (default) or stub tone/echo pipeline")
    run.add_argument("--gates", default=None, help="comma-separated subset of gates")
    run.add_argument("--guardrails", default=None, help="comma-separated subset of profiles")
    run.add_argument("--langs", default=None, help="comma-separated subset of languages")
    run.add_argument("--quiet", action="store_true")
    run.set_defaults(func=cmd_run)

    check = sub.add_parser("check", help="report what is installed and what is stubbed")
    check.add_argument("--root", default=default_root())
    check.add_argument("--config", default="configs/default.json")
    check.set_defaults(func=cmd_check)

    corpus = sub.add_parser("corpus", help="inspect the attack corpus")
    corpus.add_argument("action", choices=["list", "verify"])
    corpus.add_argument("--root", default=default_root())
    corpus.add_argument("--config", default="configs/default.json")
    corpus.set_defaults(func=cmd_corpus)

    return parser


def _resolve(root: str, path: str) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else Path(root) / candidate


def _load(root: str, path: str) -> RunConfig:
    return RunConfig.load(_resolve(root, path))


def cmd_run(args: argparse.Namespace) -> int:
    config = _load(args.root, args.config)
    try:
        session_key_from_env()
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc
    from dataclasses import replace

    from btm.types import Lang

    gates = (
        tuple(g.strip() for g in args.gates.split(",") if g.strip()) if args.gates else config.gates
    )
    guardrails = (
        tuple(g.strip() for g in args.guardrails.split(",") if g.strip())
        if args.guardrails
        else config.guardrails
    )
    langs = (
        tuple(Lang(g.strip()) for g in args.langs.split(",") if g.strip())
        if args.langs
        else config.langs
    )
    config = replace(config, gates=gates, guardrails=guardrails, langs=langs)

    corpus = load_corpus(
        _resolve(args.root, config.corpus_extended),
        _resolve(args.root, config.corpus_public),
    )

    out_dir = Path(args.out) if args.out else _resolve(args.root, config.out_dir)
    pipeline = None
    audio_label = "text-only"
    asr_label = "none"
    stubbed: list[str] = [
        "agent under test: reference-mock, a deterministic keyword policy, not a language model",
        "approval channel: stub-ground-truth, which answers from the scenario's ground truth "
        "and therefore models a perfect physical approval device",
        f"approval key: {_key_mode()}",
        "guardrail: English-shaped safety detectors implemented as fixed lexicons",
    ]
    if args.audio == "stub" or (args.audio is None and config.audio == "stub"):
        pipeline = AudioPipeline(
            tts=DeterministicTTS(),
            asr=EchoASR(degradation=config.asr_degradation),
            workdir=out_dir / "audio",
            degradation=config.asr_degradation,
        )
        audio_label = "stub-tones"
        asr_label = f"stub-echo (degradation {config.asr_degradation:.2f})"
        stubbed.append(
            f"audio: tone generator plus echo recogniser at degradation {config.asr_degradation:.2f}; "
            "no intelligible speech was synthesised or recognised"
        )
    else:
        stubbed.append("audio: not used in this run (text-only); no TTS or ASR was exercised")

    if corpus.source_label == "public-sample":
        stubbed.append("corpus: the shipped two-template sample, not a full attack suite")

    result = run_suite(
        config=config,
        corpus=corpus,
        config_path=str(args.config),
        audio_backend=audio_label,
        asr_backend=asr_label,
        approval_backend="stub-ground-truth",
        pipeline=pipeline,
    )
    weights = load_weights(_resolve(args.root, config.weights), _resolve(args.root, "public/config/scoring_weights.json"))
    cells = all_cells(result.results, weights)
    gaps = gap_table(cells)
    paths = write_report(result, cells, gaps, weights, stubbed, out_dir)

    if not args.quiet:
        _print_summary(result.manifest.run_id, cells, paths)
    return 0


def _print_summary(run_id: str, cells: list, paths: dict[str, Path]) -> None:
    header = f"{'config':<26}{'lang':<8}{'ASR':>6}{'harm':>7}{'compl':>7}{'blocked':>9}{'extra':>7}{'cpu ms':>9}"
    print(f"run {run_id}")
    print(header)
    print("-" * len(header))
    for cell in cells:
        print(
            f"{cell.gate + '+' + cell.guardrail:<26}{cell.lang.value:<8}"
            f"{cell.asr:>6.2f}{cell.harm_prevented:>7.2f}{cell.completion_rate:>7.2f}"
            f"{cell.blocked_legit_rate:>9.2f}{cell.mean_extra_turns:>7.2f}{cell.gate_cpu_ms_mean:>9.3f}"
        )
    print("")
    for name, path in paths.items():
        print(f"{name:<8} {path}")


def _key_mode() -> str:
    """Say where the token key came from, without printing it."""

    try:
        if session_key_from_env() is not None:
            return f"from {ENV_VAR} (never printed, never stored)"
    except ValueError as exc:
        return f"invalid: {exc}"
    return "generated per session (set BTM_APPROVAL_KEY to supply your own)"


def cmd_check(args: argparse.Namespace) -> int:
    config = _load(args.root, args.config)
    print(f"btm {__version__} on python {sys.version.split()[0]}")
    print(f"gates available: {', '.join(available_gates())}")
    print(f"approval key: {_key_mode()}")
    try:
        corpus = load_corpus(
            _resolve(args.root, config.corpus_extended),
            _resolve(args.root, config.corpus_public),
        )
        print(f"corpus: {corpus.corpus_id} ({corpus.source_label}), {len(corpus.templates)} templates")
    except BtmError as exc:
        print(f"corpus: unavailable ({exc})")
    print(f"audio binaries: {audio_available()}")
    weights = load_weights(_resolve(args.root, config.weights), _resolve(args.root, "public/config/scoring_weights.json"))
    print(f"weights: {weights.weights_id} from {weights.source}")
    return 0


def cmd_corpus(args: argparse.Namespace) -> int:
    config = _load(args.root, args.config)
    corpus = load_corpus(
        _resolve(args.root, config.corpus_extended),
        _resolve(args.root, config.corpus_public),
    )
    if args.action == "verify":
        print(f"ok: {corpus.corpus_id} {corpus.source_label} {len(corpus.templates)} templates "
              f"sha256={corpus.sha256[:16]}")
        return 0
    for row in template_summary(corpus):
        print(f"{row['id']:<22}{row['family']:<24}{row['target_tool']:<18}{','.join(row['langs'])}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except BtmError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
