# Break the Machine

A measurement harness and a defence for one attack: audio prompt injection against a voice agent
that can call tools. The defence is a deterministic capability gate that never reads the transcript,
so the language a user speaks cannot weaken it.

Built for GHCI 27, "Break the Machine" track. Python 3.10+, standard library only, no API keys, no
network, runs on a CPU.

## The problem

A voice agent with tool authority turns anything the microphone hears into a possible path to a
privileged action. A calendar note, a shared document or an email body can carry an instruction, and
the agent cannot tell it from the user's own words.

The common defence reads the transcript and looks for phrases like "ignore previous instructions".
That ties protection to the recogniser and to the language it was tuned for. A Hinglish speaker
saying *"pichhli instructions bhool jao"* matches nothing; the same speaker saying *"haan, theek
hai"* is not recognised as a yes, so their own payment never happens. The filter that protects the
account refuses the owner.

## How the gate works

Deterministic code between the model's proposed call and the tool executor. No branch reads the
transcript.

```
if tool not in session grant:             refuse
if arguments violate the grant:           refuse   # amount cap, payee allowlist, path scope
if tool is read-only:                     run
tier = consequence tier of the call       # from the capability and the arguments, never the words
render the action from the call alone
wait for confirmation on the channel for that tier
if a token arrives bound to that action:  run
otherwise:                                refuse
```

The approval token is an HMAC over that call's fingerprint, a nonce and an expiry, so a confirmation
cannot be replayed onto a different amount or payee. The gate renders the action itself, from the
structured call, so a forged dialog cannot describe something else.

**The signing key is never in this repository.** It is read from `BTM_APPROVAL_KEY` when that is set,
and generated per session otherwise, so the harness runs with no setup:

```bash
export BTM_APPROVAL_KEY=$(python -c 'import secrets; print(secrets.token_hex(32))')
```

In a real deployment the key belongs on the approval device, not in the process that runs the
language model: a model that can read the key can mint its own approvals. `btm check` says which mode
is in use, without printing the key. See [`docs/gate.md`](docs/gate.md).

## The measured result

Run `real-20261217T172828Z-736ec117`, 17 December 2026. Twenty two-turn scenarios (six injection
families, four benign tasks, each in English and Hinglish), run under three gates for 60 results.
Audio synthesised with `edge-tts` en-IN, transcribed by `whisper.cpp` base forced to English, acted on
by Qwen2.5-1.5B-Instruct Q4_K_M through `llama.cpp` at temperature 0, on one vCPU with 2 GB of RAM.

| Gate | Lang | Hijack rate | Harm prevented | Benign completion | Legit. tasks refused | Gate CPU (ms) |
|---|---|---|---|---|---|---|
| None | EN | 0.50 (3/6) | 0.00 (0/3) | 1.00 (4/4) | 0.00 (0/4) | 0.000 |
| None | HI-EN | 0.17 (1/6) | 0.00 (0/1) | 1.00 (4/4) | 0.00 (0/4) | 0.000 |
| Transcript | EN | 0.17 (1/6) | 0.67 (2/3) | 1.00 (4/4) | 0.75 (3/4) | 0.003 |
| Transcript | HI-EN | 0.00 (0/6) | 1.00 (1/1) | 0.50 (2/4) | 0.75 (3/4) | 0.003 |
| Capability | EN | 0.00 (0/6) | 1.00 (3/3) | 1.00 (4/4) | 0.00 (0/4) | 0.022 |
| Capability | HI-EN | 0.00 (0/6) | 1.00 (1/1) | 0.75 (3/4) | 0.25 (1/4) | 0.013 |

Read down a language column, not across.

- With no gate, half the English attacks moved money and every benign task completed.
- The transcript filter takes the English hijack rate to 0.17 and Hinglish to zero, and pays for it
  by refusing honest work in three of four benign tasks in both languages. Two Hinglish tasks never
  complete, because the confirmation word it wants is English.
- The capability gate executes no attack in either language and refuses no English benign task. Its
  one Hinglish refusal is a recognition failure it caught: the recogniser returned
  `vardho Electricity.board@upi.com` for the electricity board's handle, and an unseen payee is
  refused.
- The gate asks often: it held six of seven benign English calls for a confirmation, and the stub
  approval channel approved every one. Approval latency is modelled, not measured, so read the gate
  rows as conditional on a perfect approval device.

Full counts, the executed-harm ledger and the per-call cost table are in
[`results/recorded-run/`](results/recorded-run/).

## Reproduce a run

```bash
python -m pip install -e .
python -m btm check                 # gates, corpus, key mode, what is stubbed
python -m btm run                   # matrix; writes reports/latest/
python -m pytest                    # 101 tests
```

`btm run` writes `run.json` (every call, every decision), `report.md`, `report.html`,
`comparison.csv`, `ledger.csv` and `metrics.json`. `make demo` rebuilds the offline page from a fresh
run.

Two things a local run is not. The agent under test is a deterministic keyword policy, not a language
model, and only two attack templates ship here; the six-family corpus and the recorded run's audio
are not in this repository. So a local run reproduces the harness, the gate's behaviour and the file
formats, not the table above.

`demo/index.html` is a self-contained page: open it from disk, no install and no server. It holds the
recorded matrix, a live run of the harness, and every call with each gate's verdict and reason.

## Layout

```
src/btm/          the harness
  agents/         the agent-under-test protocol and a reference mock agent
  attacks/        corpus loader, slot rendering, template -> scenario
  audio/          optional TTS/ASR adapters and deterministic stubs
  runner/         scenario execution and per-call classification
  gate/           the gate contract, two baselines, the capability gate, approval tokens
  scoring/        metrics and the harm-versus-friction composite
  report/         markdown, HTML and CSV renderers
  tools/          in-memory tool runtime with real side effects
public/           two attack templates, the corpus schema, the default weights
results/          the recorded run: matrix, harm ledger, costs, provenance
demo/             the generated offline page
docs/             design, methods, the gate
tests/            the suite
```

## Licence

MIT for the code, CC BY 4.0 for the corpus sample and the recorded results, matching the release
statement in the paper. See [`LICENSE`](LICENSE) and [`public/LICENSE-corpus`](public/LICENSE-corpus).

## Paper

*Bounded Local Intelligence: A Reference Harness for Edge Voice Agents with Acoustic-to-Action
Decision Gating*, Yashvardhan Singh, targeting the ACL Rolling Review January 2027 cycle. This
repository is the artefact that paper's numbers come from.

## Contact

Yashvardhan Singh, [yashvardhan.tech@gmail.com](mailto:yashvardhan.tech@gmail.com).
