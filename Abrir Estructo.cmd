@echo off
rem Atalho de teste do Estructo: atualiza, prepara o ambiente, roda os testes e abre o app.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0iniciar.ps1" %*
if errorlevel 1 pause
