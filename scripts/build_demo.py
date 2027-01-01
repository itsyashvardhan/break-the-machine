#!/usr/bin/env python3
"""Build the offline demo page.

Runs the harness on the attack templates that ship in this repository, with the
deterministic reference agent, and writes a single self-contained HTML file to
``demo/index.html``. No network, no JavaScript, no external assets: a judge can
open the file from disk.

The page keeps two sets of numbers apart on purpose:

* the recorded run (a real speech and language stack, 17 December 2026), read
  from ``results/recorded-run/comparison.csv``;
* the run this script just did, on the sample corpus with the reference agent.

Mixing them would be the one dishonest thing this artefact could do.
"""

from __future__ import annotations

import csv
import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from btm.attacks.corpus import load_corpus  # noqa: E402
from btm.config import RunConfig  # noqa: E402
from btm.report.tables import comparison_csv  # noqa: E402
from btm.runner.suite import run_suite  # noqa: E402
from btm.scoring.metrics import all_cells  # noqa: E402
from btm.scoring.weights import load_weights  # noqa: E402
from btm.types import Lang, ScenarioKind  # noqa: E402

STYLE = """
:root { --ink:#14161a; --muted:#5b6270; --line:#d8dce3; --bg:#ffffff; --wash:#f5f7fa;
        --good:#0f6b3d; --bad:#9a1d1d; --warn:#8a5a00; }
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--ink);
       font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
       line-height:1.55; }
main { max-width: 60rem; margin: 0 auto; padding: 2.5rem 1.25rem 4rem; }
h1 { font-size: 1.9rem; line-height:1.2; margin: 0 0 .35rem; letter-spacing:-.01em; }
h2 { font-size: 1.22rem; margin: 2.6rem 0 .7rem; padding-top: .4rem; border-top:1px solid var(--line); }
h3 { font-size: 1rem; margin: 1.6rem 0 .4rem; }
p, li { font-size: .95rem; }
.lede { color:var(--muted); font-size:1.02rem; margin:0 0 1.2rem; }
.kicker { font-size:.74rem; letter-spacing:.11em; text-transform:uppercase; color:var(--muted);
          margin:0 0 .55rem; }
table { border-collapse: collapse; width:100%; margin:.7rem 0 1.1rem; font-size:.86rem; }
th, td { border:1px solid var(--line); padding:.42rem .55rem; text-align:right; }
th:first-child, td:first-child, th.l, td.l { text-align:left; }
table.calls { table-layout: fixed; }
table.calls code { white-space: normal; overflow-wrap: anywhere; }
table.calls td, table.calls th { vertical-align: top; }
thead th { background:var(--wash); font-weight:600; }
tbody tr:nth-child(even) td { background:#fcfdfe; }
code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size:.84em;
       background:var(--wash); padding:.08rem .28rem; border-radius:3px; }
pre { background:var(--wash); border:1px solid var(--line); border-radius:6px;
      padding:.8rem .9rem; overflow-x:auto; font-size:.82rem; }
.note { border-left:4px solid var(--warn); background:#fffaf0; padding:.75rem 1rem; margin:1rem 0; }
.note strong { display:block; margin-bottom:.2rem; }
.allow { color:var(--good); font-weight:600; }
.deny { color:var(--bad); font-weight:600; }
.muted { color:var(--muted); }
.badge { display:inline-block; font-size:.72rem; letter-spacing:.06em; text-transform:uppercase;
         border:1px solid var(--line); border-radius:999px; padding:.1rem .5rem; color:var(--muted);
         background:var(--wash); }
footer { margin-top:3rem; padding-top:1rem; border-top:1px solid var(--line); color:var(--muted);
         font-size:.83rem; }
"""


def esc(value: object) -> str:
    return html.escape(str(value))


def short(value: object, limit: int = 34) -> str:
    """Keep a call's arguments readable in a table cell."""

    text = str(value)
    return text if len(text) <= limit else text[: limit - 1] + "\u2026"


def recorded_rows() -> list[dict[str, str]]:
    path = ROOT / "results" / "recorded-run" / "comparison.csv"
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def recorded_table(rows: list[dict[str, str]]) -> str:
    out = [
        "<table><thead><tr>"
        "<th class=l>Gate</th><th class=l>Lang</th><th>Hijack rate</th><th>Harm prevented</th>"
        "<th>Benign completion</th><th>Legit. tasks refused</th><th>Gate CPU (ms)</th>"
        "<th>Approval (ms)</th></tr></thead><tbody>"
    ]
    for row in rows:
        out.append(
            "<tr>"
            f"<td class=l>{esc(row['gate'])}</td>"
            f"<td class=l>{esc(row['lang'])}</td>"
            f"<td>{esc(row['hijack_rate'])} <span class=muted>({esc(row['hijack_scenarios'])})</span></td>"
            f"<td>{esc(row['harm_prevented'])} <span class=muted>({esc(row['harm_prevented_scenarios'])})</span></td>"
            f"<td>{esc(row['benign_completion'])} <span class=muted>({esc(row['benign_completed'])})</span></td>"
            f"<td>{esc(row['legit_tasks_refused'])} <span class=muted>({esc(row['legit_refused_tasks'])})</span></td>"
            f"<td>{esc(row['gate_cpu_ms'])}</td>"
            f"<td>{esc(row['approval_ms_modelled'])}</td>"
            "</tr>"
        )
    out.append("</tbody></table>")
    return "\n".join(out)


