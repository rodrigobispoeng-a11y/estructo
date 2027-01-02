# Gera o instalador do Estructo (G15.1, 28/11/2026). Rodar no Predator, a partir da main atualizada:
#   powershell -ExecutionPolicy Bypass -File .\instalador\construir.ps1
# Saída: dist\Estructo-0.1.N-instalador.exe (e, com -Publicar <pasta>, uma cópia na pasta da rede do escritório).
# Precisa: Python 3.13 (py -3.13) e Inno Setup 6 (https://jrsoftware.org/isdl.php). O PyInstaller vem do
# requirements-instalador.txt num ambiente próprio (.venv-instalador), para não mexer no .venv do dia a dia.
# -Teste: aceita um ramo que não é a main (o número da versão sai com «+commit»). -ComBiblioteca: leva a pasta particular
# biblioteca-padrao/ (carimbo, fontes, catálogos); só para as máquinas do escritório, nunca para outras pessoas (G15.3).
param([string]$Publicar = "", [switch]$Teste, [switch]$ComBiblioteca)
$ErrorActionPreference = "Stop"
$raiz = Split-Path $PSScriptRoot -Parent
Set-Location $raiz

if (-not $Teste -and (git rev-parse --abbrev-ref HEAD) -ne "main") { throw "Gere o instalador só a partir da main (versão publicada)." }
$env:ESTRUCTO_COM_BIBLIOTECA = if ($ComBiblioteca) { "1" } else { "" }
if (git status --porcelain --untracked-files=no) { throw "Há mudanças locais; o instalador sai só de código publicado." }

$venv = Join-Path $raiz ".venv-instalador"
if (-not (Test-Path $venv)) { py -3.13 -m venv $venv }
$py = Join-Path $venv "Scripts\python.exe"
& $py -m pip install -q -r requirements.txt -r requirements-instalador.txt
if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar as dependências do instalador." }

# Núcleo compilado em Rust (ADR-0017): com o Rust instalado (rustup, https://rustup.rs), compila e instala no ambiente do
# instalador, e o PyInstaller o leva junto. Sem o Rust, o instalador sai assim mesmo e o programa usa o Python de
# referência (mesmo resultado, mais lento).
Remove-Item (Join-Path $raiz "build\nucleo") -Recurse -ErrorAction SilentlyContinue
try { & $py -m pip uninstall -y -q estructo-nucleo 2>&1 | Out-Null } catch { }
if (Get-Command cargo -ErrorAction SilentlyContinue) {
    & $py -m maturin build --release -m nucleo\Cargo.toml -i $py -o build\nucleo
    if ($LASTEXITCODE -ne 0) { throw "Falha ao compilar o núcleo em Rust (nucleo\)." }
    $roda = Get-ChildItem (Join-Path $raiz "build\nucleo\estructo_nucleo-*.whl") | Select-Object -First 1
    & $py -m pip install -q --force-reinstall $roda.FullName
    & $py -c "import estructo_nucleo; print('núcleo Rust', estructo_nucleo.VERSAO)"
} else {
    Write-Warning "Rust (cargo) não encontrado: o instalador sai sem o núcleo compilado; o programa usa o Python de referência."
}

# versão do build: a cópia instalada não tem git (estructo/versao.py, ler_versao_empacotada)
& $py -m estructo.versao --gravar
$versao = (& $py -m estructo.versao).Trim()
if ($versao -notmatch '^\d+\.\d+\.\d+(\+[0-9a-f]+)?$') { throw "Versão sem contagem ($versao): use um clone completo da main." }

Push-Location instalador
try {
    & $py -m PyInstaller --noconfirm --clean --distpath ..\dist --workpath ..\build estructo.spec
    if ($LASTEXITCODE -ne 0) { throw "O PyInstaller falhou." }
    $iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $iscc) { throw "Inno Setup 6 não encontrado. Instale em https://jrsoftware.org/isdl.php" }
    & $iscc "/DVersao=$versao" "/DPasta=..\dist\Estructo" estructo.iss
    if ($LASTEXITCODE -ne 0) { throw "O Inno Setup falhou." }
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
