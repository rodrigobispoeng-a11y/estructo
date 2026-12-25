# MET.6: resistencias do MetalCheck (TQS) para os casos de metalcheck_met6.py, nas edicoes de 2008 e 2024 da NBR 8800.
# So le a biblioteca instalada: nao abre o TQS nem grava na pasta dele. Uma linha por caso e edicao, com os grupos entre barras:
# traccao | compressao (l) | flexao_x em cima (lb, cb) | flexao_x embaixo | flexao_y | cortante y e x | interacao (cargas)
#   powershell -ExecutionPolicy Bypass -File metalcheck_met6.ps1 -Casos casos.txt -Saida metalcheck.txt
param([string]$Casos, [string]$Saida, [string]$Tqs = 'C:\TQSW')
$ErrorActionPreference = 'Stop'
$inv = [Globalization.CultureInfo]::InvariantCulture
[Threading.Thread]::CurrentThread.CurrentCulture = $inv
[void][Reflection.Assembly]::LoadFrom("$Tqs\EXEC\X64\stdolp.dll")
$nbr = 'Steel.Codes.NBR'
$destravados = 2.0, 4.0, 8.0
$travamentos = 0.5, 3.0, 6.0, 12.0
$cbs = 1.0, 1.3
$cargas = @(@(1e5, 6e4, 5e3), @(3e5, 4e4, 8e3), @(3e5, 4e4, 0))           # N de compressao, Mx e My, em 4 m, constantes

function KN($r) { if ($r.IsApplicable) { [Math]::Abs($r.ResistanceValue / 1000).ToString('G7', $inv) } else { '-' } }
function Momento($p, $m, $lb, $cb, $sinal, $n) {
    $esbelta = New-Object "$nbr.ResistanceBendingMomentSlenderWeb" ($p, $m, $lb, $cb, $sinal, $n)
    if ($esbelta.IsSlenderWeb) { return KN $esbelta }
    KN (New-Object "$nbr.ResistanceBendingMomentProfileIAxisX" ($p, $m, $lb, $cb, $sinal, $n))
}
function Interacao($p, $m, $ano, $e) {
    $norma = New-Object "$nbr.NBR8800"; $norma.Parameters.Year = $ano; $norma.Combinations.Clear()
    $elu = New-Object Steel.LoadCombination ('ELU', '', [double[]](1, 1, 1), [Steel.LoadCombinationType]::ULS)
    $norma.Combinations.Add($elu)
    $barra = New-Object Steel.SolvedBarElement ((New-Object Steel.SteelCrossSection ($p, $m)), 4.0)
    $barra.BarType = 'Column'
    foreach ($k in 'Kx', 'Ky', 'Kz') { $barra.SlendernessMultipliers.$k = 1 }
    for ($i = 0; $i -lt 3; $i++) {
        $f = [Steel.Geometry.LinearFunction2D]::ConstantFunction($e[$i], 0, 4.0)
        $barra.SetDiagram((New-Object Steel.Diagram ($f, $elu, [Steel.EffortDiagramType]('Fx', 'Mz', 'My')[$i])))
    }
    $r = $norma.CreateChecks($barra) | Where-Object { "$($_.CheckType)" -eq 'Interaction' }
    if ($r) { $r.PercentageOfUse.ToString('G7', $inv) } else { '-' }
}

$linhas = foreach ($linha in (Get-Content $Casos -Encoding UTF8 | Where-Object { $_ })) {
    $c = $linha.Split('|')
    $v = @($c | Select-Object -Skip 2 | ForEach-Object { [double]::Parse($_, $inv) })                   # d b tf tw bi tfi soldado fy fu
    if ($c[1] -eq 'T') {
        $p = New-Object Steel.Catalogs.Profiles.ProfileT; $p.d = $v[0]; $p.bf = $v[1]; $p.tf = $v[2]; $p.tw = $v[3]; $p.FlangeOnTop = $true
    } else { $p = New-Object "Steel.Catalogs.Profiles.Profile$($c[1])" ($v[0], $v[1], $v[2], $v[4], $v[5], $v[3]) }
    $p.FabricationMode = $(if ($v[6]) { 'Welded' } else { 'Rolled' })
    $m = New-Object Steel.MaterialSteel (($v[7] * 1e6), ($v[8] * 1e6), 2e11)
    $k = New-Object Steel.SlendernessMultipliers; $k.Kx = 1; $k.Ky = 1; $k.Kz = 1
    foreach ($ano in 2008, 2024) {
        $n = New-Object "$nbr.NBR8800Parameters"; $n.Year = $ano
        $g = @(KN (New-Object "$nbr.ResistanceTension" ($p, $m, 1.1)))
        $g += ($destravados | ForEach-Object { KN (New-Object "$nbr.ResistanceCompression" ($p, $m, $_, $_, $_, $k, $n)) }) -join ' '
        if ($c[1] -eq 'I') {
            foreach ($s in 'Positive', 'Negative') {
                $g += ($travamentos | ForEach-Object { $lb = $_; $cbs | ForEach-Object { Momento $p $m $lb $_ $s $n } }) -join ' '
            }
            $g += KN (New-Object "$nbr.ResistanceBendingMomentProfileIAxisY" ($p, $m, 1.0, 1.0, 'Positive', $n))
        } else { $g += '-', '-', '-' }
        $g += ('Y', 'X' | ForEach-Object { KN (New-Object "$nbr.ResistanceShear" ($p, $m, 0, 6.0, 'Positive', $_, $n)) }) -join ' '
        $g += $(if ($c[1] -eq 'I') { ($cargas | ForEach-Object { Interacao $p $m $ano $_ }) -join ' ' } else { '-' })
        "$($c[0])|$ano|" + ($g -join '|')
    }
}
[IO.File]::WriteAllLines($Saida, [string[]]$linhas, (New-Object Text.UTF8Encoding $false))
"$(@($linhas).Count) linhas em $Saida"
