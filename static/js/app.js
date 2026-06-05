const LANG_LABELS = {
  ko: ["한국어", "Korean"],
  en: ["English", "English"],
  ja: ["日本語", "Japanese"],
  "zh-CN": ["中文", "Chinese"],
};

const I18N = {
  ko: {
    subtitle: "원문을 자동 감지하고 선택한 언어로 번역",
    input_label: "원문 입력",
    input_placeholder: "텍스트를 붙여넣거나 파일을 업로드하세요…",
    paste_hint: "붙여넣기 시 자동 번역",
    drop_title: "파일을 여기에 끌어다 놓거나 클릭하세요",
    drop_formats: "PNG · JPG · PDF · DOCX · TXT · MD · CSV 등",
    upload: "파일 선택",
    clear: "지우기",
    translate: "번역",
    detected: "감지된 언어",
    translate_to: "번역 언어",
    target_hint: "한↔영 자동 · 일·중 선택 가능",
    copy_result: "결과 복사",
    result_empty: "번역 결과가 여기에 표시됩니다",
    ready: "준비됨",
    translating: "번역 중…",
    extracting: "파일에서 텍스트 추출 중…",
    copied: "클립보드에 복사되었습니다.",
    no_text: "번역할 텍스트가 없습니다.",
    error: "오류가 발생했습니다.",
    extract_error: "파일 처리 실패",
    summary_title: "3줄 요약",
    summary_sub: "Gemini가 원문을 3줄로 요약하고 음성으로 읽어 줍니다",
    summary_empty: "번역 후 요약이 표시됩니다",
    play_tts: "듣기",
    stop_tts: "정지",
    summarizing: "요약 생성 중…",
    tts_loading: "음성 생성 중…",
    summary_error: "요약 생성에 실패했습니다.",
    tts_error: "음성 재생에 실패했습니다.",
  },
  en: {
    subtitle: "Auto-detect source and translate into your chosen language",
    input_label: "Source text",
    input_placeholder: "Paste text here or upload a file…",
    paste_hint: "Auto-translate on paste",
    drop_title: "Drag & drop a file here, or click to browse",
    drop_formats: "PNG · JPG · PDF · DOCX · TXT · MD · CSV and more",
    upload: "Choose file",
    clear: "Clear",
    translate: "Translate",
    detected: "Detected language",
    translate_to: "Translate to",
    target_hint: "Auto KO↔EN · JA/ZH selectable",
    copy_result: "Copy result",
    result_empty: "Translation will appear here",
    ready: "Ready",
    translating: "Translating…",
    extracting: "Extracting text from file…",
    copied: "Copied to clipboard.",
    no_text: "No text to translate.",
    error: "Something went wrong.",
    extract_error: "Failed to process file",
    summary_title: "3-line summary",
    summary_sub: "Gemini summarizes the source in 3 lines and reads it aloud",
    summary_empty: "Summary appears after translation",
    play_tts: "Listen",
    stop_tts: "Stop",
    summarizing: "Generating summary…",
    tts_loading: "Generating speech…",
    summary_error: "Failed to generate summary.",
    tts_error: "Failed to play speech.",
  },
};

let uiLang = "ko";
let debounceTimer = null;
let busy = false;
let currentFile = null;
let lastDetectedLang = "ko";
let summaryText = "";
let ttsBusy = false;
let audioUrl = null;
let selectedTarget = null;
let targetManuallySet = false;

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

const sourceText = $("#sourceText");
const translateBtn = $("#translateBtn");
const clearBtn = $("#clearBtn");
const uploadBtn = $("#uploadBtn");
const fileInput = $("#fileInput");
const dropZone = $("#dropZone");
const fileBadge = $("#fileBadge");
const fileNameEl = $("#fileName");
const clearFileBtn = $("#clearFile");
const detectedValue = $("#detectedValue");
const statusEl = $("#status");
const toast = $("#toast");
const summaryLines = $("#summaryLines");
const playTtsBtn = $("#playTtsBtn");
const summaryAudio = $("#summaryAudio");
const resultTitle = $("#resultTitle");
const resultBody = $("#resultBody");
const copyResultBtn = $("#copyResultBtn");
const copyResultFooterBtn = $("#copyResultFooterBtn");

