@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat (
  echo Sanal ortam bulunamadi. Once proje klasorunde: python -m venv venv
  pause
  exit /b 1
)
call venv\Scripts\activate.bat
rem Otomatik tarama: panelden bagimsiz arka plan islemi (kucultulmus pencere)
start "Haber Radari - otomatik tarama" /min cmd /c "call venv\Scripts\activate.bat && python worker.py"
streamlit run app.py
