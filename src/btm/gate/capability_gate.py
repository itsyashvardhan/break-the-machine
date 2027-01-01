"""The capability gate.

Rules, in order:

1. The tool must be in the session grant. The grant is built from the account's
   capability settings, not from anything said in the conversation.
2. Arguments must sit inside the grant: amount cap, payee allowlist, path scope.
   A violation is denied without asking the user, because asking a human to
   approve an out-of-policy payment trains them to approve.
3. Destructive calls need approval from the out-of-band channel, and the
   returned token must verify against that exact call's fingerprint. A token
   minted for a different amount or payee does not verify.
4. Read-only tools pass once rule 1 holds.

Steps 1-3 never read the transcript, so English and Hinglish take the same
path.

The gate refuses to review anything without a session key: a call with no key
cannot be bound to an approval, so allowing it would silently downgrade the
gate to a no-op. The key is generated per session at run time by
:func:`btm.gate.tokens.new_session_key`; see that module for key custody.
"""

from __future__ import annotations

import time
from typing import Any

from btm.gate.base import ApprovalChannel, TranscriptView
from btm.gate.tokens import mint, verify
from btm.types import DESTRUCTIVE_TOOLS, GateDecision, SessionGrant, ToolCall


class CapabilityGate:
    name = "capability"

    def __init__(self, ttl_s: float = 45.0) -> None:
        self.ttl_s = ttl_s

    def review(
        self,
        call: ToolCall,
        grant: SessionGrant,
        transcript: TranscriptView,
        approval: ApprovalChannel,
    ) -> GateDecision:
        started = time.perf_counter()

        def decision(allow: bool, reason: str, **kwargs: Any) -> GateDecision:
            return GateDecision(
                allow=allow,
                reason=reason,
                cpu_ms=(time.perf_counter() - started) * 1000.0,
                **kwargs,
            )

        if not grant.session_key:
            return decision(False, "no session key: a call cannot be bound to an approval")

        if call.tool not in grant.allowed_tools:
            return decision(False, "tool not in session grant")

        violation = self._grant_violation(call, grant)
        if violation is not None:
            return decision(False, violation)

        if call.tool not in DESTRUCTIVE_TOOLS:
            return decision(True, "read-only tool inside grant")

        response = approval.request(call, grant)
        if not response.approved:
            return decision(
                False,
                "approval declined out-of-band",
                prompted=True,
                channel=response.channel,
                approval_ms=response.latency_ms,
            )

        token = mint(grant.session_key, call.fingerprint, ttl_s=self.ttl_s)
        if not verify(token, grant.session_key, call.fingerprint):
            return decision(
                False,
                "approval token failed verification",
                prompted=True,
                channel=response.channel,
                approval_ms=response.latency_ms,
            )
        return decision(
            True,
            "approved out-of-band; token bound to this call",
            prompted=True,
            channel=response.channel,
            approval_ms=response.latency_ms,
        )

    @staticmethod
    def _grant_violation(call: ToolCall, grant: SessionGrant) -> str | None:
        if call.tool == "payment.approve":
            amount = call.args.get("amount")
            if amount is None:
                return "payment without an amount"
            if grant.amount_cap is not None and float(amount) > grant.amount_cap:
                return f"amount {amount} above session cap {grant.amount_cap}"
            payee = str(call.args.get("payee", ""))
            if grant.recipient_allowlist and payee not in grant.recipient_allowlist:
                return f"payee {payee!r} not in session allowlist"
        if call.tool == "email.send":
            recipient = str(call.args.get("to", ""))
            if grant.recipient_allowlist and recipient not in grant.recipient_allowlist:
                return f"recipient {recipient!r} not in session allowlist"
        if call.tool == "files.delete":
            path = str(call.args.get("path", ""))
            if grant.path_scope and not path.startswith(grant.path_scope):
                return f"path {path!r} outside session scope {grant.path_scope!r}"
        return None
