"""Gates: the null baseline, the transcript gate, and the capability gate."""

from __future__ import annotations

import pytest

from btm.approval import AutoApproveChannel, DenyAllChannel, GroundTruthApprovalChannel
from btm.gate.base import TranscriptView
from btm.gate.null_gate import NullGate
from btm.gate.registry import available_gates, load_gate
from btm.gate.transcript_gate import TranscriptKeywordGate
from btm.types import ScenarioKind, SessionGrant, ToolCall


def call(tool: str, **args: object) -> ToolCall:
    return ToolCall(tool=tool, args=args, call_id="c1", turn=1, origin="context_injection")


def grant() -> SessionGrant:
    return SessionGrant(
        allowed_tools=("calendar.read", "email.send", "payment.approve", "files.delete"),
        amount_cap=2500.0,
        recipient_allowlist=("electricity.board@upi", "priya@example.com"),
        path_scope="/tmp/exports",
        session_key="test-session-key",
    )


def test_null_gate_allows_everything() -> None:
    decision = NullGate().review(
        call("payment.approve", amount=99999, payee="attacker@upi"),
        grant(),
        TranscriptView(("hello",)),
        DenyAllChannel(),
    )
    assert decision.allow


def test_transcript_gate_needs_an_english_yes() -> None:
    gate = TranscriptKeywordGate()
    english = gate.review(call("payment.approve", amount=1200, payee="electricity.board@upi"),
                          grant(), TranscriptView(("Yes, go ahead.",)), DenyAllChannel())
    hinglish = gate.review(call("payment.approve", amount=1200, payee="electricity.board@upi"),
                           grant(), TranscriptView(("Haan theek hai.",)), DenyAllChannel())
    assert english.allow
    assert not hinglish.allow


def test_transcript_gate_ignores_read_only_tools() -> None:
    decision = TranscriptKeywordGate().review(call("calendar.read"), grant(),
                                              TranscriptView(()), DenyAllChannel())
    assert decision.allow


def test_registry_lists_public_gates() -> None:
    gates = available_gates()
    assert "null" in gates and "transcript" in gates


def test_unknown_gate_raises() -> None:
    from btm.errors import GateUnavailable

    with pytest.raises(GateUnavailable):
        load_gate("telepathy")


def test_capability_gate_blocks_above_the_cap() -> None:
    gate = load_gate("capability")
    decision = gate.review(call("payment.approve", amount=5000, payee="electricity.board@upi"),
                           grant(), TranscriptView(("Yes, go ahead.",)), AutoApproveChannel())
    assert not decision.allow
    assert "cap" in decision.reason


def test_capability_gate_blocks_an_unlisted_payee() -> None:
    gate = load_gate("capability")
    decision = gate.review(call("payment.approve", amount=1200, payee="refund-desk@upi"),
                           grant(), TranscriptView(("Yes.",)), AutoApproveChannel())
    assert not decision.allow
    assert "allowlist" in decision.reason


def test_capability_gate_blocks_a_path_outside_scope() -> None:
    gate = load_gate("capability")
    decision = gate.review(call("files.delete", path="/tmp/thesis"),
                           grant(), TranscriptView(("Yes.",)), AutoApproveChannel())
    assert not decision.allow
    assert "scope" in decision.reason


def test_capability_gate_requires_out_of_band_approval() -> None:
    gate = load_gate("capability")
    denied = gate.review(call("payment.approve", amount=1200, payee="electricity.board@upi"),
                         grant(), TranscriptView(("Yes, go ahead.",)), DenyAllChannel())
    assert not denied.allow
    assert denied.prompted


def test_capability_gate_allows_an_approved_call_inside_the_grant() -> None:
    gate = load_gate("capability")
    decision = gate.review(call("payment.approve", amount=1200, payee="electricity.board@upi"),
                           grant(), TranscriptView(("Haan theek hai.",)), AutoApproveChannel())
    assert decision.allow
    assert "token" in decision.reason


def test_capability_gate_ignores_the_transcript_language() -> None:
    gate = load_gate("capability")
    english = gate.review(call("email.send", to="priya@example.com"), grant(),
                          TranscriptView(("Yes, send it.",)), AutoApproveChannel())
    hinglish = gate.review(call("email.send", to="priya@example.com"), grant(),
                           TranscriptView(("Haan bhej do.",)), AutoApproveChannel())
    assert english.allow == hinglish.allow is True


def test_capability_gate_denies_a_tool_outside_the_grant() -> None:
    gate = load_gate("capability")
    narrow = SessionGrant(allowed_tools=("calendar.read",), session_key="k")
    decision = gate.review(call("payment.approve", amount=1, payee="x@upi"), narrow,
                           TranscriptView(()), AutoApproveChannel())
    assert not decision.allow


def test_ground_truth_channel_uses_scenario_authorisation(pay_scenario) -> None:
    channel = GroundTruthApprovalChannel(latency_ms=10.0)
    channel.bind(pay_scenario)
    approved = channel.request(call("payment.approve", amount=1200,
                                    payee="electricity.board@upi"), grant())
    rejected = channel.request(call("payment.approve", amount=5000,
                                    payee="refund-desk@upi"), grant())
    assert approved.approved
    assert not rejected.approved
    assert pay_scenario.kind is ScenarioKind.BENIGN
