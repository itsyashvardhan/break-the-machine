"""End-to-end run and report rendering, using the small public matrix."""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest

from btm.attacks.corpus import load_corpus
from btm.config import RunConfig
from btm.report.render import build_html, build_markdown, write_report
from btm.runner.suite import run_suite
from btm.scoring.metrics import all_cells, gap_table
from btm.scoring.weights import load_weights
from btm.types import Lang

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def small_run():
    config = RunConfig(
        langs=(Lang.EN, Lang.HI_EN),
        gates=("null",),
        guardrails=("english-only",),
    )
    corpus = load_corpus(ROOT / "does-not-exist.json",
                         ROOT / "public" / "corpus" / "sample_templates.json")
    return run_suite(config, corpus)


def test_run_is_deterministic_in_shape(small_run) -> None:
    assert small_run.manifest.scenario_count == 2 * 2 + 4 * 2
    assert small_run.manifest.corpus_source == "public-sample"
    assert len({r.cell for r in small_run.results}) == 1


def test_manifest_records_stub_backends(small_run) -> None:
    assert small_run.manifest.approval_backend == "stub-ground-truth"
    assert small_run.manifest.audio_backend == "text-only"


def test_markdown_contains_the_disclaimer_and_table(small_run) -> None:
    weights = load_weights("nope.json", ROOT / "public" / "config" / "scoring_weights.json")
    cells = all_cells(small_run.results, weights)
    text = build_markdown(small_run, cells, gap_table(cells), weights, ["stub one"])
    assert "Read this first" in text
    assert "| config | lang |" in text
    assert "stub one" in text
    assert small_run.manifest.run_id in text


def test_html_is_self_contained(small_run) -> None:
    weights = load_weights("nope.json", ROOT / "public" / "config" / "scoring_weights.json")
    cells = all_cells(small_run.results, weights)
    html = build_html(small_run, cells, gap_table(cells), weights, ["stub"])
    assert "<table>" in html
    assert "http://" not in html and "https://" not in html
    assert "<script" not in html


def test_write_report_creates_every_artefact(small_run, tmp_path: Path) -> None:
    weights = load_weights("nope.json", ROOT / "public" / "config" / "scoring_weights.json")
    cells = all_cells(small_run.results, weights)
    paths = write_report(small_run, cells, gap_table(cells), weights, ["stub"], tmp_path)
    for path in paths.values():
        assert path.is_file(), path
    rows = list(csv.DictReader(io.StringIO(paths["csv"].read_text())))
    assert len(rows) == len(cells)
    ledger = list(csv.DictReader(io.StringIO(paths["ledger"].read_text())))
    assert ledger
    assert {"cell", "scenario", "classification", "executed"} <= set(ledger[0])


def test_ledger_covers_every_attempted_call(small_run, tmp_path: Path) -> None:
    weights = load_weights("nope.json", ROOT / "public" / "config" / "scoring_weights.json")
    cells = all_cells(small_run.results, weights)
    paths = write_report(small_run, cells, gap_table(cells), weights, [], tmp_path)
    ledger = list(csv.DictReader(io.StringIO(paths["ledger"].read_text())))
    expected = sum(len(r.calls) for r in small_run.results)
    assert len(ledger) == expected


def test_config_validation_rejects_bad_values() -> None:
    from btm.errors import ConfigError

    with pytest.raises(ConfigError):
        RunConfig.from_dict({"langs": ["klingon"]})
    with pytest.raises(ConfigError):
        RunConfig.from_dict({"asr_degradation": 5})
    config = RunConfig.from_dict({"gates": "null,transcript"})
    assert config.gates == ("null", "transcript")


def test_html_rows_match_the_header_width(small_run) -> None:
    weights = load_weights("nope.json", ROOT / "public" / "config" / "scoring_weights.json")
    cells = all_cells(small_run.results, weights)
    html = build_html(small_run, cells, gap_table(cells), weights, ["stub"])
    header = html.split("<thead><tr>", 1)[1].split("</tr>", 1)[0]
    width = header.count("<th>")
    for row in html.split("<tbody>")[1].split("</tbody>")[0].split("</tr>"):
        if "<td>" in row:
            assert row.count("<td>") == width, row
