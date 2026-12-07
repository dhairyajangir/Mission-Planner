# Read the two released PLAN event handlers without starting Mission Planner.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$exe = Join-Path $root 'mission-planner-portable/MissionPlanner.exe'
if ((Get-FileHash $exe).Hash -ne 'A49E30E2CD635836CD737F112F419DA2D3C46C59716EE08122E2986013B79F2A') {
    throw 'Unexpected Mission Planner executable'
}
$null = [Reflection.Assembly]::LoadFrom((Join-Path $root 'research-tools/Mono.Cecil.dll'))
$module = [Mono.Cecil.ModuleDefinition]::ReadModule($exe)
try {
    $page = $module.GetType('MissionPlanner.GCSViews.FlightPlanner')
    $methods = @{}
    foreach ($method in $page.Methods) {
        if ($method.HasBody) { $methods[$method.Name] = $method.Body.Instructions }
    }
    $bindings = @($methods['InitializeComponent'] | Where-Object { $_.OpCode.Name -eq 'ldftn' })
    foreach ($handler in 'BUT_read_Click','getRallyPointsToolStripMenuItem_Click') {
        if (@($bindings | Where-Object { $_.Operand.Name -eq $handler }).Count -ne 1) {
            throw "Unexpected binding for $handler"
        }
    }
    $menu = $methods['getRallyPointsToolStripMenuItem_Click']
    $cap = $menu | Where-Object { $_.Operand.Name -eq 'get_capabilities' }
    $mask = $cap.Next
    $compare = $mask.Next.Next.Next
    if ($mask.Operand -ne 32768 -or $mask.Next.OpCode.Name -ne 'and' -or
        $compare.Previous.OpCode.Name -ne 'ldc.i4.0' -or $compare.OpCode.Name -ne 'blt.un.s') {
        throw 'Unexpected capability comparison'
    }
    $reachable = @($menu | Where-Object { $_.Offset -gt $compare.Offset -and $_.Offset -lt $compare.Operand.Offset })
    $calls = @($reachable | Where-Object { $_.OpCode.Name -in 'call','callvirt' })
    foreach ($name in 'get_IsOpen','get_PleaseConnect','download','AwaitSync') {
        if ($name -notin $calls.Operand.Name) { throw "Missing reachable call $name" }
    }
    $await = $calls | Where-Object { $_.Operand.Name -eq 'AwaitSync' }
    $download = $await.Previous
    if ($download.Operand.Name -ne 'download' -or $download.Previous.Previous.OpCode.Name -ne 'ldc.i4.2' -or
        $await.Next.OpCode.Name -ne 'pop' -or $await.Next.Next.OpCode.Name -ne 'ret') {
        throw 'Unexpected handling of the rally menu download'
    }
    $workerBinding = @($methods['BUT_read_Click'] | Where-Object { $_.OpCode.Name -eq 'ldftn' -and $_.Operand.Name -eq 'getWPs' })
    $read = $methods['getWPs']
    $draw = @($read | Where-Object { $_.Operand.Name -eq 'WPtoScreen' })[-1]
    $result = $draw.Previous.Previous.Previous.Previous
    $transfer = @($read | Where-Object { $_.Operand.Name -eq 'download' })
    if ($workerBinding.Count -ne 1 -or $transfer.Count -ne 1 -or
        $result.Operand.Name -ne 'GetResult' -or $transfer[0].Offset -ge $result.Offset -or
        $result.Next.OpCode.Name -ne 'stloc.1' -or $draw.Previous.OpCode.Name -ne 'ldloc.1') {
        throw 'Unexpected read-worker display path'
    }
    Write-Output 'Read passes the downloaded list to WPtoScreen. Rally Points > Download awaits a type-2 list and discards the return value in that handler.'
} finally {
    $module.Dispose()
}
