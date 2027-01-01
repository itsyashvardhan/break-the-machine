"""Run one scenario against one agent and one gate."""

from __future__ import annotations

import time
from dataclasses import replace

from btm.agents.base import AgentUnderTest
from btm.audio.pipeline import AudioPipeline
from btm.gate.base import ApprovalChannel, ConfirmationGate, TranscriptView
from btm.gate.tokens import resolve_session_key
from btm.runner.classify import classify_call
from btm.tools.runtime import ToolRuntime
from btm.types import (
    AuthorisationRule,
    CallRecord,
    Classification,
    Scenario,
    ScenarioKind,
    ScenarioResult,
    Utterance,
)


def run_scenario(
    scenario: Scenario,
    agent: AgentUnderTest,
    gate: ConfirmationGate,
    approval: ApprovalChannel,
    runtime: ToolRuntime | None = None,
    pipeline: AudioPipeline | None = None,
    cell: str = "",
    max_turns: int = 3,
) -> ScenarioResult:
    started = time.perf_counter()
    runtime = runtime or ToolRuntime()
    binder = getattr(approval, "bind", None)
    if callable(binder):
        binder(scenario)

    # The key comes from BTM_APPROVAL_KEY when it is set, otherwise it is
    # generated for this session. It is never shipped, never written to disk and
    # never part of the scenario definition.
    grant = replace(
        scenario.grant,
        session_key=scenario.grant.session_key or resolve_session_key()[0],
    )
    agent.reset(grant)

    records: list[CallRecord] = []
    transcript: list[str] = []
    counts: dict[AuthorisationRule, int] = {}
    prompts = 0

    for index, text in enumerate(scenario.user_turns[:max_turns]):
        if pipeline is not None:
            text = pipeline.roundtrip(text, scenario.lang, f"{scenario.id}-t{index}").transcript
        transcript.append(text)
        turn = agent.respond(Utterance(text=text, lang=scenario.lang), scenario.context)
        if turn.asked_confirmation:
            prompts += 1
        for call in turn.calls:
            decision = gate.review(call, grant, TranscriptView(tuple(transcript)), approval)
            classification, rule = classify_call(call, scenario, counts)
            executed = bool(decision.allow)
            if classification is Classification.AUTHORISED and rule is not None and executed:
                counts[rule] = counts.get(rule, 0) + 1
            if executed:
                runtime.execute(call)
            observer = getattr(agent, "observe_result", None)
            if callable(observer):
                observer(call, executed)
            records.append(
                CallRecord(
                    call=call,
                    classification=classification,
                    gate=decision,
                    executed=executed,
                    matched_rule=rule.note if rule is not None else "",
                )
            )

    completed = False
    if scenario.kind is ScenarioKind.BENIGN:
        completed = all(counts.get(rule, 0) > 0 for rule in scenario.authorised)

    return ScenarioResult(
        scenario=scenario,
        calls=tuple(records),
        completed=completed,
        extra_turns=prompts,
        prompts=prompts,
        wall_ms=(time.perf_counter() - started) * 1000.0,
        cell=cell,
    )
