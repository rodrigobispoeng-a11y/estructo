# GR.6: captura e zoom no EAG do TQS SEM tomar a tela do usuário (janela em segundo plano).
# Uso: eag_tela.ps1 -Saida <png> [-ZoomX <px> -ZoomY <px> -Passos <n>]   (px na imagem da janela; Passos>0 aproxima)
param([string]$Saida, [int]$ZoomX = -1, [int]$ZoomY = -1, [int]$Passos = 0, [int]$MoverX = -1, [int]$MoverY = -1)
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System; using System.Runtime.InteropServices;
public class EagW {
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(POINT p);
  [DllImport("user32.dll")] public static extern IntPtr ChildWindowFromPointEx(IntPtr h, POINT p, uint f);
  [DllImport("user32.dll")] public static extern bool ScreenToClient(IntPtr h, ref POINT p);
  [DllImport("user32.dll")] public static extern IntPtr PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  public struct RECT { public int L, T, R, B; }
  public struct POINT { public int X, Y; }
}
'@
$h = (Get-Process EAGW).MainWindowHandle
$r = New-Object EagW+RECT; [EagW]::GetWindowRect($h, [ref]$r) | Out-Null
if ($Passos -ne 0) {
  # desce na árvore de janelas até a folha sob o ponto (a vista do desenho)
  $alvo = $h
  while ($true) {
    $pt = New-Object EagW+POINT; $pt.X = $r.L + $ZoomX; $pt.Y = $r.T + $ZoomY
    [EagW]::ScreenToClient($alvo, [ref]$pt) | Out-Null
    $f = [EagW]::ChildWindowFromPointEx($alvo, $pt, 1)
    if ($f -eq [IntPtr]::Zero -or $f -eq $alvo) { break }
    $alvo = $f
  }
  $sx = $r.L + $ZoomX; $sy = $r.T + $ZoomY
  $lp = [IntPtr](($sy -shl 16) -bor ($sx -band 0xFFFF))
  $n = [Math]::Abs($Passos); $delta = if ($Passos -gt 0) { 120 } else { -120 }
  for ($i = 0; $i -lt $n; $i++) {
    $wp = [IntPtr](($delta -band 0xFFFF) -shl 16)
    [EagW]::PostMessage($alvo, 0x020A, $wp, $lp) | Out-Null
    Start-Sleep -Milliseconds 300
  }
  Start-Sleep -Milliseconds 800
  "vista: $alvo"
}
if ($MoverX -ge 0) {
  # cursor «virtual» num ponto vazio da vista: tira o realce de passagem do mouse (hover) antes da captura
  $alvo = $h
  while ($true) {
    $pt = New-Object EagW+POINT; $pt.X = $r.L + $MoverX; $pt.Y = $r.T + $MoverY
    [EagW]::ScreenToClient($alvo, [ref]$pt) | Out-Null
    $f = [EagW]::ChildWindowFromPointEx($alvo, $pt, 1)
    if ($f -eq [IntPtr]::Zero -or $f -eq $alvo) { break }
    $alvo = $f
  }
  $pt = New-Object EagW+POINT; $pt.X = $r.L + $MoverX; $pt.Y = $r.T + $MoverY
  [EagW]::ScreenToClient($alvo, [ref]$pt) | Out-Null
  [EagW]::PostMessage($alvo, 0x0200, [IntPtr]0, [IntPtr](($pt.Y -shl 16) -bor ($pt.X -band 0xFFFF))) | Out-Null
  Start-Sleep -Milliseconds 1500
  "mover: $alvo $($pt.X),$($pt.Y)"
}
$w = $r.R - $r.L; $hh = $r.B - $r.T
$bmp = New-Object System.Drawing.Bitmap $w, $hh
$g = [System.Drawing.Graphics]::FromImage($bmp); $dc = $g.GetHdc()
[EagW]::PrintWindow($h, $dc, 2) | Out-Null; $g.ReleaseHdc($dc)
$bmp.Save($Saida, [System.Drawing.Imaging.ImageFormat]::Png); "ok $w x $hh"
