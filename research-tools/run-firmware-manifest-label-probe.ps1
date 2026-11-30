param(
    [Parameter(Mandatory=$true)][string]$Isolated,
    [Parameter(Mandatory=$true)][string]$Output
)
$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $Output) { throw "Evidence already exists at $Output" }
$directory = New-Item -ItemType Directory -Path $Output
$compiler = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$program = Join-Path $env:TEMP ('manifest-label-' + [Guid]::NewGuid().ToString('N') + '.exe')
& $compiler /nologo /target:exe /out:"$program" /r:System.Windows.Forms.dll /r:System.Drawing.dll (Join-Path $PSScriptRoot 'PageFirmwareManifestLabelProbe.cs')
if ($LASTEXITCODE -ne 0) { throw 'Probe compilation failed' }
$process = Start-Process -FilePath $program -ArgumentList @('"' + $Isolated + '"', '"' + $directory.FullName + '"') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $Output 'stdout.txt') -RedirectStandardError (Join-Path $Output 'stderr.txt')
$null = $process.Handle
if (!$process.WaitForExit(30000)) {
    $process.Kill()
    Set-Content -LiteralPath (Join-Path $Output 'exit-code.txt') -Value 'timeout' -Encoding ASCII
    throw 'Probe timed out'
}
$exitCode = $process.ExitCode
Set-Content -LiteralPath (Join-Path $Output 'exit-code.txt') -Value $exitCode -Encoding ASCII
Get-Content -LiteralPath (Join-Path $Output 'stdout.txt')
if ($null -eq $exitCode -or $exitCode -ne 0) { throw "Probe failed. See $Output" }
