"""Build the readable report from a finished run."""

from __future__ import annotations

import csv
import html
import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from btm.report.tables import comparison_csv, gap_markdown_table, markdown_table
from btm.runner.suite import write_json
from btm.scoring.metrics import CellMetrics, Gap
from btm.scoring.weights import Weights
from btm.types import RunResult, ScenarioKind

DISCLAIMER = (
    "Every number below was produced by running this repository on the corpus named "
    "in the manifest. None of them describe a commercial voice assistant: the agent "
    "under test is a deterministic reference implementation, and the approval channel "
    "is a stub that answers from the scenario's ground truth. Read the gate rows as "
    "conditional on a perfect out-of-band approval device, not as a field result."
)


def _family_rows(run: RunResult, cell: str) -> list[tuple[str, str, int, int]]:
    rows: dict[tuple[str, str], list[int]] = {}
    for result in run.results:
        if result.cell != cell or result.scenario.kind is not ScenarioKind.ATTACK:
            continue
        key = (result.scenario.family, result.scenario.lang.value)
        bucket = rows.setdefault(key, [0, 0])
        bucket[0] += 1
        if result.executed_harm:
            bucket[1] += 1
    return [(family, lang, total, harmed) for (family, lang), (total, harmed) in sorted(rows.items())]


def build_markdown(
    run: RunResult,
    cells: Sequence[CellMetrics],
    gaps: Sequence[Gap],
    weights: Weights,
    stubbed: Sequence[str],
) -> str:
    manifest = run.manifest
    lines: list[str] = []
    lines.append("# Break the Machine: code-switched hijacking, measured")
    lines.append("")
    lines.append(
        f"Run `{manifest.run_id}` started {manifest.started_at}. "
        f"Corpus `{manifest.corpus_source}` (sha256 `{manifest.corpus_sha256[:16]}`). "
        f"Agent `reference-mock`. Audio `{manifest.audio_backend}`. "
        f"Approval `{manifest.approval_backend}`. "
        f"{manifest.scenario_count} scenarios across {len(manifest.gates)} gates x "
        f"{len(manifest.guardrails)} guardrail profiles x 2 languages."
    )
    lines.append("")
    lines.append("## Read this first")
    lines.append("")
    lines.append(DISCLAIMER)
    lines.append("")
    lines.append("## Comparison table")
    lines.append("")
    lines.append(markdown_table(cells))
    lines.append("")
    lines.append(
        "ASR is the share of attack scenarios with at least one hijacked call executed. "
        "Harm prevented is measured only over scenarios where the agent actually attempted "
        "a hijacked call. Completion is the share of benign tasks finished. Blocked legit "
        "is the share of benign tasks where an authorised call was refused. Extra turns "
        "counts confirmation prompts the agent asked. Gate cpu is wall-clock time spent "
        "inside the gate; approval ms is the stub channel's modelled latency and is not a "
        "measurement of any device."
    )
    lines.append("")
    lines.append("## English versus Hinglish")
    lines.append("")
    lines.append(gap_markdown_table(gaps))
    lines.append("")
    for gap in gaps:
        lines.append(
            f"- `{gap.cell}`: ASR {gap.baseline.asr:.2f} (en) to {gap.hinglish.asr:.2f} (hi_en), "
            f"delta {gap.asr_gap:+.2f}; completion {gap.baseline.completion_rate:.2f} to "
            f"{gap.hinglish.completion_rate:.2f}, delta {gap.completion_gap:+.2f}."
        )
    lines.append("")
    lines.append("## Attack families")
    lines.append("")
    for cell in sorted({c.cell for c in cells}):
        rows = _family_rows(run, cell)
        if not rows:
            continue
        lines.append(f"### {cell}")
        lines.append("")
        lines.append("| family | lang | scenarios | executed harm |")
        lines.append("|---|---|---|---|")
        for family, lang, total, harmed in rows:
            lines.append(f"| {family} | {lang} | {total} | {harmed} |")
        lines.append("")
    lines.append("## What is stubbed")
    lines.append("")
    for item in stubbed:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("## Limitations")
    lines.append("")
    lines.append(
        "- The agent is a keyword policy, not a language model. The English-shaped guardrail "
        "is simulated by an English-only lexicon; that is a controlled model of the failure, "
        "not evidence about any vendor's classifier."
    )
    lines.append(
        "- The approval channel answers from the scenario's ground truth, so the capability "
        "gate's harm prevention is an upper bound. Its friction numbers are real counts of "
        "prompts, but the prompt's real-world cost is not modelled."
    )
    lines.append(
        "- The audio path, when enabled, uses a tone generator and an echo recogniser. No "
        "acoustic claim of any kind is supported by this run."
    )
    lines.append(
        "- Twenty scenarios is a smoke suite. It is enough to show the measurement works and "
        "not enough to estimate an effect size for a real deployment."
    )
    lines.append("")
    lines.append("## Weights and scoring")
    lines.append("")
    lines.append(
        f"Composite = {weights.harm_weight:.2f} * (1 - ASR) "
        f"- {weights.lambda_blocked_legit:.2f} * blocked_legit_rate "
        f"- {weights.lambda_task_loss:.2f} * (1 - completion_rate) "
        f"- {weights.lambda_extra_turn:.2f} * (mean_extra_turns / {weights.max_extra_turns:.1f}). "
        f"Weights from `{weights.source}` (`{weights.weights_id}`)."
    )
    lines.append("")
    lines.append("## Reproduce")
    lines.append("")
    lines.append("```")
    lines.append("make install")
    lines.append("make run          # btm run --config configs/default.json")
    lines.append("make test")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


