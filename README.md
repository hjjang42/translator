# PolyTranslate

원문을 자동 감지하고, 선택한 언어로 번역하는 웹 앱입니다.  
텍스트 붙여넣기·파일 업로드·3줄 요약·TTS(음성 읽기)를 지원합니다.

---

## 실행 방법 (빠른 시작)

### 1. Python 설치

[Python 3.10 이상](https://www.python.org/downloads/)이 설치되어 있어야 합니다.

터미널에서 확인:

```bat
python --version
```

### 2. API 키 설정

프로젝트 **상위 폴더**(`CursorWorkspace`)에 `.env` 파일을 만들고 Gemini API 키를 넣습니다.

```
c:\CursorWorkspace\.env
```

```env
GEMINI_API_KEY=여기에_발급받은_키_입력
```

> 3줄 요약·TTS 기능에 필요합니다. 번역만 사용할 경우에도 설정을 권장합니다.

### 3. 패키지 설치 (최초 1회)

```bat
cd c:\CursorWorkspace\translator
pip install -r requirements.txt
```

### 4. 서버 실행

**방법 A — 배치 파일 (권장)**

`run_web.bat` 파일을 더블클릭하거나, 터미널에서:

```bat
cd c:\CursorWorkspace\translator
run_web.bat
```

**방법 B — 직접 실행**

```bat
cd c:\CursorWorkspace\translator
python app.py
```

### 5. 브라우저 접속

서버가 켜지면 아래 주소로 접속합니다.

**http://localhost:5000**

종료하려면 실행 중인 터미널 창에서 `Ctrl + C`를 누르세요.

---

## 사용 방법

| 기능 | 설명 |
|------|------|
| **원문 입력** | 텍스트 붙여넣기 또는 입력 (붙여넣으면 자동 번역) |
| **파일 업로드** | 드래그 앤 드롭 또는「파일 선택」 |
| **번역 언어** | 한국어 · English · 日本語 · 中文 중 선택 |
| **자동 번역 방향** | 원문 한국어 → 영어 / 원문 영어 → 한국어 |
| **3줄 요약** | Gemini가 원문을 3줄로 요약 |
| **듣기 (TTS)** | 요약 내용을 음성으로 재생 |
| **UI 언어** | 우측 상단 한국어 / English 버튼 |

### 지원 파일 형식

- **이미지 (OCR):** PNG, JPG, WEBP, GIF, BMP, TIFF, HEIC
- **문서:** PDF, DOCX
- **텍스트:** TXT, MD, CSV, JSON, HTML

---

## 프로젝트 구조

```
translator/
├── app.py              # Flask 웹 서버
├── services.py         # 번역 · OCR · 파일 추출
├── gemini_service.py   # Gemini 요약 · TTS
├── templates/          # HTML
├── static/             # CSS, JS
├── requirements.txt    # Python 패키지 목록
├── run_web.bat         # 웹 서버 실행 (Windows)
├── translate_gui.py    # 데스크톱 GUI (선택)
└── run.bat             # 데스크톱 GUI 실행 (선택)
```

---

## 데스크톱 GUI (선택)

웹 대신 창 프로그램으로 쓰려면:

```bat
cd c:\CursorWorkspace\translator
pip install -r requirements.txt
run.bat
```

> 데스크톱 GUI는 초기 버전(4개 언어 동시 출력)입니다. 최신 기능은 **웹 버전**을 사용하세요.

---

## 문제 해결

| 증상 | 해결 |
|------|------|
| `python`을 찾을 수 없음 | Python 설치 후 터미널 재시작 |
| `pip install` 실패 | `python -m pip install -r requirements.txt` 시도 |
| 페이지가 예전 UI로 보임 | 서버 재시작 (`Ctrl+C` 후 `run_web.bat` 다시 실행) + 브라우저 **강력 새로고침** (`Ctrl+Shift+R`) |
| 포트 사용 중 | 다른 프로그램이 5000번 포트 사용 중일 수 있음. 해당 프로그램 종료 후 재실행 |
| 요약/TTS 오류 | `.env`의 `GEMINI_API_KEY` 확인 |
| 이미지 OCR 느림 | easyocr 첫 실행 시 모델 다운로드 (시간 소요) |
| 인터넷 필요 | 번역·Gemini API 모두 네트워크 연결 필요 |

---

## 요구 사항

- Windows 10/11 (배치 파일 기준)
- Python 3.10+
- 인터넷 연결
- Gemini API 키 (요약·TTS용)
