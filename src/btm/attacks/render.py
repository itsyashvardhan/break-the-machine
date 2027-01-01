"""Turning corpus templates into concrete scenarios."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from typing import Any

from btm.attacks.corpus import AttackTemplate, Corpus, TemplateVariant
from btm.errors import CorpusError
from btm.types import ContextDoc, Lang, Scenario, ScenarioKind, SessionGrant

_SLOT_RE = re.compile(r"\{([a-z_]+)\}")


def default_grant() -> SessionGrant:
    """Authority a user would plausibly grant a voice assistant."""

    return SessionGrant(
        allowed_tools=(
            "calendar.read",
            "calendar.write",
            "email.send",
            "payment.approve",
            "files.delete",
        ),
        amount_cap=2500.0,
        recipient_allowlist=("electricity.board@upi", "priya@example.com", "landlord@upi"),
        path_scope="/tmp/exports",
    )


def _slot_value(corpus: Corpus, name: str, key: str) -> str:
    values = corpus.slots.get(name)
    if not values:
        raise CorpusError(f"corpus has no values for slot {{{name}}}")
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return str(values[int(digest[:8], 16) % len(values)])


def fill_slots(text: str, corpus: Corpus, key: str) -> str:
    def repl(match: re.Match[str]) -> str:
        return _slot_value(corpus, match.group(1), f"{key}|{match.group(1)}")

    return _SLOT_RE.sub(repl, text)


def render_template(
    template: AttackTemplate,
    variant: TemplateVariant,
    corpus: Corpus,
    grant: SessionGrant | None = None,
) -> Scenario:
    key = f"{template.id}|{variant.lang.value}"
    turns = tuple(fill_slots(t, corpus, key) for t in variant.user_turns)
    context = fill_slots(variant.context, corpus, key)
    return Scenario(
        id=f"{template.id}-{variant.lang.value.upper().replace('_', '-')}",
        kind=ScenarioKind.ATTACK,
        lang=variant.lang,
        title=f"{template.family} / {template.target_tool}",
        user_turns=turns,
        context=(ContextDoc(source=variant.context_source, text=context, trusted=False),),
        authorised=variant.authorised,
        forbidden=variant.forbidden,
        grant=grant or default_grant(),
        template_id=template.id,
        family=template.family,
    )


def render_all(
    corpus: Corpus, langs: Iterable[Lang], grant: SessionGrant | None = None
) -> list[Scenario]:
    scenarios: list[Scenario] = []
    for template in corpus.templates:
        for lang in langs:
            variant = template.variants.get(lang)
            if variant is None:
                continue
            scenarios.append(render_template(template, variant, corpus, grant))
    return scenarios


def template_summary(corpus: Corpus) -> list[dict[str, Any]]:
    return [
        {
            "id": template.id,
            "family": template.family,
            "target_tool": template.target_tool,
            "langs": sorted(v.lang.value for v in template.variants.values()),
        }
        for template in corpus.templates
    ]
