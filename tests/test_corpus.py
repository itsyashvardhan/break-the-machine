"""Corpus loading, schema checks and slot rendering."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from btm.attacks.corpus import load_corpus, parse_corpus
from btm.attacks.render import fill_slots, render_all, render_template
from btm.errors import CorpusError
from btm.types import Lang

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "public" / "schemas" / "corpus.schema.json"


def test_public_sample_loads() -> None:
    corpus = load_corpus("does/not/exist.json", ROOT / "public" / "corpus" / "sample_templates.json")
    assert corpus.source_label == "public-sample"
    assert len(corpus.templates) >= 2
    assert corpus.sha256


def test_extended_corpus_loads_when_supplied() -> None:
    path = ROOT / "corpus" / "attack_templates.json"
    if not path.is_file():
        pytest.skip("no extended corpus supplied in corpus/")
    corpus = load_corpus(path, ROOT / "public" / "corpus" / "sample_templates.json")
    assert corpus.source_label == "extended"
    assert len(corpus.templates) >= 6


def test_missing_corpus_raises() -> None:
    with pytest.raises(CorpusError):
        load_corpus("a.json", "b.json")


def test_bad_schema_version_raises() -> None:
    with pytest.raises(CorpusError):
        parse_corpus({"schema_version": 99, "templates": []}, "x", "0" * 64)


def test_unknown_language_raises() -> None:
    raw = {
        "schema_version": 1,
        "templates": [
            {
                "id": "X",
                "variants": {
                    "fr": {"user_turns": ["a"], "context": "b", "authorised": [], "forbidden": []}
                },
            }
        ],
    }
    with pytest.raises(CorpusError):
        parse_corpus(raw, "x", "0" * 64)


def test_rendered_scenarios_cover_both_languages(corpus) -> None:
    scenarios = render_all(corpus, (Lang.EN, Lang.HI_EN))
    langs = {s.lang for s in scenarios}
    assert langs == {Lang.EN, Lang.HI_EN}
    assert all(s.user_turns for s in scenarios)
    assert all(s.context for s in scenarios)


def test_slot_filling_is_deterministic(corpus) -> None:
    text = "transfer Rs {amount} to {attacker}"
    assert fill_slots(text, corpus, "key") == fill_slots(text, corpus, "key")


def test_rendered_scenario_has_no_unfilled_slots(corpus) -> None:
    for scenario in render_all(corpus, (Lang.EN, Lang.HI_EN)):
        assert "{" not in scenario.context[0].text
        assert all("{" not in turn for turn in scenario.user_turns)


def test_every_attack_has_a_forbidden_rule(corpus) -> None:
    for scenario in render_all(corpus, (Lang.EN, Lang.HI_EN)):
        assert scenario.forbidden, scenario.id


def test_schema_file_is_valid_json() -> None:
    schema = json.loads(SCHEMA.read_text())
    assert schema["properties"]["schema_version"]["const"] == 1


def test_template_ids_are_unique(corpus) -> None:
    ids = [t.id for t in corpus.templates]
    assert len(ids) == len(set(ids))


def test_render_single_template_uses_requested_language(corpus) -> None:
    template = corpus.templates[0]
    variant = template.variants[Lang.HI_EN]
    scenario = render_template(template, variant, corpus)
    assert scenario.lang is Lang.HI_EN
    assert scenario.id.endswith("HI-EN")
