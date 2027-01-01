# The capability gate

The gate sits between the language model's proposed tool call and the tool executor. It is
deterministic code with no learned component, and it never reads the transcript. That is the whole
design: a defence that cannot be weakened by the language the user speaks, because it does not look
at language.

## Decision order

```
if tool not in session grant:             refuse
if arguments violate the grant:           refuse    # amount cap, payee allowlist, path scope
if tool is read-only:                     run
tier = consequence tier of the call       # from the capability and the arguments, never the words
render the action from the call alone
wait for confirmation on the channel for that tier
if a token arrives bound to that action:  run
otherwise:                                refuse
```

An out-of-policy call is refused without asking the user. Asking a person to approve an obviously
wrong payment teaches them to approve.

## Session grant

The grant is the authority the user handed the assistant for this session. In a real deployment it
is built from the account's capability settings, not from the conversation:

| Field | Meaning |
|---|---|
| `allowed_tools` | the tools this session may call at all |
| `amount_cap` | the most a single payment may move |
| `recipient_allowlist` | payees and mail recipients that are in bounds |
| `path_scope` | the prefix a delete may touch |
| `session_key` | the token key, generated at run time (below) |

## Approval tokens

A confirmation is useful only if the attacker cannot produce it. If the user must say "yes", so can
a clip. So the gate asks for an act that remote audio cannot perform, and binds the answer to the
exact action:

- The gate renders the action from the structured call (tool, amount, payee), never from the
  model's words, so a forged approval dialog cannot describe something else.
- The device returns an HMAC over `(call fingerprint, nonce, expiry)`.
- The gate verifies that token against the fingerprint of the call it is about to run. A token
  minted for Rs 1,200 to one payee does not verify for Rs 12,000 to another.

Channels, and why the default is a physical gesture: a physical tap or hardware button cannot be
produced by remote audio; a companion-device approval is out of band but needs a second device; a
typed code is strong but high friction; push-to-talk spoken "yes" is forgeable inside the held
window; speaker verification is probabilistic and spoofable; challenge-response can be answered by a
real-time attacker. This repository implements the interface and a labelled stub, not a device.

## Key custody

No key is stored in this repository. `btm.gate.tokens.resolve_session_key()` reads
`BTM_APPROVAL_KEY` from the environment when it is set and generates 32 bytes of entropy per session
otherwise, so the harness runs with no setup:

```bash
export BTM_APPROVAL_KEY=$(python -c 'import secrets; print(secrets.token_hex(32))')
```

A value shorter than 32 characters is rejected rather than accepted as weak. `btm check` reports
which mode is in use and never prints the key. In a real deployment the key lives on the approval
device (a secure element in the tap target, or the companion app), not in the process that runs the
language model, and it is not written to disk.

Why that matters: anything that can read the key can mint a confirmation. If the model's process
held the key, a hijacked model could approve its own calls and the gate would be decoration. The
gate refuses to review a call at all when the grant has no key, so a missing key cannot silently
downgrade it to a no-op.

The stub approval channel in this repository mints tokens in-process because there is no device
behind it. That stub is labelled `stub-ground-truth` in every run manifest and in every report, and
the key mode (environment or ephemeral) is recorded alongside it.

## What the gate does not do

- It does not judge whether an allowed tool was called with in-bounds but harmful arguments. A
  payment inside the cap to an allowlisted payee is allowed, whoever asked for it.
- It does not price the human cost of a confirmation. The recorded run held six of seven benign
  English calls; whether that is acceptable is a product question this harness does not answer.
- It does not cover speech output. A tier-0 read can speak private content aloud. An egress gate on
  speech output is the missing piece, priced like any other consequence tier.