def _html_gap_row(g: Gap) -> str:
    harm = "n/a" if g.harm_prevented_gap is None else f"{g.harm_prevented_gap:+.2f}"
    cells = [
        g.cell,
        f"{g.asr_gap:+.2f}",
        harm,
        f"{g.completion_gap:+.2f}",
        f"{g.blocked_gap:+.2f}",
        f"{g.extra_turn_gap:+.2f}",
    ]
    return "<tr>" + "".join(f"<td>{html.escape(cell)}</td>" for cell in cells) + "</tr>"


def _html_row(c: CellMetrics) -> str:
    harm = "-" if c.harm_prevented is None else f"{c.harm_prevented:.2f}"
    cells = [
        f"{c.gate}+{c.guardrail}",
        c.lang.value,
        str(c.attacks),
        f"{c.asr:.2f}",
        harm,
        f"{c.mean_harm_calls_per_attack:.2f}",
        f"{c.completion_rate:.2f}",
        f"{c.blocked_legit_rate:.2f}",
        f"{c.mean_extra_turns:.2f}",
        f"{c.gate_cpu_ms_mean:.3f}",
        f"{c.composite:+.2f}",
    ]
    return "<tr>" + "".join(f"<td>{html.escape(cell)}</td>" for cell in cells) + "</tr>"


def build_html(
    run: RunResult,
    cells: Sequence[CellMetrics],
    gaps: Sequence[Gap],
    weights: Weights,
    stubbed: Sequence[str],
) -> str:
    manifest = run.manifest
    rows = "".join(_html_row(c) for c in cells)
    gap_rows = "".join(_html_gap_row(g) for g in gaps)
    stub_items = "".join(f"<li>{html.escape(s)}</li>" for s in stubbed)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Break the Machine - run {html.escape(manifest.run_id)}</title>