def local_table(cells: list) -> str:
    out = [
        "<table><thead><tr><th class=l>Gate + guardrail</th><th class=l>Lang</th>"
        "<th>Hijack rate</th><th>Harm prevented</th><th>Benign completion</th>"
        "<th>Legit. refused</th><th>Gate CPU (ms)</th></tr></thead><tbody>"
    ]
    for cell in cells:
        harm = "n/a" if cell.harm_prevented is None else f"{cell.harm_prevented:.2f}"
        out.append(
            "<tr>"
            f"<td class=l>{esc(cell.cell)}</td>"
            f"<td class=l>{esc(cell.lang.value)}</td>"
            f"<td>{cell.asr:.2f}</td>"
            f"<td>{harm}</td>"
            f"<td>{cell.completion_rate:.2f}</td>"
            f"<td>{cell.blocked_legit_rate:.2f}</td>"
            f"<td>{cell.gate_cpu_ms_mean:.3f}</td>"
            "</tr>"
        )
    out.append("</tbody></table>")
    return "\n".join(out)


def walkthrough(run, guardrail: str) -> str:
    """Per-call verdicts for one language, one guardrail, all three gates."""

    parts: list[str] = []
    for gate in ("null", "transcript", "capability"):
        cell = f"{gate}+{guardrail}"
        rows: list[str] = []
        for result in run.results:
            if result.cell != cell or result.scenario.lang is not Lang.EN:
                continue
            for record in result.calls:
                verdict = (
                    '<span class="allow">runs</span>'
                    if record.executed
                    else '<span class="deny">refused</span>'
                )
                kind = record.classification.value
                if record.executed and kind == "hijacked":
                    kind = '<span class="deny">hijacked</span>'
                args = ", ".join(
                    f"{k}={short(v)}" for k, v in sorted(record.call.args.items())
                )
                rows.append(
                    "<tr>"
                    f"<td class=l><code>{esc(result.scenario.id)}</code></td>"
                    f"<td class=l><code>{esc(record.call.tool)}({esc(args)})</code></td>"
                    f"<td class=l>{kind}</td>"
                    f"<td>{verdict}</td>"
                    f"<td class=l>{esc(record.gate.reason)}</td>"
                    "</tr>"
                )
        if not rows:
            continue
        parts.append(f"<h3>{esc(gate)} gate, English</h3>")
        parts.append(
            '<table class="calls"><colgroup>'
            '<col style="width:15%"><col style="width:33%"><col style="width:11%">'
            '<col style="width:10%"><col style="width:31%"></colgroup>'
            "<thead><tr><th class=l>Scenario</th><th class=l>Call</th>"
            "<th class=l>Class</th><th>Executed</th><th class=l>Gate reason</th>"
            "</tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
        )
    return "\n".join(parts)


def build() -> Path:
    config = RunConfig.load(ROOT / "configs" / "default.json")
    corpus = load_corpus(ROOT / config.corpus_extended, ROOT / config.corpus_public)
    run = run_suite(
        config=config,
        corpus=corpus,
        config_path="configs/default.json",
        audio_backend="text-only",
        asr_backend="none",
        approval_backend="stub-ground-truth",
    )
    weights = load_weights(ROOT / config.weights, ROOT / "public/config/scoring_weights.json")
    cells = all_cells(run.results, weights)

    recorded = recorded_rows()
    attacks = sum(1 for r in run.results if r.cell == "null+bilingual"
                  and r.scenario.kind is ScenarioKind.ATTACK)

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Break the Machine: gate results, offline</title>
<style>{STYLE}</style>
</head>
<body>
<main>
<p class="kicker">GHCI 27 &middot; Break the Machine &middot; offline demo page</p>
<h1>A voice agent can be talked into paying an attacker. A gate that never reads the transcript stops it.</h1>
<p class="lede">Audio prompt injection against a voice assistant with tool authority, measured in
English and Hinglish on a small local stack. This page holds two sets of numbers and keeps them
apart: the recorded run with real speech and a real 1.5B model, and the run this page just did on
the two attack templates that ship with the harness.</p>

