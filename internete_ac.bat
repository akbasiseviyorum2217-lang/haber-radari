@echo off
chcp 65001 >nul
echo Haber Radari internete aciliyor (Tailscale Funnel)...
echo Bu pencereyi Yonetici olarak calistirmaniz gerekir (sag tik - Yonetici olarak calistir).
tailscale funnel --bg 8501
echo.
tailscale funnel status
echo.
echo Yukaridaki "https://....ts.net" adresi telefonlarda acacaginiz adrestir.
pause
