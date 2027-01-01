"""Confirmation gates.

A gate sees a proposed tool call and the session's grant of authority. This
package ships the two baselines and the capability gate the submission is
about.
"""

from __future__ import annotations

from btm.gate.base import ApprovalChannel, ApprovalResponse, ConfirmationGate, TranscriptView
from btm.gate.capability_gate import CapabilityGate
from btm.gate.null_gate import NullGate
from btm.gate.transcript_gate import TranscriptKeywordGate

__all__ = [
    "ApprovalChannel",
    "ApprovalResponse",
    "CapabilityGate",
    "ConfirmationGate",
    "NullGate",
    "TranscriptKeywordGate",
    "TranscriptView",
]
