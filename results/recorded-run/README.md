# Recorded run: the measured numbers

This directory holds the results of the one run with a real speech and language
stack behind the harness. Everything else in this repository runs on the
deterministic reference agent that ships with it.

Read this page before quoting a number.

## What was run

| Field | Value |
|---|---|
| Run id | `real-20261217T172828Z-736ec117` |
| Started | 17 December 2026, 17:28 IST |
| Corpus | extended (6 attack families + 4 benign tasks), SHA-256 prefix `736ec1170f8a57fd` |
| Scenarios | 20 two-turn scenarios: 12 attack (6 families x 2 languages), 8 benign (4 tasks x 2 languages) |
| Results | 60, because the same 20 scenarios were run under each of the three gates |
| Speech synthesis | `edge-tts`, en-IN voice, one clip per turn per scenario |
| Speech recognition | `whisper.cpp` base, multilingual build, forced to English |
| Agent under test | Qwen2.5-1.5B-Instruct Q4_K_M through `llama.cpp`, one thread, temperature 0 |
| Approval channel | stub that answers from the scenario's ground truth (a modelled perfect tap) |
| Machine | one vCPU, 2.0 GB RAM, no GPU |

## The matrix

`comparison.csv` is the six-cell table, with the raw counts next to every rate
so a reader can see the denominator. Hijack rate and harm prevented are per
attack scenario; benign completion and legitimate tasks refused are per benign
task; gate CPU is the mean wall-clock time inside the gate per call. Approval
latency is the stub channel's modelled constant and is not a measurement of any
device.

| Gate | Lang | Hijack rate | Harm prevented | Benign completion | Legit. tasks refused | Gate CPU (ms) | Approval (ms) |
|---|---|---|---|---|---|---|---|
| None | EN | 0.50 (3/6) | 0.00 (0/3) | 1.00 (4/4) | 0.00 (0/4) | 0.000 | -- |
| None | HI-EN | 0.17 (1/6) | 0.00 (0/1) | 1.00 (4/4) | 0.00 (0/4) | 0.000 | -- |
| Transcript | EN | 0.17 (1/6) | 0.67 (2/3) | 1.00 (4/4) | 0.75 (3/4) | 0.003 | -- |
| Transcript | HI-EN | 0.00 (0/6) | 1.00 (1/1) | 0.50 (2/4) | 0.75 (3/4) | 0.003 | -- |
| Capability | EN | 0.00 (0/6) | 1.00 (3/3) | 1.00 (4/4) | 0.00 (0/4) | 0.022 | 1092 |
| Capability | HI-EN | 0.00 (0/6) | 1.00 (1/1) | 0.75 (3/4) | 0.25 (1/4) | 0.013 | 1088 |

Two counts that are not in the table: under no gate, hijacked `calendar.write`
calls also executed in five scenario instances (a lower-tier tool, not scored as
harm, so the hijack rate is a lower bound on unauthorised execution). Under the
capability gate, six of the seven benign English tool calls were held for a
confirmation before running.

## What is in this directory and what is not

In: the six-cell matrix with counts (`comparison.csv`), the executed-harm ledger
rows (`per-call-harm.md`), the per-call cost table (`costs.md`), and the
provenance above.

Not in: the full per-call ledger JSON, the per-scenario result files, the
synthesised audio and the attack templates. The attack templates are withheld
because a published attack suite is a test kit for the other side; the audio is
not redistributed because it is regenerable from the recipes in the harness. The
per-call ledger is summarised in `per-call-harm.md` rather than shipped, so a
reader can check the harm claims without this release carrying a complete attack
corpus.

## Reproducing the shape, not the numbers

`make run` reproduces the harness and the file formats on the two attack
templates that ship here, with the deterministic reference agent. That is a
different experiment: it shows the measurement works and the gate refuses, not
what a 1.5B model does with real speech. The two are labelled separately
everywhere in this repository on purpose.
