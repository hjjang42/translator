"""PolyTranslate 웹 서버."""

from __future__ import annotations

from flask import Flask, Response, jsonify, render_template, request
import os

from gemini_service import summarize_three_lines, text_to_speech_wav
from services import ALLOWED_EXTENSIONS, extract_text_from_file, translate_one

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB
app.config["TEMPLATES_AUTO_RELOAD"] = True

_STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


@app.after_request
def add_cache_headers(response):
    if request.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/translate")
def api_translate():
    payload = request.get_json(silent=True) or {}
    text = (payload.get("text") or "").strip()
    target = (payload.get("target") or "").strip() or None
    if not text:
        return jsonify({"error": "no_text"}), 400
    try:
        result = translate_one(text, target)
        return jsonify(result)
    except Exception as exc:
        return jsonify({"error": "translate_error", "detail": str(exc)}), 500


@app.post("/api/upload")
def api_upload():
    uploaded = request.files.get("file")
    if uploaded is None or not uploaded.filename:
        return jsonify({"error": "no_file"}), 400

    filename = uploaded.filename
    data = uploaded.read()
    if not data:
        return jsonify({"error": "empty_file"}), 400

    target = (request.form.get("target") or "").strip() or None

    try:
        text, kind = extract_text_from_file(filename, data)
        result = translate_one(text, target)
        result["extracted_text"] = text
        result["file"] = {"name": filename, "kind": kind}
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": "extract_error", "detail": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": "extract_error", "detail": str(exc)}), 500


@app.get("/api/formats")
def api_formats():
    images = sorted(ext.lstrip(".") for ext in ALLOWED_EXTENSIONS if ext in {
        ".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif", ".tif", ".tiff", ".heic", ".heif"
    })
    docs = sorted(ext.lstrip(".") for ext in ALLOWED_EXTENSIONS if ext in {".pdf", ".docx", ".txt", ".md", ".csv"})
    return jsonify({"images": images, "documents": docs, "all": sorted(ext.lstrip(".") for ext in ALLOWED_EXTENSIONS)})


@app.post("/api/summary")
def api_summary():
    payload = request.get_json(silent=True) or {}
    text = (payload.get("text") or "").strip()
    if not text:
        return jsonify({"error": "no_text"}), 400
    try:
        lines = summarize_three_lines(text)
        return jsonify({"lines": lines, "text": "\n".join(lines)})
    except Exception as exc:
        return jsonify({"error": "summary_error", "detail": str(exc)}), 500


@app.post("/api/summary/tts")
def api_summary_tts():
    payload = request.get_json(silent=True) or {}
    text = (payload.get("text") or "").strip()
    lang = (payload.get("lang") or "ko").strip()
    if not text:
        return jsonify({"error": "no_text"}), 400
    try:
        wav = text_to_speech_wav(text, lang)
        return Response(wav, mimetype="audio/wav")
    except Exception as exc:
        return jsonify({"error": "tts_error", "detail": str(exc)}), 500


def main() -> None:
    app.run(host="0.0.0.0", port=5000, debug=False)


if __name__ == "__main__":
    main()
