param([ValidateSet('stop','status','logs','force')][string]$Action = 'status', [switch]$NoPrompt, [int]$WaitSeconds = 180)
# Controle du worker OpenFront SI : arret propre, etat, journal en direct, arret force.
# Detection de "worker en cours" : worker-data\worker.lock est tenu ouvert par le worker (impossible de l'ouvrir en exclusivite).
$ErrorActionPreference = 'Continue'
$dir = $PSScriptRoot
$wd = Join-Path $dir 'worker-data'
$lock = Join-Path $wd 'worker.lock'
$log = Join-Path $wd 'worker.log'      # journal du worker (lancement manuel ET demarrage automatique) ; service.log ne contient que les erreurs brutes du lanceur
$TaskName = 'OpenFrontSI-Worker'

function Test-Running {
    if (-not (Test-Path $lock)) { return $false }
    try { $fs = [System.IO.File]::Open($lock, 'Open', 'Read', 'None'); $fs.Close(); return $false }
    catch { return $true }       # partage refuse : le worker tient le fichier
}

switch ($Action) {
'status' {
    $running = Test-Running
    $pidFile = Join-Path $wd 'worker.pid'
    $procId = if (Test-Path $pidFile) { (Get-Content $pidFile -TotalCount 1) } else { '?' }
    if ($running) { Write-Host "Worker : EN COURS (PID $procId)" -ForegroundColor Green } else { Write-Host 'Worker : arrete' -ForegroundColor Yellow }
    $t = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    $vbs = Join-Path ([Environment]::GetFolderPath('Startup')) 'OpenFrontSI-Worker.vbs'
    if ($t) { Write-Host "Demarrage automatique : tache planifiee '$TaskName' (etat : $($t.State)), tous les utilisateurs" }
    elseif (Test-Path $vbs) { Write-Host "Demarrage automatique : lanceur du compte courant ($vbs)" }
    else { Write-Host 'Demarrage automatique : non installe (INSTALL_AUTOSTART.bat)' }
    foreach ($f in 'PAUSE','STOP') { if (Test-Path (Join-Path $wd $f)) { Write-Host "Fichier $f present." -ForegroundColor Yellow } }
    if (Test-Path $log) { Write-Host '--- 15 dernieres lignes du journal ---'; Get-Content $log -Tail 15 }
    else { Write-Host 'Pas encore de journal (worker-data\worker.log).' }
}
'logs' {
    if (-not (Test-Path $log)) { Write-Host "Journal absent : $log (le worker n'a jamais demarre dans ce dossier)."; exit 1 }
    $Host.UI.RawUI.WindowTitle = 'Journal du worker OpenFront SI (Ctrl+C pour fermer, le worker continue)'
    Get-Content $log -Tail 40 -Wait
}
'stop' {
    if (-not (Test-Running)) {
        Remove-Item (Join-Path $wd 'STOP'), (Join-Path $wd 'STOPPED') -ErrorAction SilentlyContinue
        Write-Host 'Aucun worker en cours.'; exit 0
    }
    if (-not (Test-Path $wd)) { New-Item -ItemType Directory $wd | Out-Null }
    New-Item -ItemType File -Force (Join-Path $wd 'STOP') | Out-Null
    Write-Host 'Arret demande : la tache en cours sauvegarde son checkpoint puis est reprise ailleurs (jusqu a quelques minutes pour un entrainement)...'
    $t0 = Get-Date
    while ((Test-Running) -and (((Get-Date) - $t0).TotalSeconds -lt $WaitSeconds)) { Start-Sleep -Seconds 2; Write-Host -NoNewline '.' }
    Write-Host ''
    if (-not (Test-Running)) {
        Write-Host 'Worker arrete.' -ForegroundColor Green
        Write-Host 'Il redemarrera au prochain demarrage de Windows (ou au prochain lancement manuel). Pour empecher cela : UNINSTALL_AUTOSTART.bat.'
        exit 0
    }
    Write-Host "Le worker tourne encore apres $WaitSeconds s." -ForegroundColor Yellow
    if ($NoPrompt) { exit 2 }
    if ((Read-Host 'Forcer l arret maintenant ? La tache repartira du dernier checkpoint (o/N)') -match '^[oOyY]') { & $PSCommandPath -Action force -NoPrompt }
}
'force' {
    if (-not (Test-Path $wd)) { New-Item -ItemType Directory $wd | Out-Null }
    New-Item -ItemType File -Force (Join-Path $wd 'STOPPED') | Out-Null          # le lanceur ne relancera pas
    Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    $procs = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and ($_.CommandLine -match 'START_WORKER' -or $_.CommandLine -match 'distributed\.worker\.worker') -and $_.ProcessId -ne $PID }
    foreach ($p in ($procs | Sort-Object { if ($_.Name -like 'cmd*') { 0 } else { 1 } })) { & taskkill /F /T /PID $p.ProcessId 2>$null | Out-Null }
    Start-Sleep -Seconds 2
    Remove-Item (Join-Path $wd 'STOP') -ErrorAction SilentlyContinue
    if (Test-Running) { Write-Host 'Impossible d arreter le worker (droits ?) : relancez en administrateur.' -ForegroundColor Red; exit 1 }
    Write-Host 'Worker arrete de force.' -ForegroundColor Green
}
}
