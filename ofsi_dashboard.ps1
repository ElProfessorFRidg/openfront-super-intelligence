<#
  OpenFront SI — tableau de bord des RESULTATS en un clic (Windows). Lecture seule, 127.0.0.1 uniquement, aucune dependance externe.
  Usage :  .\ofsi_dashboard.ps1 [-Port 8766] [-Root CHEMIN] [-NoBrowser] [-Stop]
  Python : python\python.exe (ZIP portable) si present, sinon .venv-gpu, sinon python du PATH.
  NON TESTE sous Windows (developpe et teste sous Linux) : voir docs/DASHBOARD.md.
#>
param([int]$Port = 8766, [string]$Root = "", [switch]$NoBrowser, [switch]$Stop)
$ErrorActionPreference = "Stop"
$Here = $PSScriptRoot; Set-Location $Here
if (-not $Root) { $Root = $Here }
$PidFile = Join-Path $Here ".results_board.$Port.pid"; $Url = "http://127.0.0.1:$Port/"
function Say($m, $c = "Cyan") { Write-Host "[OpenFront-SI] $m" -ForegroundColor $c }
if ($Stop) {
    if (Test-Path $PidFile) { Stop-Process -Id ([int](Get-Content $PidFile)) -ErrorAction SilentlyContinue; Remove-Item $PidFile; Say "tableau de bord arrete" "Green" }
    exit 0
}
$Py = @((Join-Path $Here "python\python.exe"), (Join-Path $Here ".venv-gpu\Scripts\python.exe")) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Py) { $Py = "python" }
$running = $false
if (Test-Path $PidFile) { $running = [bool](Get-Process -Id ([int](Get-Content $PidFile)) -ErrorAction SilentlyContinue) }
if (-not $running) {
    $p = Start-Process -PassThru -WindowStyle Hidden -FilePath $Py -ArgumentList @("-X", "utf8", "-m", "ofsi.results_board", "--port", "$Port", "--root", "`"$Root`"") `
        -WorkingDirectory $Here -RedirectStandardOutput "$Here\results_board.log" -RedirectStandardError "$Here\results_board.err"
    try { $p.PriorityClass = "Idle" } catch { }
    Set-Content -Path $PidFile -Value $p.Id
    Start-Sleep 2
    if ($p.HasExited) { Say "ECHEC du demarrage (voir results_board.err)" "Red"; Get-Content "$Here\results_board.err" -ErrorAction SilentlyContinue; Remove-Item $PidFile; exit 1 }
} else { Say "deja lance" }
Say "Resultats (lecture seule) : $Url  ; arret : .\ofsi_dashboard.ps1 -Stop" "Green"
if (-not $NoBrowser) { Start-Process $Url }
