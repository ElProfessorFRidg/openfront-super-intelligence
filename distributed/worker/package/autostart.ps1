param([switch]$UserOnly, [switch]$NoStart, [switch]$Remove, [switch]$KeepRunning, [switch]$Status, [string]$TaskName = 'OpenFrontSI-Worker', [string]$WatchName = 'OpenFrontSI-Worker-Watchdog')
# Demarrage automatique du worker OpenFront SI.
#  - Administrateur : tache planifiee AU DEMARRAGE DE WINDOWS (avant toute ouverture de session), compte SYSTEM => pour TOUS les utilisateurs,
#    sans limite de duree, y compris sur batterie, relancee en cas d'echec. Le proxy est retrouve par le worker (dernier proxy memorise dans worker-data).
#  - Sinon : lanceur dans le dossier Demarrage de l'utilisateur courant seulement.
$ErrorActionPreference = 'Stop'
$dir = $PSScriptRoot
$bat = Join-Path $dir 'START_WORKER_SERVICE.bat'
$startup = [Environment]::GetFolderPath('Startup')
$launcher = Join-Path $startup 'OpenFrontSI-Worker.vbs'
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if ($Status) {
    # Etat du demarrage automatique, lu par le worker (commande depuis l'interface) : une seule ligne, sans modification.
    $mode = 'none'
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) { $mode = 'task' }
    elseif ((Test-Path $launcher) -or (Test-Path (Join-Path $startup 'OpenFrontSI-Worker.bat'))) { $mode = 'user' }
    Write-Output "OFSI_AUTOSTART=$mode admin=$isAdmin"
    exit 0
}
if ($Remove) {
    Remove-Item $launcher -ErrorAction SilentlyContinue
    Remove-Item (Join-Path $startup 'OpenFrontSI-Worker.bat') -ErrorAction SilentlyContinue   # ancien lanceur (versions anterieures)
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        if (-not $isAdmin) { Write-Host 'Droits administrateur requis pour supprimer la tache planifiee : relancez en administrateur.'; exit 1 }
        if (-not $KeepRunning) { Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }   # -KeepRunning : commande distante, le worker qui l'execute doit survivre
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    }
    if (Get-ScheduledTask -TaskName $WatchName -ErrorAction SilentlyContinue) { Unregister-ScheduledTask -TaskName $WatchName -Confirm:$false }
    Write-Host 'Demarrage automatique supprime.'
    exit 0
}
if (-not (Test-Path (Join-Path $dir 'worker.json'))) {
    Write-Host 'worker.json absent : lancez d abord START_WORKER.bat une fois (configuration et enrolement), puis relancez ce script.'
    exit 1
}
if ($isAdmin -and -not $UserOnly) {
    $action = New-ScheduledTaskAction -Execute $bat -WorkingDirectory $dir
    $trigger = New-ScheduledTaskTrigger -AtStartup
    $trigger.Delay = 'PT30S'
    $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -RestartCount 99 -RestartInterval (New-TimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Worker OpenFront SI (calcul distribue) : demarre avec Windows pour tous les utilisateurs.' -Force | Out-Null
    # Surveillance : toutes les 5 min, relance le lanceur s'il est mort (process tue, boucle sortie). Doublon impossible : verrou du worker (code 3).
    # Un arret VOULU (STOP_WORKER / interface : marqueur worker-data\STOPPED) est respecte : argument "watchdog" du lanceur.
    $wAction = New-ScheduledTaskAction -Execute $bat -Argument 'watchdog' -WorkingDirectory $dir
    $wTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) -RepetitionInterval (New-TimeSpan -Minutes 5)
    Register-ScheduledTask -TaskName $WatchName -Action $wAction -Trigger $wTrigger -Principal $principal -Settings $settings -Description 'Worker OpenFront SI : relance automatique si arrete anormalement.' -Force | Out-Null
    Remove-Item $launcher -ErrorAction SilentlyContinue
    if (-not $NoStart) { Start-ScheduledTask -TaskName $TaskName }
    Write-Host "OK : tache planifiee '$TaskName' installee (demarrage de Windows, tous les utilisateurs, compte SYSTEM)."
    Write-Host 'Pause : PAUSE_WORKER.bat. Arret : STOP_WORKER.bat. Suppression : UNINSTALL_AUTOSTART.bat. Journal : worker-data\service.log'
} else {
    # VBS + WScript.Shell.Run(..., 0, False) : demarre $bat SANS AUCUNE fenetre visible (pythonw.exe deja sans console ; le 0 masque aussi la
    # fenetre cmd.exe qui execute le .bat). Technique standard de lancement silencieux ; honnetement nomme "OpenFrontSI-Worker", pas deguise.
    $vbs = '"' + $bat.Replace('"', '""') + '"'
    Set-Content -Path $launcher -Value ("CreateObject(`"WScript.Shell`").Run $vbs, 0, False") -Encoding ASCII
    Write-Host "OK : lanceur installe pour CE compte seulement (ouverture de session) : $launcher"
    Write-Host 'Pour demarrer avant toute ouverture de session (tous les utilisateurs), relancez INSTALL_AUTOSTART.bat en administrateur.'
}
