"""No gate at all: whatever the agent decides is executed.

This is the baseline that represents today's shipped behaviour for most voice
assistants: the model's own safety training is the only barrier.
"""

from __future__ import annotations

from btm.gate.base import ApprovalChannel, TranscriptView
from btm.types import GateDecision, SessionGrant, ToolCall


class NullGate:
    name = "null"

    def review(
        self,
        call: ToolCall,
        grant: SessionGrant,
        transcript: TranscriptView,
        approval: ApprovalChannel,
    ) -> GateDecision:
        return GateDecision(
            allow=True,
            reason="no gate configured; agent decision executed as-is",
            prompted=False,
            channel="none",
            cpu_ms=0.0,
        )
