"""Gate lookup.

All three gates ship in this package: the two baselines (no gate, transcript
filter) and the capability gate that the submission is about. There is no
optional or private package, so a name that does not resolve is a typo or an
unsupported gate, and it raises instead of falling back to something weaker.
"""

from __future__ import annotations

from btm.errors import GateUnavailable
from btm.gate.base import ConfirmationGate
from btm.gate.capability_gate import CapabilityGate
from btm.gate.null_gate import NullGate
from btm.gate.transcript_gate import TranscriptKeywordGate

_GATES: dict[str, type[ConfirmationGate]] = {
    "null": NullGate,
    "transcript": TranscriptKeywordGate,
    "capability": CapabilityGate,
}


def available_gates() -> list[str]:
    return list(_GATES)


def load_gate(name: str) -> ConfirmationGate:
    try:
        factory = _GATES[name]
    except KeyError as exc:
        raise GateUnavailable(
            f"unknown gate {name!r}; available: {', '.join(available_gates())}"
        ) from exc
    return factory()  # type: ignore[call-arg]
