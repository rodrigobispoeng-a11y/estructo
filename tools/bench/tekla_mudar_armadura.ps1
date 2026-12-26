# TK.4c: no modelo de teste aberto no Tekla (EST-...), muda as armaduras que o Estructo pôs numa peça.
# Uso: tekla_mudar_armadura.ps1 -Peca S3 -Posicao N1 -Bitola 16 [-Aco CA-50] [-Passo 200] [-Apagar]
param([string]$Peca, [string]$Posicao, [string]$Bitola = '', [string]$Aco = '', [double]$Passo = 0, [switch]$Apagar)
$bin = Split-Path (Get-Process TeklaStructures | Select-Object -First 1).Path
[AppDomain]::CurrentDomain.add_AssemblyResolve([ResolveEventHandler] { param($s, $e)
    $f = Join-Path $bin ($e.Name.Split(',')[0] + '.dll'); if (Test-Path $f) { [Reflection.Assembly]::LoadFrom($f) } })
# a Unsafe antes da primeira chamada: sem ela o canal com o Tekla trava
foreach ($d in 'System.Runtime.CompilerServices.Unsafe.dll', 'Tekla.Structures.dll', 'Tekla.Structures.Model.dll') {
    if (Test-Path "$bin\$d") { [Reflection.Assembly]::LoadFrom("$bin\$d") | Out-Null } }
$m = New-Object Tekla.Structures.Model.Model
if (-not $m.GetInfo().ModelName.StartsWith('EST-')) { throw 'abra um modelo de teste (EST-...)' }
$en = $m.GetModelObjectSelector().GetAllObjectsWithType([Type[]]@([Tekla.Structures.Model.Reinforcement]))
$alvos = @()
while ($en.MoveNext()) {
    $r = $en.Current; $id = ''; $r.GetUserProperty('ESTRUCTO_ID', [ref]$id) | Out-Null
    if ($id -and $r.Name -eq $Posicao -and $r.Father.Name -eq $Peca) { $alvos += $r }
}
$n = 0
foreach ($r in $alvos) {
    if ($Apagar) { if ($r.Delete()) { $n++ }; continue }
    if ($Bitola) { $r.Size = $Bitola }
    if ($Aco) { $r.Grade = $Aco }
    if ($Passo -gt 0 -and $r -is [Tekla.Structures.Model.RebarGroup]) {
        $total = 0.0; foreach ($s in $r.Spacings) { $total += $s }
        $vaos = [Math]::Max(1, [Math]::Round($total / $Passo))
        $novos = New-Object System.Collections.ArrayList
        for ($k = 0; $k -lt $vaos; $k++) { $novos.Add([double]($total / $vaos)) | Out-Null }
        $r.Spacings = $novos
    }
    if ($r.Modify()) { $n++ }
}
$m.CommitChanges() | Out-Null
"$n de $($alvos.Count) armaduras mexidas"
