# Read release metadata without loading Mission Planner or constructing its controls.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$exe = Join-Path $root 'mission-planner-portable/MissionPlanner.exe'
if ((Get-FileHash -LiteralPath $exe).Hash -ne 'A49E30E2CD635836CD737F112F419DA2D3C46C59716EE08122E2986013B79F2A') {
    throw 'Unexpected Mission Planner binary'
}
$null = [Reflection.Assembly]::LoadFrom((Join-Path $root 'research-tools/Mono.Cecil.dll'))
$module = [Mono.Cecil.ModuleDefinition]::ReadModule($exe)
try {
    $page = $module.GetType('MissionPlanner.GCSViews.ConfigurationView.ConfigFlightModes')
    $methods = @{}
    foreach ($method in $page.Methods) {
        if ($method.HasBody) { $methods[$method.Name] = $method.Body.Instructions }
    }
    $selection = $methods['flightmode_SelectedIndexChanged']
    $updates = @($selection | Where-Object { $_.Operand.Name -eq 'findandenableordisable' })
    if ($updates.Count -ne 4) { throw 'Unexpected selector callback' }
    $changes = @($methods['findandenableordisable'] | Where-Object { $_.Operand.Name -eq 'set_Enabled' })
    if ($changes.Count -ne 1) { throw 'Unexpected checkbox helper' }
    foreach ($name in 'flightmode_SelectedIndexChanged', 'findandenableordisable') {
        $writes = @($methods[$name] | Where-Object { $_.Operand.Name -in 'set_Text','setParam','BUT_SaveModes_Click' })
        if ($writes.Count) { throw "Unexpected direct write in $name" }
    }
    $bindings = @($methods['InitializeComponent'] | Where-Object {
        $_.OpCode.Code -eq 'Ldftn' -and $_.Operand.Name -eq 'flightmode_SelectedIndexChanged'
    })
    if ($bindings.Count -ne 6) { throw 'Unexpected slot selection bindings' }
    $tail = @($methods['BUT_SaveModes_Click'] | Select-Object -Last 4)
    if ($tail[0].Operand.Name -ne 'BUT_SaveModes' -or $tail[1].Operand -ne 'Complete' -or
        $tail[2].Operand.FullName -ne 'System.Void System.Windows.Forms.Control::set_Text(System.String)' -or
        $tail[3].OpCode.Code -ne 'Ret') { throw 'Unexpected save caption path' }
    $save = $page.Methods | Where-Object Name -eq 'BUT_SaveModes_Click'
    $handler = @($save.Body.ExceptionHandlers | Where-Object HandlerType -eq 'Catch')
    $captionStart = $tail[0].Previous
    if ($handler.Count -ne 1 -or $handler[0].HandlerEnd -ne $captionStart -or
        $captionStart.Previous.Operand -ne $captionStart) { throw 'Unexpected exit from the error handler' }
    Write-Output 'Six selectors refer to the selection callback. The save handler ends by setting the button text to Complete.'
} finally {
    $module.Dispose()
}
