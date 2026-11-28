<#
Runners do CI só à noite no DESKTOP-ROD (pedido do Eng. Rodrigo em 28/11/2026: os runners de dia atrapalham o trabalho;
à noite ajudam a zerar a fila de PRs).

Uso (PowerShell como Administrador, no DESKTOP-ROD):
  .\tools\ci\runners-noturnos.ps1 -Instalar        # cria as tarefas «Estructo CI liga» (22h) e «Estructo CI desliga» (7h)
  .\tools\ci\runners-noturnos.ps1 -Ligar           # liga agora
  .\tools\ci\runners-noturnos.ps1 -Desligar        # desliga agora, esperando a rodada em curso terminar
  .\tools\ci\runners-noturnos.ps1 -Remover         # apaga as duas tarefas (os runners ficam como estão)

Ligar: serviço em Manual e iniciado. Desligar: espera o runner ficar sem rodada (processo Runner.Worker da pasta dele)
até -EsperaMin minutos, para e põe em Desativado, para o Windows não religar ao reiniciar. Rodada que passar do prazo é
cortada; a fila do CI refaz a rodada que caiu com o runner (MAX_TENTATIVAS em tools/ci/fila.py).
#>
param(
    [switch]$Instalar,
    [switch]$Ligar,
    [switch]$Desligar,
    [switch]$Remover,
    [string[]]$Runners = @("DESKTOP-ROD-1", "DESKTOP-ROD-2"),   # 2 runners: ~11 GB no pico com PYTEST_N 3 (27/11)
    [string]$HoraLiga = "22:00",
    [string]$HoraDesliga = "07:00",
    [int]$EsperaMin = 100                                       # timeout do job pytest é 90 min
)
$ErrorActionPreference = "Stop"

function Servicos {
    foreach ($r in $Runners) {
        $s = Get-Service -Name "actions.runner.*.$r" -ErrorAction SilentlyContinue
        if (-not $s) { Write-Warning "serviço do runner $r não encontrado"; continue }
        $s
    }
}

function PastaDoRunner($servico) {
    $cmd = (Get-CimInstance Win32_Service -Filter "Name='$($servico.Name)'").PathName.Trim('"')
    Split-Path (Split-Path $cmd -Parent) -Parent     # ...\actions-runnerN\bin\RunnerService.exe -> ...\actions-runnerN
}

function Ocupado($pasta) {
    [bool](Get-CimInstance Win32_Process -Filter "Name='Runner.Worker.exe'" |
        Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($pasta, [StringComparison]::OrdinalIgnoreCase) })
}

if ($Ligar) {
    foreach ($s in Servicos) {
        Set-Service -Name $s.Name -StartupType Manual
        Start-Service -Name $s.Name
        Write-Host "$($s.Name): ligado"
    }
}

if ($Desligar) {
    $prazo = (Get-Date).AddMinutes($EsperaMin)
    foreach ($s in Servicos) {
        $pasta = PastaDoRunner $s
        while ((Ocupado $pasta) -and (Get-Date) -lt $prazo) {
            Write-Host "$($s.Name): rodada em curso; esperando"
            Start-Sleep -Seconds 60
        }
        Stop-Service -Name $s.Name -Force -ErrorAction SilentlyContinue
        Set-Service -Name $s.Name -StartupType Disabled
        Write-Host "$($s.Name): desligado"
    }
}

if ($Instalar) {
    # cópia fora do OneDrive: a conta SYSTEM da tarefa pode não enxergar arquivo só na nuvem
    $pastaFixa = Join-Path $env:ProgramData "EstructoCI"
    New-Item -ItemType Directory -Force -Path $pastaFixa | Out-Null
    $script = Join-Path $pastaFixa "runners-noturnos.ps1"
    Copy-Item -Path $PSCommandPath -Destination $script -Force
    $lista = ($Runners | ForEach-Object { "'$_'" }) -join ","
    # -Command (e não -File): com -File a lista de runners chegaria como um texto só
    $base = "-NoProfile -ExecutionPolicy Bypass -Command `"& '$script' -Runners $lista"
    $quem = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    $ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 3)
    Register-ScheduledTask -TaskName "Estructo CI liga" -Force -Principal $quem -Settings $ajustes `
        -Trigger (New-ScheduledTaskTrigger -Daily -At $HoraLiga) `
        -Action (New-ScheduledTaskAction -Execute "powershell.exe" -Argument "$base -Ligar`"") | Out-Null
    Register-ScheduledTask -TaskName "Estructo CI desliga" -Force -Principal $quem -Settings $ajustes `
        -Trigger (New-ScheduledTaskTrigger -Daily -At $HoraDesliga) `
        -Action (New-ScheduledTaskAction -Execute "powershell.exe" -Argument "$base -Desligar`"") | Out-Null
    Write-Host "tarefas criadas: liga às $HoraLiga, desliga às $HoraDesliga ($($Runners -join ', '))"
    $agora = (Get-Date).TimeOfDay
    if ($agora -ge [TimeSpan]::Parse($HoraLiga) -or $agora -lt [TimeSpan]::Parse($HoraDesliga)) {
        Write-Host "já é noite: ligando agora"
        & $script -Ligar -Runners $Runners
    } else {
        & $script -Desligar -Runners $Runners -EsperaMin 0
    }
}

if ($Remover) {
    Unregister-ScheduledTask -TaskName "Estructo CI liga" -Confirm:$false -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName "Estructo CI desliga" -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "tarefas removidas"
}