function t(key) {
  return I18N[uiLang][key] || key;
}

function defaultTargetFor(detectedCode) {
  const code = (detectedCode || "").toLowerCase().replace("_", "-");
  if (code === "ko") return "en";
  if (code === "en") return "ko";
  return "en";
}

function setStatus(key) {
  statusEl.textContent = t(key);
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => toast.classList.add("hidden"), 2200);
}

function updateTargetButtons() {
  $$(".target-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.target === selectedTarget);
  });
}

function extractTranslation(data) {
  if (!data) return "";
  if (typeof data.translation === "string") return data.translation;
  if (data.translations && selectedTarget && data.translations[selectedTarget]) {
    return data.translations[selectedTarget];
  }
  if (data.translations) {
    const first = Object.values(data.translations).find((v) => v && String(v).trim());
    if (first) return first;
  }
  return "";
}

function applyUiLang() {
  $$("[data-i18n]").forEach((el) => {
    const key = el.dataset.i18n;
    if (I18N[uiLang][key]) el.textContent = I18N[uiLang][key];
  });
  const ph = sourceText.dataset.i18nPlaceholder;
  if (I18N[uiLang][ph]) sourceText.placeholder = I18N[uiLang][ph];

  $$(".lang-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.uiLang === uiLang);
  });

  if (selectedTarget) {
    const idx = uiLang === "ko" ? 0 : 1;
    resultTitle.textContent = LANG_LABELS[selectedTarget][idx];
  }

  const playing = summaryAudio.src && !summaryAudio.paused;
  updatePlayButton(playing);

  const emptyLi = summaryLines.querySelector("li.empty");
  if (emptyLi) emptyLi.textContent = t("summary_empty");

  if (resultBody.classList.contains("empty")) {
    resultBody.textContent = t("result_empty");
  }

  setStatus("ready");
}

function setBusy(value, statusKey) {
  busy = value;
  translateBtn.disabled = value;
  uploadBtn.disabled = value;
  clearBtn.disabled = value;
  $$(".target-btn").forEach((btn) => {
    btn.disabled = value;
  });
  document.body.classList.toggle("loading", value);
  if (statusKey) setStatus(statusKey);
}

function formatDetected(data) {
  if (!data) return "—";
  const label = uiLang === "ko" ? data.label_ko : data.label_en;
  if (data.confidence > 0) {
    return `${label} (${Math.round(data.confidence * 100)}%)`;
  }
  return label;
}

function renderResult(target, translation) {
  const idx = uiLang === "ko" ? 0 : 1;
  if (target && target.code) {
    selectedTarget = target.code;
    resultTitle.textContent = uiLang === "ko" ? target.label_ko : target.label_en;
  } else if (selectedTarget) {
    resultTitle.textContent = LANG_LABELS[selectedTarget][idx];
  }

  updateTargetButtons();

  const text = translation || "";
  if (!text.trim()) {
    resultBody.textContent = t("result_empty");
    resultBody.classList.add("empty");
    return;
  }
  resultBody.textContent = text;
  resultBody.classList.remove("empty");
}

function renderSummary(lines) {
  summaryLines.innerHTML = "";
  const valid = (lines || []).filter((line) => line && line.trim());
  if (!valid.length) {
    const li = document.createElement("li");
    li.className = "empty";
    li.dataset.i18n = "summary_empty";
    li.textContent = t("summary_empty");
    summaryLines.appendChild(li);
    playTtsBtn.disabled = true;
    summaryText = "";
    return;
  }
  valid.forEach((line) => {
    const li = document.createElement("li");
    li.textContent = line;
    summaryLines.appendChild(li);
  });
  summaryText = valid.join("\n");
  playTtsBtn.disabled = false;
}

