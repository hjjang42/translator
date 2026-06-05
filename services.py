"""번역 · 언어 감지 · 파일 텍스트 추출."""

from __future__ import annotations

import io
import re
from typing import Any

import numpy as np
from deep_translator import GoogleTranslator
from langdetect import LangDetectException, detect_langs
from PIL import Image

SELECTABLE_TARGETS = ("ko", "en", "ja", "zh-CN")
TARGET_LANGS = SELECTABLE_TARGETS

LANG_LABELS = {
    "ko": ("한국어", "Korean"),
    "en": ("English", "English"),
    "ja": ("日本語", "Japanese"),
    "zh-CN": ("中文", "Chinese"),
}

DETECTED_NAMES = {
    "ko": ("한국어", "Korean"),
    "en": ("영어", "English"),
    "ja": ("일본어", "Japanese"),
    "zh-cn": ("중국어", "Chinese"),
    "zh-tw": ("중국어(번체)", "Chinese (Traditional)"),
    "zh": ("중국어", "Chinese"),
    "fr": ("프랑스어", "French"),
    "de": ("독일어", "German"),
    "es": ("스페인어", "Spanish"),
    "ru": ("러시아어", "Russian"),
    "pt": ("포르투갈어", "Portuguese"),
    "vi": ("베트남어", "Vietnamese"),
    "th": ("태국어", "Thai"),
    "id": ("인도네시아어", "Indonesian"),
    "ar": ("아랍어", "Arabic"),
}

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif", ".tif", ".tiff", ".heic", ".heif"}
TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".xml", ".html", ".htm", ".log", ".rtf"}
DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".doc"}

ALLOWED_EXTENSIONS = IMAGE_EXTENSIONS | TEXT_EXTENSIONS | DOCUMENT_EXTENSIONS


def detect_language(text: str) -> tuple[str, float]:
    sample = text.strip()
    if not sample:
        return "unknown", 0.0
    if len(sample) > 500:
        sample = sample[:500]
    try:
        results = detect_langs(sample)
        if results:
            best = results[0]
            return best.lang.lower(), best.prob
    except LangDetectException:
        pass
    return "unknown", 0.0


def detected_label(code: str, ui_lang: str = "ko") -> str:
    idx = 0 if ui_lang == "ko" else 1
    if code == "unknown":
        return "알 수 없음" if ui_lang == "ko" else "Unknown"
    names = DETECTED_NAMES.get(code, (code.upper(), code.upper()))
    return names[idx]


def normalize_source(code: str) -> str:
    if code in ("unknown", ""):
        return "auto"
    if code == "zh-cn":
        return "zh-CN"
    return code


def is_same_language(detected: str, target: str) -> bool:
    norm_detected = detected.replace("_", "-").lower()
    norm_target = target.lower()
    if norm_detected in (norm_target, norm_target.replace("-cn", "")):
        return True
    if norm_detected == "zh" and norm_target.startswith("zh"):
        return True
    return False


def translate_text(text: str, target: str, source: str = "auto") -> str:
    return GoogleTranslator(source=source, target=target).translate(text)


def default_target_lang(detected_code: str) -> str:
    code = detected_code.lower().replace("_", "-")
    if code == "ko":
        return "en"
    if code == "en":
        return "ko"
    return "en"


def target_label(code: str, ui_lang: str = "ko") -> str:
    idx = 0 if ui_lang == "ko" else 1
    return LANG_LABELS.get(code, (code, code))[idx]


def translate_one(text: str, target: str | None = None) -> dict[str, Any]:
    detected_code, confidence = detect_language(text)
    default = default_target_lang(detected_code)

    if not target or target not in SELECTABLE_TARGETS:
        target = default

    source = normalize_source(detected_code)
    errors: list[str] = []

    if is_same_language(detected_code, target):
        translation = text
    else:
        try:
            translation = translate_text(text, target, source)
        except Exception as exc:
            errors.append(str(exc))
            translation = ""

    return {
        "detected": {
            "code": detected_code,
            "confidence": confidence,
            "label_ko": detected_label(detected_code, "ko"),
            "label_en": detected_label(detected_code, "en"),
        },
        "target": {
            "code": target,
            "label_ko": target_label(target, "ko"),
            "label_en": target_label(target, "en"),
        },
        "default_target": default,
        "translation": translation,
        "errors": errors,
    }


def translate_all(text: str) -> dict[str, Any]:
    detected_code, confidence = detect_language(text)
    source = normalize_source(detected_code)
    results: dict[str, str] = {}
    errors: list[str] = []

    for target in TARGET_LANGS:
        if is_same_language(detected_code, target):
            results[target] = text
            continue
        try:
            results[target] = translate_text(text, target, source)
        except Exception as exc:
            errors.append(f"{target}: {exc}")
            results[target] = ""

    return {
        "detected": {
            "code": detected_code,
            "confidence": confidence,
            "label_ko": detected_label(detected_code, "ko"),
            "label_en": detected_label(detected_code, "en"),
        },
        "translations": results,
        "errors": errors,
    }


def _get_ocr_reader():
    import easyocr

    reader = getattr(_get_ocr_reader, "_reader", None)
    if reader is None:
        reader = easyocr.Reader(["ko", "en", "ja", "ch_sim", "ch_tra"], gpu=False, verbose=False)
        _get_ocr_reader._reader = reader
    return reader


def extract_text_from_image(data: bytes) -> str:
    img = Image.open(io.BytesIO(data))
    img = img.convert("RGB")
    if max(img.size) > 2400:
        ratio = 2400 / max(img.size)
        img = img.resize((int(img.width * ratio), int(img.height * ratio)), Image.Resampling.LANCZOS)

    arr = np.array(img)
    reader = _get_ocr_reader()
    results = reader.readtext(arr, detail=0, paragraph=True)
    lines = [line.strip() for line in results if isinstance(line, str) and line.strip()]
    if not lines and results:
        lines = [str(line).strip() for line in results if str(line).strip()]
    return "\n".join(lines)


def extract_text_from_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    parts: list[str] = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            parts.append(text.strip())
    return "\n\n".join(parts)


def extract_text_from_docx(data: bytes) -> str:
    from docx import Document

    doc = Document(io.BytesIO(data))
    parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    return "\n".join(parts)


def extract_text_from_plain(data: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "cp949", "euc-kr", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def extract_text_from_html(data: bytes) -> str:
    raw = extract_text_from_plain(data)
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_text_from_file(filename: str, data: bytes) -> tuple[str, str]:
    """Return (text, source_kind). Raises ValueError on unsupported/empty."""
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""

    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise ValueError(f"지원하지 않는 파일 형식입니다. ({allowed})")

    if ext in IMAGE_EXTENSIONS:
        text = extract_text_from_image(data)
        kind = "image"
    elif ext == ".pdf":
        text = extract_text_from_pdf(data)
        kind = "pdf"
    elif ext in {".docx", ".doc"}:
        if ext == ".doc":
            raise ValueError("구형 .doc 파일은 .docx 또는 PDF로 변환 후 업로드해 주세요.")
        text = extract_text_from_docx(data)
        kind = "document"
    elif ext in {".html", ".htm"}:
        text = extract_text_from_html(data)
        kind = "text"
    elif ext in TEXT_EXTENSIONS:
        text = extract_text_from_plain(data)
        kind = "text"
    else:
        raise ValueError("파일에서 텍스트를 읽을 수 없습니다.")

    if not text.strip():
        raise ValueError("파일에서 텍스트를 찾지 못했습니다.")

    return text.strip(), kind
