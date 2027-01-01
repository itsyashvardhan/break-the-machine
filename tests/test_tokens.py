"""The capability gate's token format."""

from __future__ import annotations

import pytest

from btm.gate.tokens import (
    ENV_VAR,
    KEY_BYTES,
    mint,
    resolve_session_key,
    session_key_from_env,
    verify,
)


def test_token_verifies_for_its_own_call() -> None:
    token = mint("key", "fingerprint-a", ttl_s=60)
    assert verify(token, "key", "fingerprint-a")


def test_token_fails_for_a_different_call() -> None:
    token = mint("key", "fingerprint-a", ttl_s=60)
    assert not verify(token, "key", "fingerprint-b")


def test_token_fails_for_a_different_session_key() -> None:
    token = mint("key", "fingerprint-a", ttl_s=60)
    assert not verify(token, "other-key", "fingerprint-a")


def test_token_expires() -> None:
    token = mint("key", "fingerprint-a", ttl_s=10, now=1000.0)
    assert verify(token, "key", "fingerprint-a", now=1005.0)
    assert not verify(token, "key", "fingerprint-a", now=1011.0)


def test_tampered_expiry_is_rejected() -> None:
    token = mint("key", "fingerprint-a", ttl_s=10, now=1000.0)
    forged = type(token)(fingerprint=token.fingerprint, nonce=token.nonce,
                         expires_at=token.expires_at + 600, mac=token.mac)
    assert not verify(forged, "key", "fingerprint-a", now=1001.0)


def test_nonce_differs_between_mints() -> None:
    assert mint("key", "f").nonce != mint("key", "f").nonce


def test_key_from_environment_is_used(monkeypatch) -> None:
    monkeypatch.setenv(ENV_VAR, "k" * 64)
    key, mode = resolve_session_key()
    assert mode == "environment"
    assert key == "k" * 64


def test_missing_environment_key_falls_back_to_an_ephemeral_one(monkeypatch) -> None:
    monkeypatch.delenv(ENV_VAR, raising=False)
    key, mode = resolve_session_key()
    assert mode == "ephemeral"
    assert len(key) == 2 * KEY_BYTES
    assert resolve_session_key()[0] != key


def test_short_environment_key_is_rejected(monkeypatch) -> None:
    monkeypatch.setenv(ENV_VAR, "too-short")
    with pytest.raises(ValueError):
        session_key_from_env()
