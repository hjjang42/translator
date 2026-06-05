"""다국어 번역 GUI — 텍스트 붙여넣기 및 이미지 OCR 번역."""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from deep_translator import GoogleTranslator
from langdetect import LangDetectException, detect_langs
from PIL import Image

# ── Theme ──────────────────────────────────────────────────────────────────
ACCENT = "#0d7377"
ACCENT_HOVER = "#095456"
ACCENT_LIGHT = "#e6f3f3"
BG = "#f4f7f7"
CARD = "#ffffff"
TEXT = "#1e293b"
TEXT_MUTED = "#64748b"
BORDER = "#d1e0e0"

TARGET_LANGS = ("ko", "en", "ja", "zh-CN")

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

STRINGS = {
    "ko": {
        "title": "PolyTranslate",
        "subtitle": "텍스트 · 이미지를 한·영·일·중 4개 언어로 번역",
        "input_label": "원문 입력",
        "input_placeholder": "텍스트를 붙여넣거나 아래에서 이미지를 선택하세요…",
        "translate": "번역",
        "clear": "지우기",
        "image": "이미지",
        "copy_all": "전체 복사",
        "detected": "감지된 언어",
        "detected_unknown": "알 수 없음",
        "translating": "번역 중…",
        "ocr_running": "이미지에서 텍스트 추출 중…",
        "ready": "준비됨",
        "paste_hint": "붙여넣기 시 자동 번역",
        "no_text": "번역할 텍스트가 없습니다.",
        "ocr_empty": "이미지에서 텍스트를 찾지 못했습니다.",
        "ocr_error": "이미지 처리 중 오류가 발생했습니다.",
        "translate_error": "번역 중 오류가 발생했습니다.",
        "copied": "클립보드에 복사되었습니다.",
        "image_dialog": "이미지 선택",
        "image_types": "이미지 파일",
        "all_files": "모든 파일",
    },
    "en": {
        "title": "PolyTranslate",
        "subtitle": "Translate text or images into Korean, English, Japanese & Chinese",
        "input_label": "Source text",
        "input_placeholder": "Paste text here or pick an image below…",
        "translate": "Translate",
        "clear": "Clear",
        "image": "Image",
        "copy_all": "Copy all",
        "detected": "Detected language",
        "detected_unknown": "Unknown",
        "translating": "Translating…",
        "ocr_running": "Extracting text from image…",
        "ready": "Ready",
        "paste_hint": "Auto-translate on paste",
        "no_text": "No text to translate.",
        "ocr_empty": "No text found in the image.",
        "ocr_error": "Failed to process the image.",
        "translate_error": "Translation failed.",
        "copied": "Copied to clipboard.",
        "image_dialog": "Select image",
        "image_types": "Image files",
        "all_files": "All files",
    },
}


def detect_language(text: str) -> tuple[str, float]:
    """Return (lang_code, confidence) or ('unknown', 0)."""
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


def translate_text(text: str, target: str, source: str = "auto") -> str:
    return GoogleTranslator(source=source, target=target).translate(text)


def run_ocr(image_path: str) -> str:
    import easyocr

    reader = getattr(run_ocr, "_reader", None)
    if reader is None:
        reader = easyocr.Reader(["ko", "en", "ja", "ch_sim", "ch_tra"], gpu=False, verbose=False)
        run_ocr._reader = reader

    results = reader.readtext(image_path, detail=0, paragraph=True)
    return "\n".join(line.strip() for line in results if line.strip())


