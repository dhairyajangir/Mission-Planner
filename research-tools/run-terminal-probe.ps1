param(
    [string]$Isolated = (Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'mission-planner-isolated'),
    [string]$Output = (Join-Path (Split-Path -Parent $PSScriptRoot) 'gui-terminal-evidence')
)
$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $Output) { throw "Evidence exists: $Output. Choose a sibling -run2-<reason> directory." }
$build = Join-Path $env:TEMP ('terminal-probe-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $build | Out-Null
$csc = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $csc /nologo /target:exe /out:"$build\PageTerminalProbe.exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll (Join-Path $PSScriptRoot 'PageTerminalProbe.cs')
if ($LASTEXITCODE -ne 0) { throw 'Compilation failed' }
& "$build\PageTerminalProbe.exe" $Isolated $Output
$code = $LASTEXITCODE
if (Test-Path -LiteralPath $Output) { Set-Content -LiteralPath (Join-Path $Output 'exit-code.txt') -Value $code -Encoding ASCII }
if ($code -ne 0) { throw "Probe failed ($code); preserve this attempt and use a new output path." }