function resetSummary() {
  if (audioUrl) {
    URL.revokeObjectURL(audioUrl);
    audioUrl = null;
  }
  summaryAudio.pause();
  summaryAudio.removeAttribute("src");
  playTtsBtn.classList.remove("playing");
  playTtsBtn.querySelector(".play-icon").textContent = "▶";
  playTtsBtn.querySelector("span:last-child").textContent = t("play_tts");
  renderSummary([]);
}

async function fetchSummary(text) {
  const res = await fetch("/api/summary", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || data.error || t("summary_error"));
  return data;
}

async function fetchTtsAudio(text, lang) {
  const res = await fetch("/api/summary/tts", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, lang }),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data.detail || data.error || t("tts_error"));
  }
  return res.blob();
}

async function runSummaryAndTts(text, detected) {
  if (!text.trim()) {
    resetSummary();
    return;
  }
  lastDetectedLang = (detected && detected.code) || "ko";
  setStatus("summarizing");
  try {
    const data = await fetchSummary(text);
    renderSummary(data.lines || []);
    if (audioUrl) {
      URL.revokeObjectURL(audioUrl);
      audioUrl = null;
    }
    summaryAudio.pause();
    summaryAudio.removeAttribute("src");
    await playSummaryTts(true);
  } catch (err) {
    resetSummary();
    showToast(err.message || t("summary_error"));
  } finally {
    if (!busy) setStatus("ready");
  }
}

async function playSummaryTts(auto = false) {
  if (!summaryText || ttsBusy) return;

  if (summaryAudio.src && !summaryAudio.paused) {
    summaryAudio.pause();
    updatePlayButton(false);
    return;
  }

  ttsBusy = true;
  playTtsBtn.disabled = true;
  if (!auto) setStatus("tts_loading");

  try {
    if (!audioUrl) {
      const blob = await fetchTtsAudio(summaryText, lastDetectedLang);
      if (audioUrl) URL.revokeObjectURL(audioUrl);
      audioUrl = URL.createObjectURL(blob);
      summaryAudio.src = audioUrl;
    }
    await summaryAudio.play();
    updatePlayButton(true);
  } catch (err) {
    showToast(err.message || t("tts_error"));
    updatePlayButton(false);
  } finally {
    ttsBusy = false;
    playTtsBtn.disabled = !summaryText;
    if (!busy) setStatus("ready");
  }
}

function updatePlayButton(playing) {
  playTtsBtn.classList.toggle("playing", playing);
  playTtsBtn.querySelector(".play-icon").textContent = playing ? "■" : "▶";
  playTtsBtn.querySelector("span:last-child").textContent = t(playing ? "stop_tts" : "play_tts");
}

async function afterTranslateSuccess(text, data, runSummary = true) {
  detectedValue.textContent = formatDetected(data.detected);

  if (!targetManuallySet) {
    selectedTarget = data.default_target || defaultTargetFor(data.detected?.code);
  }

  let result = data;
  if (result.target?.code !== selectedTarget) {
    result = await translateText(text, selectedTarget);
  }

  const translation = extractTranslation(result);
  renderResult(result.target, translation);

  if (!translation.trim() && result.errors && result.errors.length) {
    showToast(result.errors[0]);
  }

  if (runSummary) {
    await runSummaryAndTts(text, data.detected);
  }
}

async function translateText(text, target = null) {
  const payload = { text };
  if (target) payload.target = target;
  const res = await fetch("/api/translate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || data.error || t("error"));
  return data;
}

async function uploadFile(file, target = null) {
  const form = new FormData();
  form.append("file", file);
  if (target) form.append("target", target);
  const res = await fetch("/api/upload", { method: "POST", body: form });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || data.error || t("extract_error"));
  return data;
}

async function runTranslate() {
  const text = sourceText.value.trim();
  if (!text) {
    showToast(t("no_text"));
    return;
  }
  if (busy) return;

  setBusy(true, "translating");
  try {
    const data = await translateText(text, targetManuallySet ? selectedTarget : null);
    await afterTranslateSuccess(text, data);
  } catch (err) {
    showToast(err.message || t("error"));
    setStatus("ready");
  } finally {
    setBusy(false);
  }
}

