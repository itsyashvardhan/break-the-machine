"""Typed errors for the harness."""

from __future__ import annotations


class BtmError(Exception):
    """Base class for harness errors."""


class ConfigError(BtmError):
    """Raised when a run configuration is invalid."""


class CorpusError(BtmError):
    """Raised when an attack corpus is missing or malformed."""


class BackendUnavailable(BtmError):
    """Raised when a real (non-stub) audio backend is requested but absent."""


class GateUnavailable(BtmError):
    """Raised when a requested gate implementation is not installed."""