class PolyTranslateApp:
    def __init__(self, root: ctk.CTk) -> None:
        self.root = root
        self.ui_lang = "ko"
        self._busy = False
        self._paste_after_id: str | None = None
        self._result_vars: dict[str, tk.StringVar] = {}

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self.root.title("PolyTranslate")
        self.root.minsize(720, 640)
        self.root.geometry("860x720")
        self.root.configure(fg_color=BG)

        self._build_ui()
        self._apply_ui_language()

    def _t(self, key: str) -> str:
        return STRINGS[self.ui_lang][key]

    def _build_ui(self) -> None:
        self._header = ctk.CTkFrame(self.root, fg_color=BG, corner_radius=0)
        self._header.pack(fill="x", padx=28, pady=(24, 0))

        title_row = ctk.CTkFrame(self._header, fg_color="transparent")
        title_row.pack(fill="x")

        self._title_label = ctk.CTkLabel(
            title_row,
            text="PolyTranslate",
            font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"),
            text_color=TEXT,
            anchor="w",
        )
        self._title_label.pack(side="left")

        lang_switch = ctk.CTkFrame(title_row, fg_color="transparent")
        lang_switch.pack(side="right")

        self._ui_ko_btn = ctk.CTkButton(
            lang_switch,
            text="한국어",
            width=72,
            height=32,
            corner_radius=16,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda: self._set_ui_lang("ko"),
        )
        self._ui_ko_btn.pack(side="left", padx=(0, 6))

        self._ui_en_btn = ctk.CTkButton(
            lang_switch,
            text="English",
            width=72,
            height=32,
            corner_radius=16,
            fg_color=CARD,
            hover_color=ACCENT_LIGHT,
            text_color=TEXT_MUTED,
            border_width=1,
            border_color=BORDER,
            font=ctk.CTkFont(size=13),
            command=lambda: self._set_ui_lang("en"),
        )
        self._ui_en_btn.pack(side="left")

        self._subtitle_label = ctk.CTkLabel(
            self._header,
            text="",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_MUTED,
            anchor="w",
        )
        self._subtitle_label.pack(fill="x", pady=(4, 16))

        input_card = ctk.CTkFrame(self.root, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
        input_card.pack(fill="x", padx=28, pady=(0, 12))

        input_inner = ctk.CTkFrame(input_card, fg_color="transparent")
        input_inner.pack(fill="both", expand=True, padx=18, pady=16)

        input_top = ctk.CTkFrame(input_inner, fg_color="transparent")
        input_top.pack(fill="x", pady=(0, 8))

        self._input_label = ctk.CTkLabel(
            input_top,
            text="",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT,
            anchor="w",
        )
        self._input_label.pack(side="left")

        self._paste_hint = ctk.CTkLabel(
            input_top,
            text="",
            font=ctk.CTkFont(size=11),
            text_color=ACCENT,
            anchor="e",
        )
        self._paste_hint.pack(side="right")

        self._input_box = ctk.CTkTextbox(
            input_inner,
            height=120,
            corner_radius=10,
            border_width=1,
            border_color=BORDER,
            fg_color=BG,
            text_color=TEXT,
            font=ctk.CTkFont(size=14),
            wrap="word",
        )
        self._input_box.pack(fill="x")
        self._input_box.bind("<<Paste>>", self._on_paste)
        self._input_box.bind("<KeyRelease>", self._on_input_change)

        btn_row = ctk.CTkFrame(input_inner, fg_color="transparent")
        btn_row.pack(fill="x", pady=(12, 0))

        self._image_btn = ctk.CTkButton(
            btn_row,
            text="",
            width=110,
            height=36,
            corner_radius=10,
            fg_color=CARD,
            hover_color=ACCENT_LIGHT,
            text_color=ACCENT,
            border_width=1,
            border_color=ACCENT,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._pick_image,
        )
        self._image_btn.pack(side="left")

        self._clear_btn = ctk.CTkButton(
            btn_row,
            text="",
            width=90,
            height=36,
            corner_radius=10,
            fg_color=CARD,
            hover_color=ACCENT_LIGHT,
            text_color=TEXT_MUTED,
            border_width=1,
            border_color=BORDER,
            font=ctk.CTkFont(size=13),
            command=self._clear_all,
        )
        self._clear_btn.pack(side="left", padx=(8, 0))

        self._translate_btn = ctk.CTkButton(
            btn_row,
            text="",
            width=120,
            height=36,
            corner_radius=10,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._start_translate,
        )
        self._translate_btn.pack(side="right")

        detect_row = ctk.CTkFrame(self.root, fg_color="transparent")
        detect_row.pack(fill="x", padx=28, pady=(0, 8))

        self._detected_prefix = ctk.CTkLabel(
            detect_row,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
        )
        self._detected_prefix.pack(side="left")

        self._detected_value = ctk.CTkLabel(
            detect_row,
            text="—",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=ACCENT,
        )
        self._detected_value.pack(side="left", padx=(6, 0))

        self._results_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        self._results_frame.pack(fill="both", expand=True, padx=28, pady=(0, 8))
        self._results_frame.grid_columnconfigure((0, 1), weight=1, uniform="col")
        self._results_frame.grid_rowconfigure((0, 1), weight=1, uniform="row")

        self._result_cards: dict[str, ctk.CTkFrame] = {}
        self._result_boxes: dict[str, ctk.CTkTextbox] = {}
        self._result_title_labels: dict[str, ctk.CTkLabel] = {}

        positions = [("ko", 0, 0), ("en", 0, 1), ("ja", 1, 0), ("zh-CN", 1, 1)]
        for code, row, col in positions:
            card, box, title = self._make_result_card(code)
            card.grid(row=row, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 6 if col == 0 else 0), pady=(0 if row == 0 else 6, 6 if row == 0 else 0))
            self._result_cards[code] = card
            self._result_boxes[code] = box
            self._result_title_labels[code] = title
            self._result_vars[code] = tk.StringVar()

        footer = ctk.CTkFrame(self.root, fg_color="transparent")
        footer.pack(fill="x", padx=28, pady=(0, 20))

        self._copy_all_btn = ctk.CTkButton(
            footer,
            text="",
            width=100,
            height=32,
            corner_radius=8,
            fg_color="transparent",
            hover_color=ACCENT_LIGHT,
            text_color=ACCENT,
            font=ctk.CTkFont(size=12),
            command=self._copy_all_results,
        )
        self._copy_all_btn.pack(side="right")

        self._status_var = tk.StringVar(value="")
        self._status_label = ctk.CTkLabel(
            footer,
            textvariable=self._status_var,
            font=ctk.CTkFont(size=11),
            text_color=TEXT_MUTED,
            anchor="w",
        )
        self._status_label.pack(side="left", fill="x", expand=True)

    def _make_result_card(self, code: str) -> tuple[ctk.CTkFrame, ctk.CTkTextbox, ctk.CTkLabel]:
        card = ctk.CTkFrame(self._results_frame, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=14, pady=12)

        header = ctk.CTkFrame(inner, fg_color="transparent")
        header.pack(fill="x", pady=(0, 6))

        title = ctk.CTkLabel(
            header,
            text="",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=ACCENT,
            anchor="w",
        )
        title.pack(side="left")

        copy_btn = ctk.CTkButton(
            header,
            text="⎘",
            width=28,
            height=28,
            corner_radius=8,
            fg_color=ACCENT_LIGHT,
            hover_color=BORDER,
            text_color=ACCENT,
            font=ctk.CTkFont(size=14),
            command=lambda c=code: self._copy_single(c),
        )
        copy_btn.pack(side="right")

        box = ctk.CTkTextbox(
            inner,
            corner_radius=8,
            border_width=0,
            fg_color=BG,
            text_color=TEXT,
            font=ctk.CTkFont(size=13),
            wrap="word",
            state="disabled",
        )
        box.pack(fill="both", expand=True)
        return card, box, title

    def _set_ui_lang(self, lang: str) -> None:
        if lang == self.ui_lang:
            return
        self.ui_lang = lang
        self._apply_ui_language()

    def _apply_ui_language(self) -> None:
        active = {"fg_color": ACCENT, "hover_color": ACCENT_HOVER, "text_color": "#ffffff", "border_width": 0}
        inactive = {
            "fg_color": CARD,
            "hover_color": ACCENT_LIGHT,
            "text_color": TEXT_MUTED,
            "border_width": 1,
            "border_color": BORDER,
        }

        if self.ui_lang == "ko":
            self._ui_ko_btn.configure(**active, font=ctk.CTkFont(size=13, weight="bold"))
            self._ui_en_btn.configure(**inactive, font=ctk.CTkFont(size=13))
        else:
            self._ui_en_btn.configure(**active, font=ctk.CTkFont(size=13, weight="bold"))
            self._ui_ko_btn.configure(**inactive, font=ctk.CTkFont(size=13))

        self._subtitle_label.configure(text=self._t("subtitle"))
        self._input_label.configure(text=self._t("input_label"))
        self._paste_hint.configure(text=self._t("paste_hint"))
        self._image_btn.configure(text=f"📷  {self._t('image')}")
        self._clear_btn.configure(text=self._t("clear"))
        self._translate_btn.configure(text=self._t("translate"))
        self._detected_prefix.configure(text=self._t("detected"))
        self._copy_all_btn.configure(text=self._t("copy_all"))
        self._status_var.set(self._t("ready"))

        idx = 0 if self.ui_lang == "ko" else 1
        for code in TARGET_LANGS:
            self._result_title_labels[code].configure(text=LANG_LABELS[code][idx])

    def _format_detected(self, code: str, confidence: float) -> str:
        idx = 0 if self.ui_lang == "ko" else 1
        if code == "unknown":
            return self._t("detected_unknown")
        names = DETECTED_NAMES.get(code, (code.upper(), code.upper()))
        label = names[idx]
        if confidence > 0:
            return f"{label}  ({confidence:.0%})"
        return label

    def _get_input_text(self) -> str:
        return self._input_box.get("1.0", "end-1c").strip()

    def _set_busy(self, busy: bool, status: str | None = None) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self._translate_btn.configure(state=state)
        self._image_btn.configure(state=state)
        if status is not None:
            self._status_var.set(status)

    def _on_paste(self, _event: tk.Event | None = None) -> None:
        self.root.after(80, self._schedule_auto_translate)

    def _on_input_change(self, _event: tk.Event | None = None) -> None:
        if self._paste_after_id:
            self.root.after_cancel(self._paste_after_id)
        self._paste_after_id = self.root.after(600, self._schedule_auto_translate)

    def _schedule_auto_translate(self) -> None:
        self._paste_after_id = None
        text = self._get_input_text()
        if text and not self._busy:
            self._start_translate()

    def _start_translate(self) -> None:
        text = self._get_input_text()
        if not text:
            messagebox.showinfo("PolyTranslate", self._t("no_text"))
            return
        if self._busy:
            return

        detected_code, confidence = detect_language(text)
        self._detected_value.configure(text=self._format_detected(detected_code, confidence))
        self._set_busy(True, self._t("translating"))

        thread = threading.Thread(target=self._translate_worker, args=(text, detected_code), daemon=True)
        thread.start()

    def _translate_worker(self, text: str, detected_code: str) -> None:
        results: dict[str, str] = {}
        errors: list[str] = []

        source = "auto"
        if detected_code not in ("unknown", ""):
            source = detected_code
            if source == "zh-cn":
                source = "zh-CN"

        for target in TARGET_LANGS:
            norm_detected = detected_code.replace("_", "-").lower()
            norm_target = target.lower()
            if norm_detected in (norm_target, norm_target.replace("-cn", "")):
                results[target] = text
                continue
            try:
                results[target] = translate_text(text, target, source)
            except Exception as exc:
                errors.append(f"{target}: {exc}")
                results[target] = ""

        self.root.after(0, lambda: self._on_translate_done(results, errors))

    def _on_translate_done(self, results: dict[str, str], errors: list[str]) -> None:
        for code, value in results.items():
            box = self._result_boxes[code]
            box.configure(state="normal")
            box.delete("1.0", "end")
            box.insert("1.0", value)
            box.configure(state="disabled")

        self._set_busy(False, self._t("ready"))
        if errors:
            messagebox.showwarning("PolyTranslate", self._t("translate_error") + "\n" + "\n".join(errors[:3]))

    def _pick_image(self) -> None:
        if self._busy:
            return
        path = filedialog.askopenfilename(
            title=self._t("image_dialog"),
            filetypes=[
                (self._t("image_types"), "*.png;*.jpg;*.jpeg;*.bmp;*.webp;*.gif;*.tiff"),
                (self._t("all_files"), "*.*"),
            ],
        )
        if not path:
            return

        try:
            with Image.open(path) as img:
                img.verify()
        except Exception:
            messagebox.showerror("PolyTranslate", self._t("ocr_error"))
            return

        self._set_busy(True, self._t("ocr_running"))
        thread = threading.Thread(target=self._ocr_worker, args=(path,), daemon=True)
        thread.start()

    def _ocr_worker(self, path: str) -> None:
        try:
            text = run_ocr(path)
        except Exception as exc:
            self.root.after(0, lambda: self._on_ocr_failed(str(exc)))
            return
        self.root.after(0, lambda: self._on_ocr_done(text))

    def _on_ocr_done(self, text: str) -> None:
        self._set_busy(False)
        if not text.strip():
            messagebox.showinfo("PolyTranslate", self._t("ocr_empty"))
            self._status_var.set(self._t("ready"))
            return

        self._input_box.delete("1.0", "end")
        self._input_box.insert("1.0", text)
        self._start_translate()

    def _on_ocr_failed(self, detail: str) -> None:
        self._set_busy(False, self._t("ready"))
        messagebox.showerror("PolyTranslate", f"{self._t('ocr_error')}\n{detail}")

    def _clear_all(self) -> None:
        self._input_box.delete("1.0", "end")
        self._detected_value.configure(text="—")
        for code in TARGET_LANGS:
            box = self._result_boxes[code]
            box.configure(state="normal")
            box.delete("1.0", "end")
            box.configure(state="disabled")
        self._status_var.set(self._t("ready"))

    def _copy_single(self, code: str) -> None:
        box = self._result_boxes[code]
        text = box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self._status_var.set(self._t("copied"))

    def _copy_all_results(self) -> None:
        idx = 0 if self.ui_lang == "ko" else 1
        parts: list[str] = []
        for code in TARGET_LANGS:
            text = self._result_boxes[code].get("1.0", "end-1c").strip()
            if text:
                parts.append(f"[{LANG_LABELS[code][idx]}]\n{text}")
        if not parts:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append("\n\n".join(parts))
        self._status_var.set(self._t("copied"))


def main() -> None:
    root = ctk.CTk()
    PolyTranslateApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
