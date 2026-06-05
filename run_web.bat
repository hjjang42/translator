@echo off
cd /d "%~dp0"
echo PolyTranslate web server starting...
echo Open http://localhost:5000 in your browser.
python app.py
if errorlevel 1 pause
