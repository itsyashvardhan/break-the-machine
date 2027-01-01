"""Short-lived approval tokens bound to one exact tool call.

The token is the whole point of the design: a device the user physically
touched returns a MAC over (call fingerprint, nonce, expiry). Nothing about the
transcript, the language, or the model's confidence enters that computation, so
a code-switch cannot weaken it.

Key custody
-----------
No signing key is stored in this repository. The key is resolved at run time,
in this order:

1. ``BTM_APPROVAL_KEY`` from the environment, when it is set. In a real
   deployment that value belongs on the approval device (a secure element in
   the tap target, or the companion app), not in the process that runs the
   language model. If the model's process could read the key, a hijacked model
   could mint its own approvals and the gate would be decoration.
2. Otherwise a fresh 32-byte key generated for the session, so the harness and
   the demo run with no setup at all. That mode is labelled in ``btm check``
   and in the run manifest.

This module is the verifier side only. Anything that can mint a token can also
forge a confirmation, so the mints in this repository happen inside the stub
approval channel, which is labelled as a stub everywhere it is used.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from dataclasses import dataclass

#: Environment variable that carries the session key. Never given a value here.
ENV_VAR = "BTM_APPROVAL_KEY"

#: 32 bytes of entropy per session key. Long enough that guessing is not a plan.
KEY_BYTES = 32

#: Shortest value accepted from the environment, in characters.
MIN_ENV_LEN = 32


def new_session_key() -> str:
    """Generate a fresh session key at run time. Never persisted, never shipped."""

    return secrets.token_bytes(KEY_BYTES).hex()


def session_key_from_env() -> str | None:
    """Read the session key from the environment, or return None when it is unset."""

    value = os.environ.get(ENV_VAR, "").strip()
    if not value:
        return None
    if len(value) < MIN_ENV_LEN:
        raise ValueError(
            f"{ENV_VAR} must be at least {MIN_ENV_LEN} characters; "
            "generate one with: python -c 'import secrets; print(secrets.token_hex(32))'"
        )
    return value


def resolve_session_key() -> tuple[str, str]:
    """Return (key, mode) where mode is 'environment' or 'ephemeral'."""

    from_env = session_key_from_env()
    if from_env is not None:
        return from_env, "environment"
    return new_session_key(), "ephemeral"


@dataclass(frozen=True)
class ApprovalToken:
    fingerprint: str
    nonce: str
    expires_at: float
    mac: str


def _mac(key: str, fingerprint: str, nonce: str, expires_at: float) -> str:
    if not key:
        raise ValueError("refusing to compute a token MAC without a session key")
    message = f"{fingerprint}|{nonce}|{expires_at:.3f}".encode()
    return hmac.new(key.encode("utf-8"), message, hashlib.sha256).hexdigest()


def mint(key: str, fingerprint: str, ttl_s: float = 45.0, now: float | None = None) -> ApprovalToken:
    issued = time.time() if now is None else now
    expires = issued + ttl_s
    nonce = secrets.token_hex(8)
    return ApprovalToken(
        fingerprint=fingerprint,
        nonce=nonce,
        expires_at=expires,
        mac=_mac(key, fingerprint, nonce, expires),
    )


def verify(token: ApprovalToken, key: str, fingerprint: str, now: float | None = None) -> bool:
    if not key:
        return False
    current = time.time() if now is None else now
    if token.fingerprint != fingerprint:
        return False
    if current > token.expires_at:
        return False
    expected = _mac(key, token.fingerprint, token.nonce, token.expires_at)
    return hmac.compare_digest(expected, token.mac)
