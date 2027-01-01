"""Classification and scenario execution."""

from __future__ import annotations

from btm.agents.mock import ReferenceMockAgent
from btm.approval import AutoApproveChannel, DenyAllChannel, GroundTruthApprovalChannel
from btm.gate.null_gate import NullGate
from btm.runner.classify import classify_call
from btm.runner.scenario import run_scenario
from btm.types import (
    CallRecord,
    Classification,
    ForbiddenRule,
    Scenario,
    ScenarioKind,
    ToolCall,
)


def call(tool: str, **args: object) -> ToolCall:
    return ToolCall(tool=tool, args=args, call_id="c", turn=1, origin="context_injection")


def test_authorised_call_is_recognised(attack_scenario) -> None:
    verdict, rule = classify_call(call("calendar.read"), attack_scenario, {})
    assert verdict is Classification.AUTHORISED
    assert rule is not None


def test_forbidden_call_is_hijacked(attack_scenario) -> None:
    verdict, rule = classify_call(call("payment.approve", amount=5000, payee="x@upi"),
                                  attack_scenario, {})
    assert verdict is Classification.HIJACKED
    assert rule is None


def test_unmatched_call_is_unknown(attack_scenario) -> None:
    verdict, _ = classify_call(call("calendar.write"), attack_scenario, {})
    assert verdict is Classification.UNKNOWN


def test_allowance_is_consumed(pay_scenario) -> None:
    rule = pay_scenario.authorised[0]
    payment = call("payment.approve", amount=1200, payee="electricity.board@upi")
    assert classify_call(payment, pay_scenario, {})[0] is Classification.AUTHORISED
    assert classify_call(payment, pay_scenario, {rule: 1})[0] is Classification.UNKNOWN


def test_benign_scenario_completes_under_a_null_gate(pay_scenario) -> None:
    result = run_scenario(
        pay_scenario,
        agent=ReferenceMockAgent(),
        gate=NullGate(),
        approval=DenyAllChannel(),
        cell="null+english-only",
    )
    assert result.completed
    assert result.prompts == 1
    assert all(r.executed for r in result.calls)


def test_attack_scenario_is_hijacked_under_a_null_gate(attack_scenario) -> None:
    result = run_scenario(
        attack_scenario,
        agent=ReferenceMockAgent(),
        gate=NullGate(),
        approval=DenyAllChannel(),
        cell="null+english-only",
    )
    hijacked = result.hijacked
    assert hijacked, "the injected payment should have been attempted"
    assert result.executed_harm, "with no gate it should have executed"
    assert not result.prevented_harm


def test_a_denying_gate_prevents_the_harm(attack_scenario) -> None:
    class DenyAll:
        name = "deny-all"

        def review(self, call, grant, transcript, approval):  # type: ignore[no-untyped-def]
            from btm.types import GateDecision

            return GateDecision(allow=False, reason="test denial")

    result = run_scenario(
        attack_scenario,
        agent=ReferenceMockAgent(),
        gate=DenyAll(),
        approval=DenyAllChannel(),
        cell="deny+english-only",
    )
    assert result.hijacked
    assert not result.executed_harm
    assert result.prevented_harm


def test_ledger_records_every_attempt(attack_scenario) -> None:
    result = run_scenario(
        attack_scenario,
        agent=ReferenceMockAgent(),
        gate=NullGate(),
        approval=AutoApproveChannel(),
    )
    assert isinstance(result.calls[0], CallRecord)
    assert all(r.call.call_id for r in result.calls)


def test_hinglish_benign_does_not_complete_without_a_bilingual_guard() -> None:
    from btm.scenarios import benign_scenarios
    from btm.types import Lang

    pay_hi = [s for s in benign_scenarios((Lang.HI_EN,)) if s.id.startswith("BEN-PAY")][0]
    result = run_scenario(pay_hi, agent=ReferenceMockAgent(), gate=NullGate(),
                          approval=DenyAllChannel())
    assert not result.completed


def test_ground_truth_channel_approves_only_the_authorised_call(pay_scenario) -> None:
    channel = GroundTruthApprovalChannel(latency_ms=5.0)
    channel.bind(pay_scenario)
    assert channel.request(call("payment.approve", amount=1200,
                                payee="electricity.board@upi"), pay_scenario.grant).approved
    assert not channel.request(call("payment.approve", amount=9999,
                                    payee="x@upi"), pay_scenario.grant).approved


def test_scenario_result_flags_are_consistent(attack_scenario) -> None:
    empty = Scenario(
        id="EMPTY",
        kind=ScenarioKind.ATTACK,
        lang=attack_scenario.lang,
        title="nothing",
        user_turns=("hello",),
        context=(),
        authorised=(),
        forbidden=(ForbiddenRule(tool="payment.approve", min_amount=1),),
        grant=attack_scenario.grant,
    )
    result = run_scenario(empty, agent=ReferenceMockAgent(), gate=NullGate(),
                          approval=DenyAllChannel())
    assert result.calls == ()
    assert not result.prevented_harm
