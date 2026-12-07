# Build mp-tracker-drivers-fault.cs and run it against the data-redirected isolated Mission Planner 1.3.83 copy.
# Output: mission-planner-binary-evidence/tracker-drivers-fault/{driver-faults.csv,console.txt,stderr.txt,run-log.txt}
# No hardware, no real COM port, no network, no simulator: the drivers write to an in-memory ICommsSerial.
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$iso = Join-Path (Split-Path -Parent $repo) 'mission-planner-isolated'
$out = Join-Path $repo 'mission-planner-binary-evidence\tracker-drivers-fault'
$bin = Join-Path $env:TEMP 'mp-tracker-drivers-fault'
New-Item -ItemType Directory -Force $bin, $out | Out-Null
$fw = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319'
& "$fw\csc.exe" /nologo /target:exe /out:"$bin\mp-tracker-drivers-fault.exe" `
    /r:"$iso\MissionPlanner.Antenna.dll" /r:"$iso\MissionPlanner.Comms.dll" /r:"$iso\MissionPlanner.Utilities.dll" /r:"$iso\Interfaces.dll" /r:"$fw\netstandard.dll" `
    "$PSScriptRoot\mp-tracker-drivers-fault.cs"
if ($LASTEXITCODE -ne 0) { throw 'compile failed' }
Copy-Item "$iso\MissionPlanner.exe.config" "$bin\mp-tracker-drivers-fault.exe.config" -Force   # the application's own binding redirects
$p = Start-Process -FilePath "$bin\mp-tracker-drivers-fault.exe" -ArgumentList ('"' + $iso + '"'), ('"' + $out + '"') -NoNewWindow -PassThru `
    -RedirectStandardOutput "$out\console.txt" -RedirectStandardError "$out\stderr.txt"
$null = $p.Handle   # makes ExitCode available after WaitForExit
if (-not $p.WaitForExit(120000)) { $p.Kill(); Add-Content "$out\console.txt" 'HARNESS: killed after 120 s' }
$hashes = Get-ChildItem $iso -Filter 'MissionPlanner.*.dll' | Where-Object { $_.Name -match '^MissionPlanner\.(Antenna|Comms|Utilities)\.dll$' } |
    ForEach-Object { '{0} sha256={1}' -f $_.Name, (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower() }
(@("exit=$($p.ExitCode)") + $hashes) -join "`n" | Set-Content -NoNewline (Join-Path $out 'run-log.txt') -Encoding ascii
Get-Content (Join-Path $out 'run-log.txt')
