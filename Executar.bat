@echo off
chcp 65001 >nul

call "%~dp0venv\Scripts\activate.bat"

python "%~dp0Separador_de_remessa_correto.py"

pause
