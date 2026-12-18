# Stops ONLY CineMind processes: recorded PIDs plus any listener on our ports whose command line lives in this project folder.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$run = Join-Path $root '.run'
foreach ($name in 'backend','frontend') {
  $f = Join-Path $run "$name.pid"
  if (Test-Path $f) {
    $id = (Get-Content $f -Raw).Trim()
    if ($id -match '^\d+$') { Write-Host "Stopping $name (pid $id)..."; & taskkill /PID $id /T /F 2>&1 | Out-Null }
    Remove-Item $f -Force -ErrorAction SilentlyContinue
  } else { Write-Host "${name}: no recorded process." }
}
foreach ($port in 8103, 3103) {
  Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
    $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($_.OwningProcess)" -ErrorAction SilentlyContinue
    if ($p -and $p.CommandLine -and $p.CommandLine.ToLower().Contains($root.ToLower())) {
      Write-Host "Stopping leftover CineMind listener on port $port (pid $($p.ProcessId))..."; & taskkill /PID $p.ProcessId /T /F 2>&1 | Out-Null
    }
  }
}