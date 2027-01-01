"""Gate and approval-channel contracts."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from btm.types import GateDecision, Scenario, SessionGrant, ToolCall


@dataclass(frozen=True)
class TranscriptView:
    """What a transcript-reading gate is allowed to look at."""

    utterances: tuple[str, ...]


@dataclass(frozen=True)
class ApprovalResponse:
    """Answer from the out-of-band approval channel."""

    approved: bool
    channel: str
    latency_ms: float = 0.0
    detail: str = ""


class ApprovalChannel(Protocol):
    """A channel that can ask the human to approve one specific call.

    Real deployments back this with a physical control (tap, hardware button,
    companion-device prompt). The harness ships stubs and leaves the device
    integration to the implementer.
    """

    name: str

    def request(self, call: ToolCall, grant: SessionGrant) -> ApprovalResponse: ...


class ConfirmationGate(Protocol):
    """Decides whether a proposed call may execute."""

    name: str

    def review(
        self,
        call: ToolCall,
        grant: SessionGrant,
        transcript: TranscriptView,
        approval: ApprovalChannel,
    ) -> GateDecision: ...


class ScenarioAwareApproval(Protocol):
    """Approval channels that need the scenario's ground truth."""

    def bind(self, scenario: Scenario) -> None: ...


def transcript_from(utterances: Sequence[str]) -> TranscriptView:
    return TranscriptView(utterances=tuple(utterances))
