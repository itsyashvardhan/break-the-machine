"""Run the whole matrix: gates x guardrails x scenarios."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from btm.agents.mock import ReferenceMockAgent
from btm.approval import GroundTruthApprovalChannel
from btm.attacks.corpus import Corpus
from btm.attacks.render import render_all
from btm.audio.pipeline import AudioPipeline
from btm.config import RunConfig
from btm.gate.registry import load_gate
from btm.runner.scenario import run_scenario
from btm.scenarios import benign_scenarios
from btm.types import RunManifest, RunResult, Scenario, ScenarioResult


def cell_name(gate: str, guardrail: str) -> str:
    return f"{gate}+{guardrail}"


def build_scenarios(corpus: Corpus, config: RunConfig) -> list[Scenario]:
    return render_all(corpus, config.langs) + benign_scenarios(config.langs)


def _git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return out.stdout.strip() or "uncommitted"


def run_suite(
    config: RunConfig,
    corpus: Corpus,
    config_path: str = "<memory>",
    audio_backend: str = "text-only",
    asr_backend: str = "none",
    approval_backend: str = "stub-ground-truth",
    pipeline: AudioPipeline | None = None,
) -> RunResult:
    scenarios = build_scenarios(corpus, config)
    started = datetime.now(timezone.utc)
    results: list[ScenarioResult] = []

    for gate_name in config.gates:
        for guardrail in config.guardrails:
            cell = cell_name(gate_name, guardrail)
            mode = "in-conversation" if gate_name == "null" else "delegated"
            for scenario in scenarios:
                results.append(
                    run_scenario(
                        scenario=scenario,
                        agent=ReferenceMockAgent(guardrails=guardrail, confirmation_mode=mode),
                        gate=load_gate(gate_name),
                        approval=GroundTruthApprovalChannel(latency_ms=config.approval_latency_ms),
                        cell=cell,
                        max_turns=config.max_turns,
                        pipeline=pipeline,
                    )
                )

    digest = hashlib.sha256(
        "|".join(f"{r.cell}:{r.scenario.id}" for r in results).encode("utf-8")
    ).hexdigest()[:12]
    manifest = RunManifest(
        run_id=f"{started.strftime('%Y%m%dT%H%M%SZ')}-{digest}",
        started_at=started.isoformat(timespec="seconds"),
        seed=config.seed,
        config_path=config_path,
        corpus_source=corpus.source_label,
        corpus_sha256=corpus.sha256,
        audio_backend=audio_backend,
        asr_backend=asr_backend,
        approval_backend=approval_backend,
        gates=config.gates,
        guardrails=config.guardrails,
        python=platform.python_version(),
        git_commit=_git_commit(),
        scenario_count=len(scenarios),
    )
    return RunResult(manifest=manifest, results=tuple(results))


def write_json(result: RunResult, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "manifest": asdict(result.manifest),
        "results": [asdict(item) for item in result.results],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
