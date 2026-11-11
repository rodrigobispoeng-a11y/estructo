@echo off
rem Roda a suite de testes desta versao e depois abre o Estructo (o que o atalho fazia antes de 11/11/2026).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0iniciar.ps1" -ComTestes %*
if errorlevel 1 pause
