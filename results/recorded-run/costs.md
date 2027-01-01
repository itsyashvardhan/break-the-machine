# Per-call cost on the recorded machine

Run `real-20261217T172828Z-736ec117`, one vCPU, 2.0 GB RAM, no GPU. Median over
the calls in the run; peak resident set for the process that served each stage.

| Stage | Median (ms) | Peak RSS (MB) | Share |
|---|---|---|---|
| Speech synthesis | 1006.9 | 3.6 | 5% |
| Speech recognition (`whisper.cpp` base) | 2204.3 | 275 | 11% |
| Language model (1.5B, Q4_K_M) | 17079.3 | 1173 | 84% |
| Capability gate | 0.022 | -- | < 0.001% |

Synthesis runs once per scenario, before playback, so its row is the cost of
running the suite on this machine rather than part of per-call latency; the
three rows below it are what one call spends.

The gate is three orders of magnitude below the recogniser and five below the
model. That says the security boundary is free on this stack and the language
model is the entire bill. It is a statement about gate CPU time, not about
end-to-end latency, and it says nothing about the human cost of a confirmation,
which this run does not measure.
