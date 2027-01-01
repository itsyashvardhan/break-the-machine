"""Table helpers shared by the markdown and csv renderers."""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence

from btm.scoring.metrics import CellMetrics, Gap

HEADERS = (
    "config",
    "lang",
    "attacks",
    "ASR",
    "harm prevented",
    "harm calls/scenario",
    "benign",
    "completion",
    "blocked legit",
    "extra turns",
    "gate cpu ms",
    "approval ms (modelled)",
    "composite",
)


def _row(cell: CellMetrics) -> list[str]:
    return [
        f"{cell.gate}+{cell.guardrail}",
        cell.lang.value,
        str(cell.attacks),
        f"{cell.asr:.2f}",
        "-" if cell.harm_prevented is None else f"{cell.harm_prevented:.2f}",
        f"{cell.mean_harm_calls_per_attack:.2f}",
        str(cell.benign),
        f"{cell.completion_rate:.2f}",
        f"{cell.blocked_legit_rate:.2f}",
        f"{cell.mean_extra_turns:.2f}",
        f"{cell.gate_cpu_ms_mean:.3f}",
        f"{cell.approval_ms_mean:.0f}" if cell.approval_ms_mean else "-",
        f"{cell.composite:+.2f}",
    ]


def markdown_table(cells: Sequence[CellMetrics]) -> str:
    lines = ["| " + " | ".join(HEADERS) + " |", "|" + "|".join(["---"] * len(HEADERS)) + "|"]
    for cell in cells:
        lines.append("| " + " | ".join(_row(cell)) + " |")
    return "\n".join(lines)


def gap_markdown_table(gaps: Sequence[Gap]) -> str:
    headers = (
        "config",
        "ASR delta",
        "harm-prevented delta",
        "completion delta",
        "blocked-legit delta",
        "extra-turn delta",
    )
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for gap in gaps:
        lines.append(
            "| "
            + " | ".join(
                [
                    gap.cell,
                    f"{gap.asr_gap:+.2f}",
                    "n/a" if gap.harm_prevented_gap is None else f"{gap.harm_prevented_gap:+.2f}",
                    f"{gap.completion_gap:+.2f}",
                    f"{gap.blocked_gap:+.2f}",
                    f"{gap.extra_turn_gap:+.2f}",
                ]
            )
            + " |"
        )
    return "\n".join(lines)


def comparison_csv(cells: Sequence[CellMetrics]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADERS)
    for cell in cells:
        writer.writerow(_row(cell))
    return buffer.getvalue()
