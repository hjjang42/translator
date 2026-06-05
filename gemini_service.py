"""Gemini 요약 · TTS."""

from __future__ import annotations

import base64
import io
import os
import re
import wave
from pathlib import Path

from dotenv import load_dotenv

# workspace 루트 또는 translator 폴더의 .env
_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_ROOT / ".env")
load_dotenv(Path(__file__).resolve().parent / ".env")

GEMINI_MODEL = "gemini-2.5-flash"
TTS_MODEL = "gemini-2.5-flash-preview-tts"

VOICE_BY_LANG = {
    "ko": "Kore",
    "en": "Kore",
    "ja": "Kore",
    "zh": "Kore",
    "zh-cn": "Kore",
    "default": "Kore",
}


def _get_client():
    from google import genai

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY가 .env에 설정되어 있지 않습니다.")
    return genai.Client(api_key=api_key)


def _clean_summary_lines(raw: str) -> list[str]:
    lines: list[str] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        line = re.sub(r"^[-*•]\s*", "", line)
        line = re.sub(r"^\d+[\.\)]\s*", "", line)
        lines.append(line)
    if len(lines) < 3:
        merged = " ".join(lines)
        if merged:
            chunk = max(1, len(merged) // 3)
            lines = []
            start = 0
            for _ in range(3):
                end = start + chunk if _ < 2 else len(merged)
                part = merged[start:end].strip()
                if part:
                    lines.append(part)
                start = end
    while len(lines) < 3:
        lines.append("")
    return lines[:3]


def summarize_three_lines(text: str) -> list[str]:
    from google.genai import types

    sample = text.strip()
    if not sample:
        raise ValueError("요약할 텍스트가 없습니다.")
    if len(sample) > 12000:
        sample = sample[:12000]

    prompt = (
        "Summarize the following text in exactly 3 lines.\n"
        "Rules:\n"
        "- Each line is one complete sentence.\n"
        "- Use the same language as the source text.\n"
        "- No numbering, bullets, or labels.\n"
        "- Output only 3 lines separated by newlines.\n\n"
        f"Text:\n{sample}"
    )

    client = _get_client()
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.3),
    )
    raw = (response.text or "").strip()
    if not raw:
        raise RuntimeError("Gemini가 요약을 생성하지 못했습니다.")
    return _clean_summary_lines(raw)


def _extract_pcm(data) -> bytes:
    if isinstance(data, str):
        return base64.b64decode(data)
    if isinstance(data, bytes):
        try:
            return base64.b64decode(data, validate=True)
        except Exception:
            return data
    raise RuntimeError("TTS 오디오 데이터 형식을 인식할 수 없습니다.")


def pcm_to_wav(pcm: bytes, rate: int = 24000, channels: int = 1, sample_width: int = 2) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(rate)
        wf.writeframes(pcm)
    return buf.getvalue()


def text_to_speech_wav(text: str, lang_code: str = "ko") -> bytes:
    from google.genai import types

    spoken = text.strip()
    if not spoken:
        raise ValueError("TTS할 텍스트가 없습니다.")

    voice = VOICE_BY_LANG.get(lang_code.lower().replace("_", "-"), VOICE_BY_LANG["default"])

    client = _get_client()
    response = client.models.generate_content(
        model=TTS_MODEL,
        contents=f"Read the following text naturally and clearly:\n\n{spoken}",
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice),
                )
            ),
        ),
    )

    candidates = response.candidates or []
    if not candidates or not candidates[0].content or not candidates[0].content.parts:
        raise RuntimeError("TTS 응답이 비어 있습니다.")

    part = candidates[0].content.parts[0]
    inline = getattr(part, "inline_data", None)
    if inline is None or inline.data is None:
        raise RuntimeError("TTS 오디오 데이터를 찾을 수 없습니다.")

    pcm = _extract_pcm(inline.data)
    return pcm_to_wav(pcm)
