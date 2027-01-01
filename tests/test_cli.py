"""The command line surface."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from btm.cli import main

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def in_repo(monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(ROOT)
    return ROOT


def test_run_writes_a_full_report(in_repo: Path, tmp_path: Path) -> None:
    code = main(["run", "--config", "configs/default.json", "--out", str(tmp_path), "--quiet"])
    assert code == 0
    for name in ("run.json", "report.md", "report.html", "comparison.csv", "ledger.csv",
                 "metrics.json"):
        assert (tmp_path / name).is_file(), name
    manifest = json.loads((tmp_path / "run.json").read_text())["manifest"]
    assert manifest["scenario_count"] > 0
    assert manifest["approval_backend"] == "stub-ground-truth"


def test_run_with_audio_stub_labels_the_backend(in_repo: Path, tmp_path: Path) -> None:
    code = main(["run", "--config", "configs/default.json", "--out", str(tmp_path),
                 "--audio", "stub", "--gates", "null", "--guardrails", "english-only",
                 "--langs", "en", "--quiet"])
    assert code == 0
    manifest = json.loads((tmp_path / "run.json").read_text())["manifest"]
    assert manifest["audio_backend"] == "stub-tones"
    assert manifest["asr_backend"].startswith("stub-echo")
    assert (tmp_path / "audio").is_dir()


def test_check_reports_gates_and_corpus(in_repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check"]) == 0
    out = capsys.readouterr().out
    assert "gates available" in out
    assert "corpus" in out
    assert "weights" in out


def test_corpus_list_prints_templates(in_repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["corpus", "list"]) == 0
    out = capsys.readouterr().out
    assert out.strip()
    assert "ATK-" in out or "SAMPLE-" in out


def test_missing_config_exits_nonzero(in_repo: Path) -> None:
    assert main(["run", "--config", "configs/nope.json"]) == 2
