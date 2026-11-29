# Gera o instalador do Estructo (G15.1, 28/11/2026). Rodar no Predator, a partir da main atualizada:
#   powershell -ExecutionPolicy Bypass -File .\instalador\construir.ps1
# Saída: dist\Estructo-0.1.N-instalador.exe (e, com -Publicar <pasta>, uma cópia na pasta da rede do escritório).
# Precisa: Python 3.13 (py -3.13) e Inno Setup 6 (https://jrsoftware.org/isdl.php). O PyInstaller vem do
# requirements-instalador.txt num ambiente próprio (.venv-instalador), para não mexer no .venv do dia a dia.
param([string]$Publicar = "")
$ErrorActionPreference = "Stop"
$raiz = Split-Path $PSScriptRoot -Parent
Set-Location $raiz

if ((git rev-parse --abbrev-ref HEAD) -ne "main") { throw "Gere o instalador só a partir da main (versão publicada)." }
if (git status --porcelain) { throw "Há mudanças locais; o instalador sai só de código publicado." }

$venv = Join-Path $raiz ".venv-instalador"
if (-not (Test-Path $venv)) { py -3.13 -m venv $venv }
$py = Join-Path $venv "Scripts\python.exe"
& $py -m pip install -q -r requirements.txt -r requirements-instalador.txt

# versão do build: a cópia instalada não tem git (estructo/versao.py, ler_versao_empacotada)
& $py -m estructo.versao --gravar
$versao = (& $py -m estructo.versao).Trim()
if ($versao -notmatch '^\d+\.\d+\.\d+$') { throw "Versão sem contagem ($versao): use um clone completo da main." }

Push-Location instalador
try {
    & $py -m PyInstaller --noconfirm --clean --distpath ..\dist --workpath ..\build estructo.spec
    $iscc = @("$env:ProgramFiles(x86)\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $iscc) { throw "Inno Setup 6 não encontrado. Instale em https://jrsoftware.org/isdl.php" }
    & $iscc "/DVersao=$versao" "/DPasta=..\dist\Estructo" estructo.iss
} finally {
    Pop-Location
    Remove-Item (Join-Path $raiz "estructo\versao_empacotada.json") -ErrorAction SilentlyContinue
}

$exe = Join-Path $raiz "dist\Estructo-$versao-instalador.exe"
Write-Host "Instalador: $exe" -ForegroundColor Green
if ($Publicar) {
    Copy-Item $exe $Publicar -Force
    Set-Content (Join-Path $Publicar "ultima-versao.txt") $versao -Encoding utf8
    Write-Host "Publicado em $Publicar (ultima-versao.txt = $versao)" -ForegroundColor Green
}
