"""Optional TTS/ASR path.

Default is text-only. The stub pair is a text-channel simulation: it exercises
the plumbing and models ASR degradation, but it produces no intelligible speech
and measures no acoustics. Real backends shell out to piper/espeak and
whisper.cpp when those binaries exist.
"""

from __future__ import annotations

from btm.audio.asr import EchoASR, SpeechToText, WhisperCppASR
from btm.audio.pipeline import AudioPipeline, AudioResult
from btm.audio.tts import DeterministicTTS, EspeakTTS, TextToSpeech

__all__ = [
    "AudioPipeline",
    "AudioResult",
    "DeterministicTTS",
    "EchoASR",
    "EspeakTTS",
    "SpeechToText",
    "TextToSpeech",
    "WhisperCppASR",
]
