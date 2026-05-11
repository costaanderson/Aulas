@echo off
chcp 65001 >nul
cls
echo ======================================================================
echo Patrimonial Control - XPerformance Reader
echo ======================================================================
echo.
echo Iniciando processamento...
echo.

cd /d "%~dp0"

python main.py

echo.
echo ======================================================================
echo Pressione qualquer tecla para fechar...
pause >nul
