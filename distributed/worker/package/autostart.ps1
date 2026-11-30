param([switch]$UserOnly, [switch]$NoStart, [switch]$Remove, [string]$TaskName = 'OpenFrontSI-Worker')
# Demarrage automatique du worker OpenFront SI.
#  - Administrateur : tache planifiee AU DEMARRAGE DE WINDOWS (avant toute ouverture de session), compte SYSTEM => pour TOUS les utilisateurs,
#    sans limite de duree, y compris sur batterie, relancee en cas d'echec. Le proxy est retrouve par le worker (dernier proxy memorise dans worker-data).
#  - Sinon : lanceur dans le dossier Demarrage de l'utilisateur courant seulement.
$ErrorActionPreference = 'Stop'
$dir = $PSScriptRoot
$bat = Join-Path $dir 'START_WORKER_SERVICE.bat'
$startup = [Environment]::GetFolderPath('Startup')
$launcher = Join-Path $startup 'OpenFrontSI-Worker.bat'
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if ($Remove) {
    Remove-Item $launcher -ErrorAction SilentlyContinue
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        if (-not $isAdmin) { Write-Host 'Droits administrateur requis pour supprimer la tache planifiee : relancez en administrateur.'; exit 1 }
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    }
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
    Remove-Item $launcher -ErrorAction SilentlyContinue
    if (-not $NoStart) { Start-ScheduledTask -TaskName $TaskName }
    Write-Host "OK : tache planifiee '$TaskName' installee (demarrage de Windows, tous les utilisateurs, compte SYSTEM)."
    Write-Host 'Pause : PAUSE_WORKER.bat. Arret : STOP_WORKER.bat. Suppression : UNINSTALL_AUTOSTART.bat. Journal : worker-data\service.log'
} else {
    Set-Content -Path $launcher -Value ("@echo off`r`nstart `"OpenFront SI worker`" /min `"" + $bat + "`"") -Encoding ASCII
    Write-Host "OK : lanceur installe pour CE compte seulement : $launcher"
    Write-Host 'Pour tous les utilisateurs, relancez INSTALL_AUTOSTART.bat en administrateur.'
}
