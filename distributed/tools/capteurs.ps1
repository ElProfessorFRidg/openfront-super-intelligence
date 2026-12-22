# Capteurs du PC en direct : envoie temperature, processeur, RAM, memoire engagee et disque au coordinateur toutes les 5 s.
# Independant du worker : aucun redemarrage, aucun effet sur les taches. Lit le jeton DEJA present sur ce PC (state.json du worker) ; ne l'affiche et ne l'ecrit jamais.
# Arret : supprimer capteurs.on a cote de ce script (arret en moins de 10 s). Une seule instance a la fois (mutex).
$ErrorActionPreference = 'Stop'; $ici = Split-Path -Parent $MyInvocation.MyCommand.Path; $drapeau = Join-Path $ici 'capteurs.on'; $journal = Join-Path $ici 'capteurs.log'
$m = New-Object Threading.Mutex($false, 'Local\OFSI-Capteurs'); try { if (-not $m.WaitOne(0)) { exit 0 } } catch [Threading.AbandonedMutexException] { }
function Note($t) { try { if ((Test-Path $journal) -and (Get-Item $journal).Length -gt 200KB) { Remove-Item $journal }; Add-Content $journal ('{0:s} {1}' -f (Get-Date), $t) } catch { } }
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; [Diagnostics.Process]::GetCurrentProcess().PriorityClass = 'BelowNormal'
$inv = [Globalization.CultureInfo]::InvariantCulture; $base = Join-Path $env:LOCALAPPDATA 'OFSI'; $attente = 5; $jeton = $null; Note 'demarrage'
while (Test-Path $drapeau) {
  $t0 = Get-Date
  try {
    if (-not $jeton) {                       # lu au demarrage et apres un echec seulement (le worker reecrit state.json : ne pas le garder ouvert)
      $cfg = Get-Content (Join-Path $base 'worker.json') -Raw | ConvertFrom-Json; $wd = $cfg.work_dir; if (-not [IO.Path]::IsPathRooted($wd)) { $wd = Join-Path $base $wd }
      $jeton = (Get-Content (Join-Path $wd 'state.json') -Raw | ConvertFrom-Json).token; if (-not $jeton) { throw 'worker non enrole' }
    }
    $o = Get-CimInstance Win32_OperatingSystem; $c = Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation | Where-Object { $_.Name -match '^\d+,\d+$' }
    $b = @{ ram_avail_gb = [Math]::Round($o.FreePhysicalMemory / 1MB, 1); commit_pct = [Math]::Round(100 * ($o.TotalVirtualMemorySize - $o.FreeVirtualMemory) / $o.TotalVirtualMemorySize, 1)
            disk_free_gb = [Math]::Round((New-Object IO.DriveInfo $env:SystemDrive).AvailableFreeSpace / 1GB, 1); cpu_pct = [Math]::Round(($c | Measure-Object PercentProcessorTime -Average).Average, 1)
            ghz = [Math]::Round((($c | ForEach-Object { $_.PercentProcessorTime / 100 * $_.ProcessorFrequency * $_.PercentProcessorPerformance / 1e5 }) | Measure-Object -Sum).Sum, 1) }
    $z = Get-CimInstance Win32_PerfFormattedData_Counters_ThermalZoneInformation -ErrorAction SilentlyContinue | Measure-Object HighPrecisionTemperature -Maximum
    if ($z.Maximum) { $b.temp_c = [Math]::Round($z.Maximum / 10 - 273.15, 1) }
    Invoke-RestMethod -Method Post -Uri ($cfg.coordinator.TrimEnd('/') + '/api/v1/worker/sensors') -Headers @{ Authorization = "Bearer $jeton" } -ContentType 'application/json' -Body ($b | ConvertTo-Json -Compress) -TimeoutSec 8 | Out-Null
    if ($attente -ne 5) { Note 'envoi retabli' }; $attente = 5
  } catch { $jeton = $null; if ($attente -eq 5) { Note ('envoi impossible : ' + $_.Exception.Message) }; $attente = [Math]::Min(60, $attente * 2) }
  $reste = $attente - ((Get-Date) - $t0).TotalSeconds; while ($reste -gt 0 -and (Test-Path $drapeau)) { Start-Sleep -Milliseconds ([int](1000 * [Math]::Min(2, $reste))); $reste -= 2 }
}
Note 'arret demande'
