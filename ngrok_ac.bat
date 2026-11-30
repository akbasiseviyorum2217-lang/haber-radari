@echo off
chcp 65001 >nul
echo Haber Radari internete aciliyor (ngrok)...
echo Bu pencere acik kaldigi surece telefonlardan erisilebilir. Kapatirsaniz erisim durur.
echo Adres asagida "Forwarding" satirinda https://....ngrok-free.app olarak gorunur.
echo.
ngrok http 8501
pause
