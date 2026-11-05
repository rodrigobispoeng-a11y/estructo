# Roda o agente do Estructo sem parar: uma iteração do roadmap por chamada do Claude Code,
# até concluir o roadmap, chegar a um ponto de validação humana, falhar seguidamente ou
# atingir o limite de iterações.
# Uso:  powershell -ExecutionPolicy Bypass -File .\rodar-agente.ps1 -Max 20
param([int]$Max = 20)

Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force logs | Out-Null
$falhas = 0
for ($i = 1; $i -le $Max; $i++) {
    $log = "logs\iteracao-$(Get-Date -Format yyyyMMdd-HHmmss).log"
    Write-Host "=== Iteração $i de $Max -> $log"
    claude -p "/avancar" --permission-mode acceptEdits | Tee-Object -FilePath $log
    if ($LASTEXITCODE -ne 0) { $falhas++ } else { $falhas = 0 }
    if (Select-String -Path $log -Pattern "ROADMAP CONCLUÍDO" -Quiet) { Write-Host "Roadmap concluído."; break }
    if (Select-String -Path $log -Pattern "AGUARDA VALIDAÇÃO" -Quiet) {
        Write-Host "Parado para validação do Eng. Rodrigo. Veja docs\PROGRESSO.md e $log"
        break
    }
    if ($falhas -ge 3) { Write-Host "3 falhas seguidas, parando. Veja $log"; break }
}
