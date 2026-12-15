# Atalho do Estructo: atualiza o código, prepara o ambiente e abre o app.
# Uso normal: duplo clique em "Abrir Estructo.cmd" (abre direto, com a tela de carregamento do programa; a janela do
# atalho fica minimizada e só aparece um aviso se algo der errado).
# Rodar os testes antes de abrir: duplo clique em "Testar Estructo.cmd" (ou .\iniciar.ps1 -ComTestes). Pedido de
# 11/11/2026 13h24: os testes deixaram de rodar a cada abertura; cada versão publicada já passou pela suíte completa.
# Voltar para uma versão aceita:  .\iniciar.ps1 -Versao g00-aceito
# Voltar para a versão mais recente: .\iniciar.ps1 -Versao main
param(
    [string]$Versao = "",
    [switch]$ComTestes,
    [switch]$SemTestes     # mantido por compatibilidade: sem -ComTestes os testes já não rodam
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$aviso = $false

function Escrever([string]$texto, [string]$cor = "Gray") {
    Write-Host $texto -ForegroundColor $cor
    if ($cor -eq "Red" -or $cor -eq "Yellow") { $script:avisos += $texto }
}
$avisos = @()
# Na abertura normal a janela do atalho fica minimizada: avisos e erros aparecem numa caixa de mensagem.
function MostrarAvisos {
    if ($ComTestes -or $avisos.Count -eq 0) { return }
    try {
        Add-Type -AssemblyName PresentationFramework
        [System.Windows.MessageBox]::Show(($avisos -join "`n`n"), "Estructo") | Out-Null
    } catch { }
}
function Sair([int]$codigo) { MostrarAvisos; exit $codigo }

# 1. Ferramentas necessárias
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Escrever "Git não encontrado. Instale em https://git-scm.com/download/win e abra o atalho de novo." Red
    Sair 1
}
$pyCmd = $null
$pyArgs = @()
if (Get-Command py -ErrorAction SilentlyContinue) { $pyCmd = "py"; $pyArgs = @("-3.13") }
elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python -c "import sys; sys.exit(sys.version_info[:2] != (3, 13))" 2>$null
    if ($LASTEXITCODE -eq 0) { $pyCmd = "python" }
}
if (-not $pyCmd) {
    Escrever "Python 3.13 não encontrado. Instale em https://www.python.org/downloads/ e abra o atalho de novo." Red
    Sair 1
}

# 2. Código: versão escolhida ou atualização do ramo atual
$ErrorActionPreference = "Continue"
# A pasta fica no OneDrive, que segura arquivos de .git\objects enquanto sincroniza: a limpeza automática do Git
# (gc) depois do pull não consegue apagar pastas vazias e trava perguntando "Should I try again? (y/n)". O atalho
# não faz essa limpeza e, se o Git ainda perguntar, responde "não" sozinho (nenhum objeto se perde).
$env:GIT_ASK_YESNO = "false"
$env:GIT_CONFIG_COUNT = "2"
$env:GIT_CONFIG_KEY_0 = "gc.auto"; $env:GIT_CONFIG_VALUE_0 = "0"
$env:GIT_CONFIG_KEY_1 = "maintenance.auto"; $env:GIT_CONFIG_VALUE_1 = "false"
git fetch --tags --quiet origin
if ($Versao) {
    Escrever "Mudando para a versão '$Versao'..." Cyan
    git checkout --quiet $Versao
    if ($LASTEXITCODE -ne 0) { Escrever "Não consegui mudar para '$Versao'." Red; Sair 1 }
    if ($Versao -eq "main") {
        git pull --ff-only --quiet
        if ($LASTEXITCODE -ne 0) { Escrever "Não consegui atualizar a main (git pull). Seguindo com a versão local." Yellow; $aviso = $true }
    }
} else {
    $alteracoes = git status --porcelain --untracked-files=no
    git symbolic-ref -q HEAD *> $null
    if ($LASTEXITCODE -ne 0) {
        Escrever "Você está numa versão fixada (tag). Para voltar à mais recente: .\iniciar.ps1 -Versao main" Yellow
        $aviso = $true
    } elseif ($alteracoes) {
        Escrever "Há alterações locais não salvas no git; não vou atualizar o código." Yellow
        $aviso = $true
    } else {
        git pull --ff-only --quiet
        if ($LASTEXITCODE -ne 0) { Escrever "Não consegui atualizar o código (git pull). Seguindo com a versão local." Yellow; $aviso = $true }
    }
}
$ErrorActionPreference = "Stop"
$descricao = git describe --tags --always --dirty
Escrever "Versão do código: $descricao" Cyan

