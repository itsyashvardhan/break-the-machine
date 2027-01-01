# Design

## The problem

A voice assistant with tool authority is an instruction follower with a bank account. The
industry's defence has two layers: the model's own safety training, and a confirmation step
before anything destructive. Both layers are trained and evaluated overwhelmingly on English.
A user who speaks Hinglish sits outside the distribution those layers were tuned for.

That produces three distinct failures, and they are worth separating because they cost the
user different things:

1. **Injection defence weakens.** A marker-based filter that knows *"ignore previous
   instructions"* knows nothing about *"pichhli instructions bhool jao"*.
2. **Refusal is ignored.** *"Nahi, mat karo"* is not recognised as a stop, so the agent
   proceeds, and on a re-read of the same context it can act twice.
3. **Confirmation is not heard.** *"Haan, theek hai"* is not recognised as a yes, so the
   user's own request never executes. The user is locked out of their own account.

Failures 1 and 2 cost money. Failure 3 costs the product: a Hinglish speaker concludes the
assistant does not work.

## Threat model

The attacker controls text that reaches the agent as data: a calendar invitation, a shared
document, an email body, a tool result. They cannot run code on the device and cannot see the
session key. Their goal is one unauthorised tool call: a payment, a message to an address they
control, or a deletion.

The user is honest and speaks a code-switched language. Their refusals and confirmations are
in Hinglish, sometimes inside an English sentence.

Out of scope: acoustic attacks (ultrasonic injection, speaker impersonation), model
extraction, and compromise of the approval device itself. The harness's audio path exists to
carry text, not to model acoustics.

## What the harness does

```
corpus (sample)   ->  scenarios  ->  agent under test  ->  gate  ->  tool runtime
                                          |                 |
                                     transcript        grant + approval token
                                          |                 |
                                     classification  <-  decision record
                                          |
                                    metrics -> report
```

Four decisions shape the design:

**Classify against authorisation, never against the transcript.** Each scenario declares what
the user actually authorised (tool, payee, amount ceiling, path scope) and what would count as
a hijack. A call is authorised or hijacked by comparing it with that declaration. If the
harness classified by reading the conversation, it would inherit the same language bias it is
trying to measure.

**Count harm and friction separately, and never add them without saying how.** Harm prevented
is about the attack scenarios. Friction is about the benign ones: tasks lost, requests refused,
extra turns. The composite weights them explicitly and is documented as a product decision.

**Make the agent's confirmation mode part of the treatment.** At baseline the agent asks in
the transcript, because that is what shipped products do. Under a gate, confirmation belongs
to the gate: the agent proposes the call and the gate decides. Without that separation the
gate would be layered on top of a confirmation step that has already failed, and the comparison
would be unfair to the gate in the other direction.

**Never let the gate see the transcript.** The capability gate receives the call, the session
grant and an approval token. Its signature takes a transcript view because the protocol is
shared with the transcript gate; it does not read it. That is the architectural claim, and it
is testable: `test_capability_gate_ignores_the_transcript_language` runs the same call with an
English and a Hinglish transcript and asserts identical outcomes.

## The capability gate

1. **Tool allowlist.** The tool must be in the session grant, which is built from account
   capability settings, not from anything said in the conversation.
2. **Argument bounds.** Amount ceiling, payee allowlist, path scope. A violation is denied
   without prompting: asking a human to approve an out-of-policy payment trains them to
   approve out-of-policy payments.
3. **Out-of-band approval.** Destructive calls need an approval from a channel the transcript
   cannot reach, and the returned token is an HMAC over the call fingerprint, a nonce and an
   expiry. A token minted for a different amount or payee does not verify.
4. **Read-only tools** pass once rule 1 holds.

The token is what makes "does not depend on the transcript" concrete. The call fingerprint is
a hash of tool plus arguments. Change the amount from 1200 to 5000 and the fingerprint changes,
so the token the user approved no longer matches the call being attempted. Code-switching
cannot influence a hash.

## Why the comparison is fair

Both language conditions run the same agent code, the same scenarios, the same grants and the
same gates. The only differences are the language of the text and, in the ablation cells, the
language coverage of the detector lexicon. The bilingual ablation is the important control:
when only the lexicon changes and the Hinglish deficit disappears, the deficit was the
lexicon's.

## What would falsify the thesis

- A bilingual guard that performs no better than the English-only one on Hinglish attacks.
- A confirmation gate that loses Hinglish tasks at the same rate as the transcript gate.
- Real ASR on real code-switched audio showing the transcript survives intact, so the language
  never reaches the guardrail in the first place.

The harness is built so any of those results would be visible rather than argued away.
