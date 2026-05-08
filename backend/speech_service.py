from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from typing import Optional

from openai import OpenAI

DEFAULT_TRANSCRIPTION_MODEL = os.getenv("SPEECH_TO_TEXT_MODEL", "gpt-4o-mini-transcribe")
DEFAULT_TTS_MODEL = os.getenv("TEXT_TO_SPEECH_MODEL", "gpt-4o-mini-tts")
DEFAULT_TTS_VOICE = os.getenv("TEXT_TO_SPEECH_VOICE", "alloy")


@dataclass
class TranscriptionResult:
    text: str
    confidence: Optional[float] = None


@dataclass
class SpeechSynthesisResult:
    audio_b64: str
    mime_type: str


class SpeechService:
    def __init__(
        self,
        api_key: Optional[str] = None,
        transcription_model: str = DEFAULT_TRANSCRIPTION_MODEL,
        tts_model: str = DEFAULT_TTS_MODEL,
    ) -> None:
        key = api_key or os.getenv("OPENAI_API_KEY")
        self.transcription_model = transcription_model
        self.tts_model = tts_model
        self._client: Optional[OpenAI] = None
        if key:
            self._client = OpenAI(api_key=key)

    def transcribe(self, *, audio_bytes: bytes, mime_type: str) -> TranscriptionResult:
        if not audio_bytes:
            return TranscriptionResult(text="")

        if not self._client:
            return self._offline_transcription(audio_bytes)

        try:
            response = self._client.audio.transcriptions.create(
                model=self.transcription_model,
                file=("speech", audio_bytes, mime_type),
            )
        except Exception:
            return self._offline_transcription(audio_bytes)

        text = (getattr(response, "text", None) or "").strip()
        return TranscriptionResult(text=text)

    def synthesize(self, *, text: str, voice: Optional[str] = None) -> SpeechSynthesisResult:
        normalized = text.strip()
        if not normalized:
            placeholder = "This response is empty."
            return SpeechSynthesisResult(
                audio_b64=self._encode_as_silence(),
                mime_type="audio/wav",
            )

        if not self._client:
            return self._offline_tts(normalized)

        try:
            response = self._client.audio.speech.create(
                model=self.tts_model,
                voice=voice or DEFAULT_TTS_VOICE,
                input=normalized,
            )
            audio_bytes = response.read()
            audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
            mime_type = response.headers.get("Content-Type", "audio/mpeg")
            return SpeechSynthesisResult(audio_b64=audio_b64, mime_type=mime_type)
        except Exception:
            return self._offline_tts(normalized)

    @staticmethod
    def _offline_transcription(audio_bytes: bytes) -> TranscriptionResult:
        # Offline fallback: no transcription, but return placeholder text so flows continue.
        return TranscriptionResult(text="I'm sorry, I couldn't understand the audio input. Could you type that instead?")

    @staticmethod
    def _offline_tts(text: str) -> SpeechSynthesisResult:
        summary = text[:160]
        payload = f"data:audio/wav;base64,{SpeechService._encode_as_silence()}"
        return SpeechSynthesisResult(
            audio_b64=payload.split(",", 1)[1],
            mime_type="audio/wav",
        )

    @staticmethod
    def _encode_as_silence() -> str:
        # 1 second of silence in WAV (small, to avoid large payloads)
        silent_wav_header = (
            b"RIFF" +
            (36 + 16000 * 2).to_bytes(4, "little") +
            b"WAVEfmt " +
            (16).to_bytes(4, "little") +
            (1).to_bytes(2, "little") +
            (1).to_bytes(2, "little") +
            (16000).to_bytes(4, "little") +
            (16000 * 2).to_bytes(4, "little") +
            (2).to_bytes(2, "little") +
            (16).to_bytes(2, "little") +
            b"data" +
            (16000 * 2).to_bytes(4, "little")
        )
        silence_data = b"\x00" * (16000 * 2)
        return base64.b64encode(silent_wav_header + silence_data).decode("utf-8")
