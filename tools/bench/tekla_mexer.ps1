# TK.2b: no modelo de teste aberto no Tekla (EST-...), apaga as peças de um nome, copia uma e move outra. Uso: tekla_mexer.ps1 -Apagar V1 -Copiar V2 -Mover V3 -Dy 1500
param([string]$Apagar = '', [string]$Copiar = '', [string]$Mover = '', [double]$Dy = 1500, [switch]$SemMarca)
$bin = Split-Path (Get-Process TeklaStructures | Select-Object -First 1).Path
[AppDomain]::CurrentDomain.add_AssemblyResolve([ResolveEventHandler] { param($s, $e)
    $f = Join-Path $bin ($e.Name.Split(',')[0] + '.dll'); if (Test-Path $f) { [Reflection.Assembly]::LoadFrom($f) } })
foreach ($d in 'Tekla.Structures.dll', 'Tekla.Structures.Model.dll') { [Reflection.Assembly]::LoadFrom("$bin\$d") | Out-Null }
$m = New-Object Tekla.Structures.Model.Model
if (-not $m.GetInfo().ModelName.StartsWith('EST-')) { throw 'abra um modelo de teste (EST-...)' }
$v = New-Object Tekla.Structures.Geometry3d.Vector(0, $Dy, 0)
$pecas = @()
foreach ($tipo in 'BEAM', 'CONTOURPLATE') {
    $en = $m.GetModelObjectSelector().GetAllObjectsWithType([Tekla.Structures.Model.ModelObject+ModelObjectEnum]::$tipo)
    while ($en.MoveNext()) { $pecas += $en.Current }
}
$n = 0
foreach ($p in $pecas) {
    # só as peças que o Estructo pôs neste modelo de teste, ou, com -SemMarca, as feitas no Tekla
    $id = ''; $p.GetUserProperty('ESTRUCTO_ID', [ref]$id) | Out-Null
    if (($id -eq '') -ne [bool]$SemMarca) { continue }
    if ($Copiar -and $p.Name -eq $Copiar) { if ([Tekla.Structures.Model.Operations.Operation]::CopyObject($p, $v)) { $n++ } }
    if ($Mover -and $p.Name -eq $Mover) { if ([Tekla.Structures.Model.Operations.Operation]::MoveObject($p, $v)) { $n++ } }
    if ($Apagar -and $p.Name -eq $Apagar) { if ($p.Delete()) { $n++ } }
}
$m.CommitChanges() | Out-Null
"$n peças mexidas"
