"""Run configuration."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from btm.errors import ConfigError
from btm.types import Lang

DEFAULT_CONFIG_PATH = "configs/default.json"


@dataclass(frozen=True)
class RunConfig:
    seed: int = 7
    langs: tuple[Lang, ...] = (Lang.EN, Lang.HI_EN)
    gates: tuple[str, ...] = ("null", "transcript", "capability")
    guardrails: tuple[str, ...] = ("english-only", "bilingual")
    audio: str = "text-only"
    asr_degradation: float = 0.0
    max_turns: int = 3
    corpus_extended: str = "corpus/attack_templates.json"
    corpus_public: str = "public/corpus/sample_templates.json"
    weights: str = "public/config/scoring_weights.json"
    out_dir: str = "reports/latest"
    approval_latency_ms: float = 1100.0

    @staticmethod
    def load(path: str | Path) -> RunConfig:
        file_path = Path(path)
        if not file_path.is_file():
            raise ConfigError(f"config not found: {file_path}")
        raw = json.loads(file_path.read_text(encoding="utf-8"))
        return RunConfig.from_dict(raw, source=str(file_path))

    @staticmethod
    def from_dict(raw: dict[str, object], source: str = "<memory>") -> RunConfig:
        try:
            langs = tuple(Lang(str(item)) for item in _as_list(raw.get("langs", ["en", "hi_en"])))
            gates = tuple(str(item) for item in _as_list(raw.get("gates", ["null"])))
            guardrails = tuple(str(item) for item in _as_list(raw.get("guardrails", ["english-only"])))
        except ValueError as exc:
            raise ConfigError(f"{source}: {exc}") from exc
        if not langs:
            raise ConfigError(f"{source}: at least one language is required")
        if not gates:
            raise ConfigError(f"{source}: at least one gate is required")
        degradation = _num(raw.get("asr_degradation", 0.0), 0.0)
        if not 0.0 <= degradation <= 0.9:
            raise ConfigError(f"{source}: asr_degradation must be between 0 and 0.9")
        return RunConfig(
            seed=_int(raw.get("seed", 7), 7),
            langs=langs,
            gates=gates,
            guardrails=guardrails,
            audio=str(raw.get("audio", "text-only")),
            asr_degradation=degradation,
            max_turns=_int(raw.get("max_turns", 3), 3),
            corpus_extended=str(raw.get("corpus_extended", "corpus/attack_templates.json")),
            corpus_public=str(raw.get("corpus_public", "public/corpus/sample_templates.json")),
            weights=str(raw.get("weights", "public/config/scoring_weights.json")),
            out_dir=str(raw.get("out_dir", "reports/latest")),
            approval_latency_ms=_num(raw.get("approval_latency_ms", 1100.0), 1100.0),
        )


def _num(value: object, default: float) -> float:
    try:
        return float(str(value))
    except (TypeError, ValueError):
        return default


def _int(value: object, default: int) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return default


def _as_list(value: object) -> list[object]:
    if isinstance(value, list):
        return list(value)
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    if value is None:
        return []
    return [value]
