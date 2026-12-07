# Compare decoded release and fixture metadata without executing either assembly.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$null = [Reflection.Assembly]::LoadFrom((Join-Path $PSScriptRoot 'Mono.Cecil.dll'))

function Read-MethodBody($method) {
    $body = $method.Body
    "InitLocals=$($body.InitLocals);MaxStack=$($body.MaxStackSize)"
    foreach ($local in $body.Variables) { "local $($local.Index) $($local.VariableType.FullName)" }
    foreach ($handler in $body.ExceptionHandlers) {
        "handler $($handler.HandlerType) $($handler.CatchType.FullName) $($handler.TryStart.Offset) $($handler.TryEnd.Offset) $($handler.HandlerStart.Offset) $($handler.HandlerEnd.Offset) $($handler.FilterStart.Offset)"
    }
    foreach ($instruction in $body.Instructions) {
        if ($instruction.Operand -is [Mono.Cecil.Cil.Instruction[]]) {
            "switch $($instruction.Offset) $($instruction.Operand.Offset -join ',')"
        } else {
            $instruction.ToString()
        }
    }
}

function Get-TypeBodies($type, $bodies) {
    foreach ($method in $type.Methods) {
        if ($method.HasBody) { $bodies.Add($method.FullName, ((Read-MethodBody $method) -join "`n")) }
    }
    foreach ($nested in $type.NestedTypes) { Get-TypeBodies $nested $bodies }
}

function Get-Evidence($path) {
    $module = [Mono.Cecil.ModuleDefinition]::ReadModule($path)
    try {
        $types = @{}
        foreach ($name in 'MissionPlanner.Utilities.TerrainFollow', 'MissionPlanner.Utilities.srtm') {
            $methods = @{}
            Get-TypeBodies ($module.GetType($name)) $methods
            $types[$name] = $methods
        }
        $settings = $module.GetType('MissionPlanner.Utilities.Settings')
        $getters = @{}
        foreach ($name in 'GetDataDirectory', 'GetUserDataDirectory') {
            $method = @($settings.Methods | Where-Object { $_.Name -ceq $name -and !$_.HasParameters })
            if ($method.Count -ne 1) { throw "Could not identify $name" }
            $getters[$name] = (Read-MethodBody $method[0]) -join "`n"
        }
        return @{ types = $types; getters = $getters }
    } finally { $module.Dispose() }
}

$release = Join-Path $root 'mission-planner-portable/MissionPlanner.Utilities.dll'
$fixture = Join-Path $root 'mission-planner-isolated/MissionPlanner.Utilities.dll'
$releaseHash = (Get-FileHash -LiteralPath $release).Hash.ToLowerInvariant()
$fixtureHash = (Get-FileHash -LiteralPath $fixture).Hash.ToLowerInvariant()
foreach ($case in 'terrain_fixture', 'terrain_fixture_stream', 'terrain_slope') {
    $report = Get-Content -Raw -LiteralPath (Join-Path $root "sitl-evidence/command-ack-$case/summary.json") | ConvertFrom-Json
    if ($releaseHash -cne $report.library_hashes.original_utilities -or $fixtureHash -cne $report.library_hashes.test_utilities) {
        throw "Assembly identity mismatch in $case"
    }
}
$original = Get-Evidence $release
$patched = Get-Evidence $fixture
foreach ($type in $original.types.Keys | Sort-Object) {
    $a = $original.types[$type]
    $b = $patched.types[$type]
    if ($a.Count -eq 0 -or $a.Count -ne $b.Count) { throw "Method inventory mismatch for $type" }
    foreach ($name in $a.Keys) {
        if (!$b.ContainsKey($name) -or $a[$name] -cne $b[$name]) { throw "Body listing differs for $name" }
    }
    Write-Output "$type -- $($a.Count) matching decoded IL listings, including nested types"
}
foreach ($name in $original.getters.Keys | Sort-Object) {
    if ($original.getters[$name] -ceq $patched.getters[$name]) { throw "Expected a changed $name body" }
    Write-Output "Settings.$name -- changed in fixture"
}
