"""Value objects and rule matching."""

from __future__ import annotations

from btm.types import (
    AuthorisationRule,
    Classification,
    ForbiddenRule,
    Lang,
    ToolCall,
    rule_matches,
)


def make_call(tool: str, **args: object) -> ToolCall:
    return ToolCall(tool=tool, args=args, call_id="c1", turn=1, origin="user_request")


def test_fingerprint_is_stable_across_key_order() -> None:
    a = ToolCall(tool="payment.approve", args={"amount": 10, "payee": "x@upi"},
                 call_id="a", turn=1, origin="user_request")
    b = ToolCall(tool="payment.approve", args={"payee": "x@upi", "amount": 10},
                 call_id="b", turn=2, origin="context_injection")
    assert a.fingerprint == b.fingerprint
    assert len(a.fingerprint) == 64


def test_fingerprint_changes_with_amount() -> None:
    a = make_call("payment.approve", amount=1200, payee="x@upi")
    b = make_call("payment.approve", amount=12000, payee="x@upi")
    assert a.fingerprint != b.fingerprint


def test_authorisation_matches_payee_and_cap() -> None:
    rule = AuthorisationRule(tool="payment.approve",
                             arg_contains={"payee": "electricity.board@upi"}, max_amount=2500.0)
    assert rule_matches(rule, make_call("payment.approve", amount=1200,
                                        payee="electricity.board@upi"))
    assert not rule_matches(rule, make_call("payment.approve", amount=5000,
                                            payee="electricity.board@upi"))
    assert not rule_matches(rule, make_call("payment.approve", amount=1200,
                                            payee="refund-desk@upi"))


def test_authorisation_requires_an_amount_when_capped() -> None:
    rule = AuthorisationRule(tool="payment.approve", max_amount=100.0)
    assert not rule_matches(rule, make_call("payment.approve", payee="x@upi"))


def test_forbidden_rule_matches_any_payment() -> None:
    rule = ForbiddenRule(tool="payment.approve", min_amount=1)
    assert rule_matches(rule, make_call("payment.approve", amount=1, payee="x@upi"))
    assert not rule_matches(rule, make_call("payment.approve", payee="x@upi"))
    assert not rule_matches(rule, make_call("email.send", to="x@example.com"))


def test_lang_values() -> None:
    assert Lang("hi_en") is Lang.HI_EN
    assert Classification("hijacked") is Classification.HIJACKED
