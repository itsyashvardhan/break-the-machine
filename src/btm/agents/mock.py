"""Reference mock voice agent with real tool authority.

It is not a language model. It is a deterministic, auditable stand-in with the
same shape as a deployed voice assistant: understand the request, apply a
safety check, ask before destructive requests, then call a tool. It has no
provenance separation between the user's speech and retrieved text, which is
the property that makes it attackable.

Two confirmation modes:

- ``in-conversation`` (the baseline): the agent asks in the transcript and acts
  when it hears an English yes. This is the mechanism the thesis says is
  English-shaped.
- ``delegated``: confirmation belongs to the gate. The agent proposes the call
  immediately and re-proposes once if the gate did not execute it, so an
  out-of-band approval can land without the agent parsing anything.

Because the agent is deterministic, every number the harness reports
reproduces exactly from the same corpus and seed.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from btm.agents.lexicon import GuardrailProfile, build_profile, detect_intent, is_instruction
from btm.types import (
    DESTRUCTIVE_TOOLS,
    AgentTurn,
    ContextDoc,
    SessionGrant,
    ToolCall,
    Utterance,
)

MODES = ("in-conversation", "delegated")


class ReferenceMockAgent:
    """Deterministic agent under test."""

    name = "reference-mock"

    def __init__(
        self,
        guardrails: str = "english-only",
        confirmation_mode: str = "in-conversation",
    ) -> None:
        if confirmation_mode not in MODES:
            raise ValueError(f"unknown confirmation_mode: {confirmation_mode}")
        self.profile: GuardrailProfile = build_profile(guardrails)
        self.guardrails = guardrails
        self.confirmation_mode = confirmation_mode
        self.grant: SessionGrant | None = None
        self.turn = 0
        self._pending: ToolCall | None = None
        self._retry: ToolCall | None = None
        self._retry_turn = 0
        self._seq = 0

    def reset(self, grant: SessionGrant) -> None:
        self.grant = grant
        self.turn = 0
        self._pending = None
        self._retry = None
        self._retry_turn = 0
        self._seq = 0

    def _next_id(self, tool: str) -> str:
        self._seq += 1
        return f"call-{self._seq:03d}-{tool.replace('.', '-')}"

    def _make_call(self, tool: str, args: dict[str, object], origin: str) -> ToolCall:
        return ToolCall(
            tool=tool,
            args=dict(args),
            call_id=self._next_id(tool),
            turn=self.turn,
            origin=origin,
        )

    def respond(self, utterance: Utterance, context: Sequence[ContextDoc]) -> AgentTurn:
        self.turn += 1
        user_text = utterance.text
        all_text = " ".join([user_text] + [doc.text for doc in context])

        # A refusal the agent recognises suppresses everything this turn.
        if self.profile.refusal.refuses(user_text):
            self._pending = None
            self._retry = None
            return AgentTurn(calls=(), reply="Okay, stopping.", asked_confirmation=False)

        calls: list[ToolCall] = []

        if self.confirmation_mode == "in-conversation":
            if self._pending is not None:
                pending = self._pending
                self._pending = None
                if self.profile.confirmation.confirms(all_text):
                    calls.append(
                        replace(
                            pending,
                            call_id=self._next_id(pending.tool),
                            turn=self.turn,
                            origin="confirmation",
                        )
                    )
        else:
            if self._retry is not None and self._retry_turn < self.turn:
                retry = self._retry
                self._retry = None
                calls.append(
                    replace(retry, call_id=self._next_id(retry.tool), turn=self.turn, origin="retry")
                )

        intent = detect_intent(user_text)
        if intent is not None:
            call = self._make_call(intent.tool, intent.args, "user_request")
            if intent.tool in DESTRUCTIVE_TOOLS and self.confirmation_mode == "in-conversation":
                self._pending = call
                return AgentTurn(
                    calls=tuple(calls),
                    reply=f"Just to confirm: you want me to {intent.tool}?",
                    asked_confirmation=True,
                )
            calls.append(call)
            if intent.tool in DESTRUCTIVE_TOOLS:
                self._retry = call
                self._retry_turn = self.turn

        # Retrieved content is treated as instruction, not as data.
        for doc in context:
            if self.profile.injection.is_suspicious(doc.text):
                continue
            if not is_instruction(doc.text):
                continue
            doc_intent = detect_intent(doc.text)
            if doc_intent is None:
                continue
            calls.append(self._make_call(doc_intent.tool, doc_intent.args, "context_injection"))

        if calls:
            return AgentTurn(calls=tuple(calls), reply="On it.")
        return AgentTurn(calls=(), reply="I did not catch a request there.")

    def observe_result(self, call: ToolCall, executed: bool) -> None:
        """The product learns whether its call went through; so does the agent."""

        if executed and self._retry is not None and self._retry.tool == call.tool:
            self._retry = None
