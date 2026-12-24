@echo off
rem Rodada longa da validação independente (VI.1; plano, camadas C6 e C1): os testes de propriedade com 20 000
rem exemplos cada (perfil «longa» do Hypothesis, semente fixa) e o relatório de cobertura normativa. Roda no Predator,
rem fora do CI do PR. Uso: tools\validacao\rodada_longa.cmd [semente]   (padrão 20261126). Mesma semente = mesma rodada.
rem .cmd e não .ps1: no Predator a política de execução bloqueia scripts do PowerShell (ver .github/workflows/testes.yml).
setlocal
cd /d "%~dp0\..\.."
set SEMENTE=%1
if "%SEMENTE%"=="" set SEMENTE=20261126
set PY=.venv\Scripts\python.exe
if not exist "%PY%" set PY=py -3.13
set QT_QPA_PLATFORM=offscreen
set OPENBLAS_NUM_THREADS=1
set ESTRUCTO_HIPOTESE_PERFIL=longa
if not exist logs mkdir logs
echo Rodada longa, semente %SEMENTE%
rem faulthandler_timeout: o limite de 10 min por teste do pytest.ini é da suíte do dia a dia; aqui há propriedade de mais
rem de 10 min (20 000 exemplos) e o processo era encerrado no meio da conta (D-2750)
%PY% -m pytest -q -o faulthandler_timeout=3600 -m propriedade --hypothesis-profile=longa --hypothesis-seed=%SEMENTE% --hypothesis-show-statistics -p no:cacheprovider > logs\rodada-longa-%SEMENTE%.txt 2>&1
set RESULTADO=%ERRORLEVEL%
%PY% -m tools.validacao.cobertura_normativa --saida logs\cobertura-normativa.md
type logs\rodada-longa-%SEMENTE%.txt | findstr /R /C:"passed" /C:"failed" /C:"error"
exit /b %RESULTADO%