async function handleFile(file) {
  if (!file || busy) return;

  targetManuallySet = false;
  currentFile = file;
  fileNameEl.textContent = file.name;
  fileBadge.classList.remove("hidden");

  setBusy(true, "extracting");
  try {
    const data = await uploadFile(file, targetManuallySet ? selectedTarget : null);
    if (data.extracted_text) {
      sourceText.value = data.extracted_text;
    }
    await afterTranslateSuccess(
      data.extracted_text || sourceText.value.trim(),
      data,
    );
  } catch (err) {
    showToast(err.message || t("extract_error"));
    setStatus("ready");
  } finally {
    setBusy(false);
  }
}

async function onTargetSelect(code) {
  selectedTarget = code;
  targetManuallySet = true;
  updateTargetButtons();

  const text = sourceText.value.trim();
  if (!text || busy) return;

  setBusy(true, "translating");
  try {
    const data = await translateText(text, selectedTarget);
    renderResult(data.target, extractTranslation(data));
    detectedValue.textContent = formatDetected(data.detected);
    setStatus("ready");
  } catch (err) {
    showToast(err.message || t("error"));
    setStatus("ready");
  } finally {
    setBusy(false);
  }
}

function scheduleAutoTranslate() {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => {
    if (sourceText.value.trim() && !currentFile) {
      runTranslate();
    }
  }, 650);
}

function onSourceInputChange() {
  currentFile = null;
  fileBadge.classList.add("hidden");
  targetManuallySet = false;
  scheduleAutoTranslate();
}

function clearAll() {
  sourceText.value = "";
  currentFile = null;
  fileInput.value = "";
  fileBadge.classList.add("hidden");
  detectedValue.textContent = "—";
  selectedTarget = null;
  targetManuallySet = false;
  resultTitle.textContent = "—";
  resultBody.textContent = t("result_empty");
  resultBody.classList.add("empty");
  updateTargetButtons();
  resetSummary();
  setStatus("ready");
}

function copyResult() {
  if (resultBody.classList.contains("empty")) return;
  const text = resultBody.textContent || "";
  if (!text.trim()) return;
  navigator.clipboard.writeText(text).then(() => showToast(t("copied")));
}

$$(".lang-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    uiLang = btn.dataset.uiLang;
    applyUiLang();
  });
});

$$(".target-btn").forEach((btn) => {
  btn.addEventListener("click", () => onTargetSelect(btn.dataset.target));
});

sourceText.addEventListener("input", onSourceInputChange);

sourceText.addEventListener("paste", () => {
  currentFile = null;
  fileBadge.classList.add("hidden");
  targetManuallySet = false;
  setTimeout(scheduleAutoTranslate, 80);
});

translateBtn.addEventListener("click", runTranslate);
clearBtn.addEventListener("click", clearAll);
uploadBtn.addEventListener("click", () => fileInput.click());
clearFileBtn.addEventListener("click", () => {
  currentFile = null;
  fileInput.value = "";
  fileBadge.classList.add("hidden");
});

fileInput.addEventListener("change", () => {
  const file = fileInput.files && fileInput.files[0];
  if (file) handleFile(file);
});

dropZone.addEventListener("click", () => fileInput.click());
dropZone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    fileInput.click();
  }
});

["dragenter", "dragover"].forEach((evt) => {
  dropZone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropZone.classList.add("dragover");
  });
});

["dragleave", "drop"].forEach((evt) => {
  dropZone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropZone.classList.remove("dragover");
  });
});

dropZone.addEventListener("drop", (e) => {
  const file = e.dataTransfer.files && e.dataTransfer.files[0];
  if (file) handleFile(file);
});

copyResultBtn.addEventListener("click", copyResult);
copyResultFooterBtn.addEventListener("click", copyResult);

playTtsBtn.addEventListener("click", () => playSummaryTts(false));

summaryAudio.addEventListener("ended", () => updatePlayButton(false));
summaryAudio.addEventListener("pause", () => {
  if (summaryAudio.currentTime > 0 && summaryAudio.currentTime < summaryAudio.duration) {
    updatePlayButton(false);
  }
});

applyUiLang();
