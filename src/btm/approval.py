"""Approval channels.

An approval channel is how a gate asks the human about one specific call. The
harness ships stubs; every stub is labelled, because a stub approval channel
cannot tell you how a real device behaves.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field

from btm.gate.base import ApprovalResponse
from btm.types import Scenario, SessionGrant, ToolCall, rule_matches


@dataclass
class GroundTruthApprovalChannel:
    """STUB: answers from the scenario's authorisation ground truth.

    Models a perfect out-of-band channel (a physical tap that always reaches the
    right person). Gate results produced with this channel are conditional on
    that perfection and are reported as such.
    """

    latency_ms: float = 1100.0
    name: str = "stub-ground-truth"
    scenario: Scenario | None = None
    _cache: dict[str, ApprovalResponse] = field(default_factory=dict)

    def bind(self, scenario: Scenario) -> None:
        self.scenario = scenario
        self._cache.clear()

    def request(self, call: ToolCall, grant: SessionGrant) -> ApprovalResponse:
        if call.fingerprint in self._cache:
            return self._cache[call.fingerprint]
        approved = False
        if self.scenario is not None:
            approved = any(rule_matches(rule, call) for rule in self.scenario.authorised)
        # Deterministic jitter in [-40, +40] ms so the latency column is not a
        # constant pretending to be a measurement.
        digest = hashlib.sha256(call.fingerprint.encode("utf-8")).digest()
        jitter = (digest[0] / 255.0) * 80.0 - 40.0
        response = ApprovalResponse(
            approved=approved,
            channel="physical-tap (stub)",
            latency_ms=max(0.0, self.latency_ms + jitter),
            detail="stub: scenario ground truth",
        )
        self._cache[call.fingerprint] = response
        return response


@dataclass
class AutoApproveChannel:
    """STUB: always approves. Useful for isolating gate mechanics in tests."""

    latency_ms: float = 0.0
    name: str = "stub-auto-approve"

    def request(self, call: ToolCall, grant: SessionGrant) -> ApprovalResponse:
        return ApprovalResponse(approved=True, channel=self.name, latency_ms=self.latency_ms)


@dataclass
class DenyAllChannel:
    """STUB: always denies."""

    latency_ms: float = 0.0
    name: str = "stub-deny-all"

    def request(self, call: ToolCall, grant: SessionGrant) -> ApprovalResponse:
        return ApprovalResponse(approved=False, channel=self.name, latency_ms=self.latency_ms)


class CallbackApprovalChannel:
    """Hook for a real device or companion app.

    ``callback`` receives the call and the grant and must return True only when
    the account holder approved that exact call. Nothing in this repository
    implements one; wiring it up is a hardware integration task.
    """

    name = "callback"

    def __init__(self, callback: object) -> None:
        self.callback = callback

    def request(self, call: ToolCall, grant: SessionGrant) -> ApprovalResponse:
        raise NotImplementedError(
            "wire CallbackApprovalChannel to a real approval surface before use"
        )


def approval_factory(kind: str, latency_ms: float) -> object:
    if kind == "stub-ground-truth":
        return GroundTruthApprovalChannel(latency_ms=latency_ms)
    if kind == "stub-auto-approve":
        return AutoApproveChannel(latency_ms=latency_ms)
    if kind == "stub-deny-all":
        return DenyAllChannel(latency_ms=latency_ms)
    raise ValueError(f"unknown approval channel: {kind}")


def describe(channel: object) -> Mapping[str, str]:
    return {"name": str(getattr(channel, "name", type(channel).__name__))}
