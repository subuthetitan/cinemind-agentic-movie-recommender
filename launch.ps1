param([switch]$NoBrowser, [switch]$NoWait)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$run = Join-Path $root '.run'; New-Item -ItemType Directory -Force $run | Out-Null
$py = Join-Path $root '.venv\Scripts\python.exe'
$vite = Join-Path $root 'frontend\node_modules\vite\bin\vite.js'

function Test-Port($p) { try { $c = New-Object Net.Sockets.TcpClient; $c.Connect('127.0.0.1', $p); $c.Close(); $true } catch { $false } }
function Get-OurPid($name) {
  $f = Join-Path $run "$name.pid"
  if (Test-Path $f) { $id = [int](Get-Content $f -Raw).Trim(); if (Get-Process -Id $id -ErrorAction SilentlyContinue) { return $id } }
  return $null
}
function Start-Svc($name, $port, $exe, $argList, $wd) {
  $existing = Get-OurPid $name
  if ($existing) { Write-Host "[$name] already running (pid $existing), reusing."; return }
  if (Test-Port $port) {
    $own = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    $cl = if ($own) { (Get-CimInstance Win32_Process -Filter "ProcessId=$($own.OwningProcess)" -ErrorAction SilentlyContinue).CommandLine } else { $null }
    if ($cl -and $cl.ToLower().Contains($root.ToLower())) { Set-Content -Path (Join-Path $run "$name.pid") -Value $own.OwningProcess; Write-Host "[$name] already running from this folder (pid $($own.OwningProcess)), reusing."; return }
    throw "Port $port is already in use by another program (not started by CineMind). Close it or stop that program, then retry."
  }
  # Win32_Process.Create does not inherit our console/pipe handles, so callers (scripts, CI) are not blocked waiting for these long-lived services.
  $out = Join-Path $run "$name.out.log"; $err = Join-Path $run "$name.err.log"
  $cmdline = 'cmd.exe /c ""' + $exe + '" ' + ($argList -join ' ') + ' 1>"' + $out + '" 2>"' + $err + '""'
  $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmdline; CurrentDirectory = $wd }
  if ($r.ReturnValue -ne 0) { throw "Could not start $name (WMI code $($r.ReturnValue))" }
  $p = [pscustomobject]@{ Id = [int]$r.ProcessId }
  Set-Content -Path (Join-Path $run "$name.pid") -Value $p.Id
  Write-Host "[$name] started (pid $($p.Id)) on port $port"
}
function Wait-Http($url, $secs) {
  $end = (Get-Date).AddSeconds($secs)
  while ((Get-Date) -lt $end) { try { $r = Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 3; if ($r.StatusCode -eq 200) { return $true } } catch { }; Start-Sleep -Milliseconds 700 }
  return $false
}
Start-Svc 'backend' 8103 $py @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8103','--app-dir',('"' + (Join-Path $root 'backend') + '"')) $root
Start-Svc 'frontend' 3103 'node' @("`"$vite`"",'preview','--port','3103','--strictPort','--host','127.0.0.1') (Join-Path $root 'frontend')
if ($NoWait) { Write-Host 'nowait: not waiting for health checks.'; exit 0 }
Write-Host 'Waiting for the API (first start loads the embedding model; can take ~30-60 s)...'
if (-not (Wait-Http 'http://127.0.0.1:8103/api/health' 240)) { Write-Host 'ERROR: API did not become healthy in time. See .run\backend.err.log'; Get-Content (Join-Path $run 'backend.err.log') -Tail 15 -ErrorAction SilentlyContinue; exit 1 }
if (-not (Wait-Http 'http://127.0.0.1:3103/' 60)) { Write-Host 'ERROR: UI server did not start. See .run\frontend.err.log'; exit 1 }
Write-Host 'Both services are healthy.'
if (-not $NoBrowser) { Start-Process 'http://localhost:3103' }
exit 0
