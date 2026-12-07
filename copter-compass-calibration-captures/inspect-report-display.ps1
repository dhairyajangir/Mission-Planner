# Inspect the shipped compass page without loading Mission Planner or opening a vehicle connection.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$exe = Join-Path $root 'mission-planner-portable/MissionPlanner.exe'
$mav = Join-Path $root 'mission-planner-portable/MAVLink.dll'
if ((Get-FileHash $exe).Hash -ne 'A49E30E2CD635836CD737F112F419DA2D3C46C59716EE08122E2986013B79F2A' -or
    (Get-FileHash $mav).Hash -ne '122552511CFCA19931F64CCBC148499D7073C295FF3480637132AB664A8969D6') {
    throw 'Unexpected release binary'
}
$null = [Reflection.Assembly]::LoadFrom((Join-Path $root 'research-tools/Mono.Cecil.dll'))
$module = [Mono.Cecil.ModuleDefinition]::ReadModule($exe)
$messages = [Mono.Cecil.ModuleDefinition]::ReadModule($mav)
try {
    $enum = $messages.GetType('MAVLink/MAG_CAL_STATUS')
    $members = @($enum.Fields | Where-Object HasConstant)
    if (($members.Constant -join ',') -ne '0,1,2,3,4,5,6,7' -or $members[4].Name -ne 'MAG_CAL_SUCCESS') {
        throw 'Unexpected release calibration status enum'
    }
    $page = $module.GetType('MissionPlanner.GCSViews.ConfigurationView.ConfigHWCompass2')
    $timer = $page.Methods | Where-Object Name -eq 'timer1_Tick'
    $ops = @($timer.Body.Instructions)
    $code = ($ops | ForEach-Object ToString) -join [Environment]::NewLine
    # The offsets distinguish the report loop from the earlier progress loop.
    foreach ($fragment in @(
        'IL_01ca: ldfld System.Byte MAVLink/mavlink_mag_cal_report_t::compass_id',
        'IL_01cf: brtrue.s IL_01df',
        'IL_01d3: ldfld System.Single MAVLink/mavlink_mag_cal_report_t::ofs_x',
        'IL_01d8: ldc.r4 0', 'IL_01dd: beq.s IL_01ef',
        'IL_02d1: ldfld System.Byte MAVLink/mavlink_mag_cal_report_t::cal_status',
        'IL_02da: constrained. MAVLink/MAG_CAL_STATUS', 'IL_02e0: callvirt System.String System.Object::ToString()',
        'IL_0379: ldc.i4.4', 'IL_037a: pop', 'IL_037b: pop',
        'IL_037e: ldfld System.Byte MAVLink/mavlink_mag_cal_report_t::autosaved',
        'IL_0383: ldc.i4.1', 'IL_0384: bne.un.s IL_039a',
        'IL_03c0: ldloc.0', 'IL_03c1: ldloc.1', 'IL_03c2: bne.un.s IL_03f5',
        'IL_03c4: ldloc.0', 'IL_03c5: brfalse.s IL_03f5', 'IL_03ea: ldstr "Please reboot the autopilot"'
    )) {
        if (-not $code.Contains($fragment)) { throw "Missing timer instruction $fragment" }
    }
    $updates = @($ops | Where-Object { $_.Offset -ge 0x02f9 -and $_.Offset -lt 0x036d })
    foreach ($call in 'set_Value', 'get_Green', 'set_BackColor') {
        if (@($updates | Where-Object { $_.Operand.Name -eq $call }).Count -ne 3) { throw $call }
    }
    $bars = @($updates | Where-Object { $_.Operand.Name -like 'horizontalProgressBar*' })
    if (($bars.Operand.Name -join ',') -ne 'horizontalProgressBar1,horizontalProgressBar2,horizontalProgressBar3') {
        throw 'Unexpected report bars'
    }
    foreach ($bar in $bars) {
        if ($bar.Next.Operand -ne 100 -or $bar.Next.Next.Operand.Name -ne 'set_Value') { throw $bar }
    }
    Write-Output 'Release status codes 0-7; report bars set to 100 and green; reboot branch uses the autosave count.'
} finally {
    $messages.Dispose()
    $module.Dispose()
}
