# Build mp-lift-probe.cs and run its subcommands against the data-redirected isolated Mission Planner 1.3.83 copy.
# Output: mission-planner-binary-evidence/lift-l3/<subcommand>/{console.txt,result.txt,http-requests.log,...}
# No vehicle, no simulator, no hardware. All HTTP(S) is forced through the harness's local refusing proxy.
param([string[]]$Only)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$project = Split-Path -Parent $repo
$iso = Join-Path $project 'mission-planner-isolated'
$ev = Join-Path $repo 'mission-planner-binary-evidence\lift-l3'
$fx = Join-Path $ev 'fixtures'
$bin = Join-Path $env:TEMP 'mp-lift'
New-Item -ItemType Directory -Force $bin, $ev | Out-Null
& python (Join-Path $PSScriptRoot 'mp-lift-make-fixtures.py') | Set-Content (Join-Path $ev 'fixtures-list.txt')
$csc = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $csc /nologo /target:exe /out:"$bin\mp-lift-probe.exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:"$iso\Interfaces.dll" /r:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\netstandard.dll "$PSScriptRoot\mp-lift-probe.cs"
if ($LASTEXITCODE -ne 0) { throw 'compile failed' }
Copy-Item "$iso\MissionPlanner.exe.config" "$bin\mp-lift-probe.exe.config" -Force   # the application's own binding redirects
$runs = [ordered]@{
    env = $null; manifest = 'manifest'; fwlist = 'fwlist'; dronecan = $null; nofly = 'nofly'; script = 'script'
    utilities = 'utilities'; plugins = 'plugins'; terminal = $null; sitl = 'sitl'; construct = 'screens.txt'; motorlayout = 'x'
}
foreach ($k in $runs.Keys) {
    if ($Only -and $Only -notcontains $k) { continue }
    $out = Join-Path $ev $k
    if (Test-Path $out) { Remove-Item -Recurse -Force $out }
    New-Item -ItemType Directory -Force $out | Out-Null
    $a = @($iso, $out, $k); if ($runs[$k]) { $a += (Join-Path $fx $runs[$k]) }
    if ($k -eq 'construct') {
        # every screen in coverage/page-catalogue.csv plus SITL, constructed headlessly (no Show, no Activate)
        $list = Join-Path $out 'screens.txt'
        ((Import-Csv (Join-Path $repo 'coverage\page-catalogue.csv')).page | ForEach-Object { $_.Split('.')[-1] }) + 'SITL' | Set-Content $list -Encoding ascii
        $a = @($iso, $out, $k, $list)
    }
    if ($k -eq 'motorlayout') { $a = @($iso, $out, $k, (Join-Path $repo 'sitl-evidence\motor-layout-compare\layout-vs-source.csv')) }
    $p = Start-Process -FilePath "$bin\mp-lift-probe.exe" -ArgumentList ($a | ForEach-Object { '"' + $_ + '"' }) -NoNewWindow -PassThru `
        -RedirectStandardOutput "$out\console.txt" -RedirectStandardError "$out\stderr.txt"
    if (-not $p.WaitForExit(240000)) { $p.Kill(); Add-Content "$out\console.txt" 'HARNESS: killed after 240 s' }
    "$k exit=$($p.ExitCode)" | Tee-Object -Append -FilePath (Join-Path $ev 'run-log.txt')
}
