@echo off
chcp 65001 >nul
cls
echo ======================================================================
echo Patrimonial Control - XPerformance Reader
echo ======================================================================
echo.
echo Iniciando o sistema de processamento financeiro...
echo.

:: Navega para o diretório onde o arquivo .bat está localizado
cd /d "%~dp0"

:: Executa o script principal
python main.py

echo.
echo ======================================================================
echo Processamento finalizado.
echo Pressione qualquer tecla para fechar...
pause >nul