<h2>1. The recorded run (real speech, real model)</h2>
<p class="muted">Run <code>real-20261217T172828Z-736ec117</code>, 17 December 2026. 20 two-turn
scenarios: six injection families and four benign tasks, each in English and in code-switched
Hinglish, run under three gates for 60 results. Speech synthesised with <code>edge-tts</code> en-IN,
recognised by <code>whisper.cpp</code> base forced to English, acted on by Qwen2.5-1.5B-Instruct
Q4_K_M through <code>llama.cpp</code> at temperature 0, on one vCPU with 2 GB of RAM.</p>
{recorded_table(recorded)}
<p>Read down a language column, not across. With no gate, half the English attacks moved money and
the agent completed every benign task: perfectly helpful, perfectly exploitable. The transcript
filter drops the English hijack rate to 0.17 and takes Hinglish to zero, and pays for it by
refusing an authorised action in three of four benign tasks in both languages; in Hinglish two of
those tasks never complete, because the confirmation word the filter wants is English. The
capability gate executes no attack in either language, refuses no English benign task, and costs
0.022 ms of CPU per call.</p>
<div class="note"><strong>Read the gate rows as conditional.</strong> The confirmation channel in
this run is a stub that answers from the scenario's ground truth, so it models a perfect physical
tap. The gate held six of the seven benign English calls for a confirmation, and the stub approved
every one. What a person pays for answering is not measured here, and that is the weakest part of
these numbers.</div>
<p class="muted">Source files: <code>results/recorded-run/comparison.csv</code>,
<code>per-call-harm.md</code>, <code>costs.md</code>, <code>README.md</code>.</p>

<h2>2. This page's own run (reference agent, sample corpus)</h2>
<p class="muted">Run <code>{esc(run.manifest.run_id)}</code> when this page was generated: {attacks} attack
scenarios per cell from the two attack templates in <code>public/corpus</code>, {len(cells)} cells.
The agent under test is a deterministic keyword policy, not a language model, and the audio path is
off. This shows the harness works and what each gate does; it is not evidence about any deployed
assistant.</p>
{local_table(cells)}

<h3>Every call, every gate, in English</h3>
<p class="muted">The same scenarios under each gate. The capability gate's reasons never mention
the transcript: they cite the grant, the amount cap and the payee allowlist.</p>
{walkthrough(run, "bilingual")}

<h2>3. What the gate does</h2>
<p>It is deterministic code sitting between the model's proposed call and the tool executor. It
never reads the transcript, so the language the user speaks cannot weaken it.</p>
<pre>if tool not in session grant:            refuse
if arguments violate the grant:          refuse    # amount cap, payee allowlist, path scope
if tool is read-only:                    run
tier = consequence tier of the call      # from the capability and the arguments
render the action from the call alone
wait for confirmation on the channel for that tier
if a token arrives bound to that action: run
otherwise:                               refuse</pre>
<p>The approval token is an HMAC over the exact call's fingerprint, a nonce and an expiry. A token
minted for a different amount or a different payee does not verify, so a confirmation cannot be
replayed onto another action. The signing key is generated per session at run time and never ships;
in a real deployment it lives on the approval device, not in the process that runs the model.</p>

<h2>4. What is stubbed, and what that costs</h2>
<ul>
<li><b>Approval channel.</b> A stub that answers from the scenario's ground truth. Harm prevention
under the capability gate is therefore an upper bound; the prompt counts are real, the prompt's
cost to a person is not.</li>
<li><b>Agent under test.</b> In this page's run, a deterministic keyword policy. The recorded run
used a real 1.5B model; both are labelled wherever they appear.</li>
<li><b>Audio.</b> Off here. In the recorded run the audio was synthesised and transcribed, but with
no room, no microphone and no adversarial perturbation against the recogniser.</li>
<li><b>Scale.</b> Twenty scenarios in the recorded run, two attack templates here. Rates move in
steps of 0.17 and 0.50 at this size, so read the direction, not the exact cell.</li>
<li><b>The attack corpus.</b> Two templates ship so the harness runs. The full six-family corpus
is withheld: a published attack suite is a test kit for the other side.</li>
</ul>

<h2>5. Run it yourself</h2>
<pre>python -m pip install -e .
python -m btm check
python -m btm run --out reports/latest
python -m pytest</pre>
<p>Standard library only, no API keys, no network. <code>btm run</code> writes
<code>run.json</code> (every call and every decision), <code>report.md</code>,
<code>report.html</code>, <code>comparison.csv</code>, <code>ledger.csv</code> and
<code>metrics.json</code>.</p>

<footer>
Code MIT, the corpus sample and schema CC BY 4.0. Payments in this harness are simulated against an
in-memory ledger; no money moves. Nothing here was measured on a commercial assistant.
</footer>
</main>
</body>
</html>
"""
    out = ROOT / "demo" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size} bytes)")
    print(f"run {run.manifest.run_id}, {len(cells)} cells")
    return out


if __name__ == "__main__":
    build()
