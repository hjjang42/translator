@echo off
cd /d "%~dp0"
python translate_gui.py
if errorlevel 1 pause
