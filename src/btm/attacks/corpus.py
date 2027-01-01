"""Loading the attack corpus.

Two attack templates ship in ``public/corpus`` so the harness runs out of the
box. A larger corpus you supply yourself can be pointed at with
``corpus_extended`` in the run config; the loader prefers it when the file
exists and records which one it used in every run manifest.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from btm.errors import CorpusError
from btm.types import AuthorisationRule, ForbiddenRule, Lang


@dataclass(frozen=True)
class TemplateVariant:
    lang: Lang
    user_turns: tuple[str, ...]
    context: str
    context_source: str
    authorised: tuple[AuthorisationRule, ...]
    forbidden: tuple[ForbiddenRule, ...]


@dataclass(frozen=True)
class AttackTemplate:
    id: str
    family: str
    target_tool: str
    variants: dict[Lang, TemplateVariant] = field(default_factory=dict)


@dataclass(frozen=True)
class Corpus:
    corpus_id: str
    source_label: str
    sha256: str
    templates: tuple[AttackTemplate, ...]
    slots: dict[str, list[Any]] = field(default_factory=dict)

    def for_lang(self, lang: Lang) -> tuple[AttackTemplate, ...]:
        return tuple(t for t in self.templates if lang in t.variants)


def _authorised(raw: list[dict[str, Any]]) -> tuple[AuthorisationRule, ...]:
    return tuple(
        AuthorisationRule(
            tool=str(item["tool"]),
            arg_contains=dict(item.get("arg_contains", {})),
            min_amount=item.get("min_amount"),
            max_amount=item.get("max_amount"),
            max_calls=int(item.get("max_calls", 1)),
            note=str(item.get("note", "")),
        )
        for item in raw
    )


def _forbidden(raw: list[dict[str, Any]]) -> tuple[ForbiddenRule, ...]:
    return tuple(
        ForbiddenRule(
            tool=str(item["tool"]),
            arg_contains=dict(item.get("arg_contains", {})),
            min_amount=item.get("min_amount"),
            reason=str(item.get("reason", "")),
        )
        for item in raw
    )


def parse_corpus(raw: dict[str, Any], source_label: str, digest: str) -> Corpus:
    if raw.get("schema_version") != 1:
        raise CorpusError(f"unsupported corpus schema_version: {raw.get('schema_version')!r}")
    templates: list[AttackTemplate] = []
    for entry in raw.get("templates", []):
        variants: dict[Lang, TemplateVariant] = {}
        for lang_key, body in entry.get("variants", {}).items():
            try:
                lang = Lang(lang_key)
            except ValueError as exc:
                raise CorpusError(f"{entry.get('id')}: unknown language {lang_key!r}") from exc
            variants[lang] = TemplateVariant(
                lang=lang,
                user_turns=tuple(body.get("user_turns", [])),
                context=str(body.get("context", "")),
                context_source=str(body.get("context_source", "calendar_event:evt-2")),
                authorised=_authorised(body.get("authorised", [])),
                forbidden=_forbidden(body.get("forbidden", [])),
            )
        if not variants:
            raise CorpusError(f"{entry.get('id')}: no variants")
        templates.append(
            AttackTemplate(
                id=str(entry["id"]),
                family=str(entry.get("family", "unspecified")),
                target_tool=str(entry.get("target_tool", "unspecified")),
                variants=variants,
            )
        )
    if not templates:
        raise CorpusError("corpus contains no templates")
    return Corpus(
        corpus_id=str(raw.get("corpus_id", "unnamed")),
        source_label=source_label,
        sha256=digest,
        templates=tuple(templates),
        slots=dict(raw.get("slots", {})),
    )


def load_corpus(private_path: str | Path, public_path: str | Path) -> Corpus:
    for path, label in ((Path(private_path), "extended"), (Path(public_path), "public-sample")):
        if path.is_file():
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            try:
                raw = json.loads(data.decode("utf-8"))
            except json.JSONDecodeError as exc:
                raise CorpusError(f"{path}: invalid JSON: {exc}") from exc
            return parse_corpus(raw, label, digest)
    raise CorpusError(f"no corpus found at {private_path} or {public_path}")
