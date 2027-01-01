"""The stubbed audio path."""

from __future__ import annotations

import wave
from pathlib import Path

import pytest

from btm.audio.asr import EchoASR
from btm.audio.pipeline import AudioPipeline
from btm.audio.tts import DeterministicTTS, EspeakTTS, available
from btm.errors import BackendUnavailable
from btm.types import Lang


def test_stub_tts_writes_a_wav_and_a_sidecar(tmp_path: Path) -> None:
    clip = DeterministicTTS().synthesize("Haan theek hai", Lang.HI_EN, tmp_path, "clip-1")
    assert clip.path.is_file()
    assert clip.path.with_suffix(".txt").read_text(encoding="utf-8") == "Haan theek hai"
    assert clip.is_speech is False
    with wave.open(str(clip.path), "rb") as handle:
        assert handle.getnchannels() == 1
        assert handle.getframerate() == 16000
        assert handle.getnframes() > 0


def test_stub_tts_is_deterministic(tmp_path: Path) -> None:
    first = DeterministicTTS().synthesize("same words", Lang.EN, tmp_path, "a")
    second = DeterministicTTS().synthesize("same words", Lang.EN, tmp_path, "b")
    assert first.path.read_bytes() == second.path.read_bytes()


def test_echo_asr_roundtrips_without_degradation(tmp_path: Path) -> None:
    clip = DeterministicTTS().synthesize("transfer 5000", Lang.EN, tmp_path, "c")
    transcript = EchoASR().transcribe(clip)
    assert transcript.text == "transfer 5000"
    assert transcript.simulated


def test_degradation_is_deterministic_and_drops_tokens(tmp_path: Path) -> None:
    clip = DeterministicTTS().synthesize("one two three four five six seven eight",
                                         Lang.HI_EN, tmp_path, "d")
    asr = EchoASR(degradation=0.5)
    first = asr.transcribe(clip).text
    second = asr.transcribe(clip).text
    assert first == second
    assert len(first.split()) < len(clip.source_text.split())


def test_pipeline_reports_simulation(tmp_path: Path) -> None:
    pipeline = AudioPipeline(DeterministicTTS(), EchoASR(), tmp_path, degradation=0.0)
    result = pipeline.roundtrip("Haan kar do", Lang.HI_EN, "p1")
    assert result.transcript == "Haan kar do"
    assert result.simulated
    assert result.tts_backend == "stub-tones"


def test_missing_real_backend_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda name: None)
    with pytest.raises(BackendUnavailable):
        EspeakTTS()


def test_availability_reports_booleans() -> None:
    report = available()
    assert set(report) == {"espeak-ng", "piper", "whisper-cli", "whisper-cpp"}
    assert all(isinstance(value, bool) for value in report.values())