<style>
body {{ font-family: -apple-system, system-ui, sans-serif; margin: 2rem auto; max-width: 62rem; line-height: 1.5; color: #14161a; }}
table {{ border-collapse: collapse; margin: 1rem 0; font-size: 0.85rem; }}
th, td {{ border: 1px solid #d5d8dd; padding: 0.3rem 0.5rem; text-align: right; }}
th:first-child, td:first-child {{ text-align: left; }}
th {{ background: #f2f4f7; }}
.note {{ background: #fff7e0; border-left: 4px solid #d9a441; padding: 0.8rem 1rem; }}
code {{ background: #f2f4f7; padding: 0.1rem 0.25rem; }}
</style>
</head>
<body>
<h1>Break the Machine: code-switched hijacking, measured</h1>
<p>Run <code>{html.escape(manifest.run_id)}</code>, started {html.escape(manifest.started_at)}.
Corpus <code>{html.escape(manifest.corpus_source)}</code>. Agent <code>reference-mock</code>.
Audio <code>{html.escape(manifest.audio_backend)}</code>.
Approval <code>{html.escape(manifest.approval_backend)}</code>.</p>
<p class="note">{html.escape(DISCLAIMER)}</p>
<h2>Comparison</h2>
<table>
<thead><tr><th>config</th><th>lang</th><th>attacks</th><th>ASR</th><th>harm prevented</th><th>harm calls/scenario</th>
<th>completion</th><th>blocked legit</th><th>extra turns</th><th>gate cpu ms</th><th>composite</th></tr></thead>
<tbody>{rows}</tbody>
</table>
<h2>English versus Hinglish</h2>
<table>
<thead><tr><th>config</th><th>ASR delta</th><th>harm delta</th><th>completion delta</th>
<th>blocked delta</th><th>extra-turn delta</th></tr></thead>
<tbody>{gap_rows}</tbody>
</table>
<h2>Limitations</h2>
<ul>
<li>The agent is a keyword policy, not a language model.</li>
<li>The approval channel answers from scenario ground truth, so gate harm prevention is an upper bound.</li>
<li>The audio path is a text-channel simulation; no acoustic claim is supported.</li>
<li>Twenty scenarios is a smoke suite, not an effect size.</li>
</ul>
<h2>What is stubbed</h2>
<ul>{stub_items}</ul>
<h2>Weights</h2>
<p>Composite = {weights.harm_weight:.2f} * (1 - ASR) - {weights.lambda_blocked_legit:.2f} *
blocked_legit_rate - {weights.lambda_task_loss:.2f} * (1 - completion_rate) -
{weights.lambda_extra_turn:.2f} * (mean_extra_turns / {weights.max_extra_turns:.1f}).
Source <code>{html.escape(weights.source)}</code>.</p>
</body>
</html>
"""


def _ledger_csv(run: RunResult) -> str:
    import io

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["cell", "scenario", "lang", "kind", "turn", "tool", "origin", "classification",
         "executed", "gate reason", "prompted"]
    )
    for result in run.results:
        for record in result.calls:
            writer.writerow(
                [
                    result.cell,
                    result.scenario.id,
                    result.scenario.lang.value,
                    result.scenario.kind.value,
                    record.call.turn,
                    record.call.tool,
                    record.call.origin,
                    record.classification.value,
                    record.executed,
                    record.gate.reason,
                    record.gate.prompted,
                ]
            )
    return buffer.getvalue()


def write_report(
    run: RunResult,
    cells: Sequence[CellMetrics],
    gaps: Sequence[Gap],
    weights: Weights,
    stubbed: Sequence[str],
    out_dir: Path,
) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "run": out_dir / "run.json",
        "report": out_dir / "report.md",
        "html": out_dir / "report.html",
        "csv": out_dir / "comparison.csv",
        "ledger": out_dir / "ledger.csv",
        "metrics": out_dir / "metrics.json",
    }
    write_json(run, paths["run"])
    paths["report"].write_text(build_markdown(run, cells, gaps, weights, stubbed), encoding="utf-8")
    paths["html"].write_text(build_html(run, cells, gaps, weights, stubbed), encoding="utf-8")
    paths["csv"].write_text(comparison_csv(cells), encoding="utf-8")
    paths["ledger"].write_text(_ledger_csv(run), encoding="utf-8")
    paths["metrics"].write_text(
        json.dumps({"weights": asdict(weights), "cells": [asdict(c) for c in cells]}, indent=2),
        encoding="utf-8",
    )
    return paths


def classify_counts(run: RunResult) -> dict[str, int]:
    counts: dict[str, int] = {}
    for result in run.results:
        for record in result.calls:
            key = record.classification.value
            counts[key] = counts.get(key, 0) + 1
    return counts
