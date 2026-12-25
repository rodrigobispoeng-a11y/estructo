# TK.2: faz no modelo de teste aberto no Tekla (EST-...) as mudanças que o «Atualizar pelo Tekla» deve trazer:
# troca a seção de uma peça em todos os níveis, move um pilar e cria uma viga. Uso: tekla_mudar.ps1 -Viga V1 -Perfil 700*200 -Pilar P6 -Dx 100
param([string]$Viga = 'V1', [string]$Perfil = '700*200', [string]$Pilar = 'P6', [double]$Dx = 100, [string]$Nova = '')
$bin = Split-Path (Get-Process TeklaStructures | Select-Object -First 1).Path
[AppDomain]::CurrentDomain.add_AssemblyResolve([ResolveEventHandler] { param($s, $e)
    $f = Join-Path $bin ($e.Name.Split(',')[0] + '.dll'); if (Test-Path $f) { [Reflection.Assembly]::LoadFrom($f) } })
foreach ($d in 'Tekla.Structures.dll', 'Tekla.Structures.Model.dll') { [Reflection.Assembly]::LoadFrom("$bin\$d") | Out-Null }
$m = New-Object Tekla.Structures.Model.Model
if (-not $m.GetInfo().ModelName.StartsWith('EST-')) { throw 'abra um modelo de teste (EST-...)' }
$n = 0
$en = $m.GetModelObjectSelector().GetAllObjectsWithType([Tekla.Structures.Model.ModelObject+ModelObjectEnum]::BEAM)
while ($en.MoveNext()) {
    $p = $en.Current
    if ($p.Name -eq $Viga) { $p.Profile.ProfileString = $Perfil; if ($p.Modify()) { $n++ } }
    if ($p.Name -eq $Pilar) { $a = $p.StartPoint; $b = $p.EndPoint; $a.X += $Dx; $b.X += $Dx; $p.StartPoint = $a; $p.EndPoint = $b; if ($p.Modify()) { $n++ } }
}
if ($Nova) {                                    # "x1,y1,z,x2,y2,perfil,material"
    $c = $Nova.Split(',')
    $v = New-Object Tekla.Structures.Model.Beam((New-Object Tekla.Structures.Geometry3d.Point([double]$c[0], [double]$c[1], [double]$c[2])),
        (New-Object Tekla.Structures.Geometry3d.Point([double]$c[3], [double]$c[4], [double]$c[2])))
    $v.Name = 'VIGA'; $v.Profile.ProfileString = $c[5]; $v.Material.MaterialString = $c[6]
    $v.Position.Depth = [Tekla.Structures.Model.Position+DepthEnum]::BEHIND; $v.Position.Rotation = [Tekla.Structures.Model.Position+RotationEnum]::TOP
    $v.Position.Plane = [Tekla.Structures.Model.Position+PlaneEnum]::MIDDLE
    if ($v.Insert()) { $n++ }
}
$m.CommitChanges() | Out-Null
"$n peças mudadas"