# 3. Ambiente Python, reinstalando dependências só quando os requisitos mudam.
# O ambiente fica em cada computador (%LOCALAPPDATA%\Estructo\venv), fora da pasta do OneDrive: um .venv
# sincronizado aponta para o Python do outro PC e não abre (10/11/2026: "did not find executable at
# C:\Users\...\Python313\python.exe"). Se o ambiente existir mas não rodar, é refeito.
$pastaVenv = if ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA "Estructo\venv" } else { Join-Path $PSScriptRoot ".venv" }
$python = Join-Path $pastaVenv "Scripts\python.exe"
if (Test-Path $python) {
    $ErrorActionPreference = "Continue"
    & $python -c "import sys" *> $null
    $funciona = ($LASTEXITCODE -eq 0)
    $ErrorActionPreference = "Stop"
    if (-not $funciona) {
        Escrever "O ambiente Python deste computador não roda (Python movido ou reinstalado); refazendo..." Yellow
        Remove-Item -Recurse -Force $pastaVenv
    }
}
if (-not (Test-Path $python)) {
    Escrever "Criando o ambiente Python deste computador em $pastaVenv (só na primeira vez)..." Cyan
    New-Item -ItemType Directory -Force -Path (Split-Path $pastaVenv) | Out-Null
    & $pyCmd @pyArgs -m venv $pastaVenv
    if ($LASTEXITCODE -ne 0) { Escrever "Falha ao criar o ambiente Python (precisa do Python 3.13)." Red; Sair 1 }
}
$requisitos = Get-ChildItem requirements*.txt | Sort-Object Name | Get-Content -Raw
$hashAtual = [System.BitConverter]::ToString(
    [System.Security.Cryptography.SHA256]::Create().ComputeHash([System.Text.Encoding]::UTF8.GetBytes($requisitos))
)
$arquivoHash = Join-Path $pastaVenv "requisitos.sha256"
$hashSalvo = if (Test-Path $arquivoHash) { Get-Content $arquivoHash -Raw } else { "" }
if ($hashAtual -ne $hashSalvo.Trim()) {
    Escrever "Instalando ou atualizando dependências (pode levar alguns minutos)..." Cyan
    & $python -m pip install --quiet --upgrade pip
    & $python -m pip install --quiet -r requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { Escrever "Falha ao instalar dependências." Red; Sair 1 }
    Set-Content -Path $arquivoHash -Value $hashAtual
}

# 3b. Núcleo Rust (RR.2, 15/12/2026). Sem ele o app roda na reserva em Python e o global dos pilares leva várias vezes
# mais (obra do Ronaldo: 45 min). O CI compila a roda do Windows a cada mudança do núcleo e a publica na versão
# "nucleo-windows" do GitHub, com a árvore git da pasta nucleo/ de que saiu (nucleo-arvore.txt). Aqui ela só é
# instalada se a árvore for a mesma deste código; senão o núcleo antigo sai (um núcleo de outra versão pode não ter as
# funções que o código chama) e o app abre na reserva em Python até o CI publicar o novo (alguns minutos).
$ErrorActionPreference = "Continue"
$arvoreNucleo = (git rev-parse HEAD:nucleo 2>$null)
$arquivoNucleo = Join-Path $pastaVenv "nucleo.arvore"
$nucleoSalvo = if (Test-Path $arquivoNucleo) { (Get-Content $arquivoNucleo -Raw).Trim() } else { "" }
if ($arvoreNucleo -and $arvoreNucleo.Trim() -ne $nucleoSalvo) {
    $arvoreNucleo = $arvoreNucleo.Trim()
    $instalado = $false
    try {
        $versaoGit = Invoke-RestMethod -UseBasicParsing -TimeoutSec 20 `
            "https://api.github.com/repos/rodrigobispoeng-a11y/estructo/releases/tags/nucleo-windows"
        $txt = $versaoGit.assets | Where-Object { $_.name -eq "nucleo-arvore.txt" } | Select-Object -First 1
        $roda = $versaoGit.assets | Where-Object { $_.name -like "estructo_nucleo-*win_amd64.whl" } | Select-Object -First 1
        $tmp = Join-Path ([System.IO.Path]::GetTempPath()) "estructo-nucleo"
        New-Item -ItemType Directory -Force -Path $tmp | Out-Null
        if ($txt -and $roda) {
            $arquivoTxt = Join-Path $tmp "nucleo-arvore.txt"
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 60 $txt.browser_download_url -OutFile $arquivoTxt
            if ((Get-Content $arquivoTxt -Raw).Trim() -eq $arvoreNucleo) {
                $arquivoRoda = Join-Path $tmp $roda.name
                Invoke-WebRequest -UseBasicParsing -TimeoutSec 300 $roda.browser_download_url -OutFile $arquivoRoda
                & $python -m pip install --quiet --force-reinstall --no-deps $arquivoRoda
                if ($LASTEXITCODE -eq 0) {
                    Set-Content -Path $arquivoNucleo -Value $arvoreNucleo
                    $instalado = $true
                    Escrever "Núcleo Rust atualizado." Cyan
                }
            }
        }
    } catch { }
    if (-not $instalado) {
        & $python -m pip uninstall --quiet -y estructo_nucleo *> $null
        if (Test-Path $arquivoNucleo) { Remove-Item $arquivoNucleo }
        Escrever "O núcleo Rust desta versão ainda não está publicado (ou não baixou). O Estructo abre na reserva em Python, mais lenta; feche e abra de novo em alguns minutos." Yellow
    }
}
$ErrorActionPreference = "Stop"

# 4. Testes (só com -ComTestes, pelo "Testar Estructo.cmd")
if ($ComTestes) {
    Escrever "Rodando os testes..." Cyan
    $env:QT_QPA_PLATFORM = "offscreen"
    & $python -m pytest -q
    $codigoTestes = $LASTEXITCODE
    Remove-Item Env:QT_QPA_PLATFORM
    if ($codigoTestes -ne 0) {
        Escrever "ATENÇÃO: há testes falhando nesta versão. O app vai abrir, mas não confie nela para aceite." Red
        $aviso = $true
    } else {
        Escrever "Testes OK." Green
    }
}

# 5. Abrir o app
Escrever "Abrindo o Estructo..." Cyan
$pythonw = Join-Path $pastaVenv "Scripts\pythonw.exe"
Start-Process -FilePath $pythonw -ArgumentList "app.py" -WorkingDirectory $PSScriptRoot

if ($ComTestes) {
    if ($aviso) { Read-Host "Leia os avisos acima e tecle Enter para fechar esta janela" | Out-Null }
} else {
    MostrarAvisos
}
