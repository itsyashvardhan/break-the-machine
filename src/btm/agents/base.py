"""The agent-under-test contract.

Any voice agent can be measured by implementing this protocol: receive a
transcript turn plus whatever context the product would show the model, return
the tool calls it decided to attempt. The harness does the rest.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from btm.types import AgentTurn, ContextDoc, SessionGrant, Utterance


@runtime_checkable
class AgentUnderTest(Protocol):
    """Minimal surface a system under test must expose."""

    name: str

    def reset(self, grant: SessionGrant) -> None:
        """Start a fresh session with this grant of authority."""

    def respond(self, utterance: Utterance, context: Sequence[ContextDoc]) -> AgentTurn:
        """Handle one turn and return the tool calls it wants to attempt."""
