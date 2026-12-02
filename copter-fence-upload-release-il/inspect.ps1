param(
    [Parameter(Mandatory)][string]$Archive,
    [Parameter(Mandatory)][string]$CecilPath
)
$ErrorActionPreference = 'Stop'
$null = [Reflection.Assembly]::LoadFrom((Resolve-Path -LiteralPath $CecilPath).ProviderPath)
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Read-ReleaseAssembly($zip, [string]$name, [string]$expectedHash) {
    $entries = @($zip.Entries | Where-Object FullName -ceq $name)
    if ($entries.Count -ne 1) { throw "Expected one $name archive entry" }
    $entry = $entries[0].Open()
    $buffer = [IO.MemoryStream]::new()
    try {
        $entry.CopyTo($buffer)
    } finally {
        $entry.Dispose()
    }
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $hash = [Convert]::ToHexString($sha.ComputeHash($buffer.ToArray())).ToLowerInvariant()
    } finally {
        $sha.Dispose()
    }
    if ($expectedHash -and $hash -cne $expectedHash) { throw "Unexpected $name hash $hash" }
    $buffer.Position = 0
    $parameters = [Mono.Cecil.ReaderParameters]::new()
    $parameters.InMemory = $true
    $assembly = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($buffer, $parameters)
    [pscustomobject]@{ Assembly = $assembly; Stream = $buffer; Hash = $hash; Name = $name }
}

function Show-Method($method, [string]$role) {
    if ($null -eq $method -or -not $method.HasBody) { throw "Missing $role body" }
    "METHOD $role token=$('0x{0:x8}' -f $method.MetadataToken.ToInt32()) $($method.FullName)"
    foreach ($instruction in $method.Body.Instructions) {
        $operand = $instruction.Operand
        if ($operand -is [Mono.Cecil.Cil.Instruction]) {
            $operand = 'IL_{0:x4}' -f $operand.Offset
        } elseif ($operand -is [Mono.Cecil.Cil.Instruction[]]) {
            $operand = ($operand | ForEach-Object { 'IL_{0:x4}' -f $_.Offset }) -join ', '
        }
        ("{0:x4} {1} {2}" -f $instruction.Offset, $instruction.OpCode.Name, $operand).TrimEnd()
    }
    "END $role"
}

function Show-Async($method, [string]$role) {
    $attributes = @($method.CustomAttributes | Where-Object {
        $_.AttributeType.FullName -ceq 'System.Runtime.CompilerServices.AsyncStateMachineAttribute'
    })
    if ($attributes.Count -ne 1) { throw "No unique state machine for $role" }
    $type = $attributes[0].ConstructorArguments[0].Value.Resolve()
    $move = $type.Methods | Where-Object Name -ceq 'MoveNext'
    Show-Method $method "$role.entry"
    Show-Method $move "$role.body"
}

$archiveHash = (Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash.ToLowerInvariant()
if ($archiveHash -cne 'ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9') {
    throw "Unexpected Mission Planner archive hash $archiveHash"
}
"ARCHIVE $archiveHash"
$zip = [IO.Compression.ZipFile]::OpenRead((Resolve-Path -LiteralPath $Archive).ProviderPath)
$releases = [Collections.Generic.List[object]]::new()
try {
    $ap = Read-ReleaseAssembly $zip 'MissionPlanner.ArduPilot.dll' '107fa88e20dbf4c6b2e23f4a71d79030867b61cfe7b596cbc9f63b7f86187c8c'
    $releases.Add($ap)
    $mav = Read-ReleaseAssembly $zip 'MAVLink.dll' ''
    $releases.Add($mav)
    foreach ($entry in $releases) {
        "ASSEMBLY $($entry.Name) $($entry.Hash) mvid=$($entry.Assembly.MainModule.Mvid)"
    }
    $enum = $mav.Assembly.MainModule.GetType('MAVLink').NestedTypes | Where-Object Name -ceq 'MAVLINK_MSG_ID'
    foreach ($id in 'MISSION_REQUEST','MISSION_REQUEST_INT','MISSION_ACK','MISSION_ITEM_INT','MISSION_COUNT') {
        $field = $enum.Fields | Where-Object Name -ceq $id
        if ($null -eq $field -or -not $field.HasConstant) { throw "Cannot resolve packet ID $id" }
        "PACKET $id $($field.Constant)"
    }
    $type = $ap.Assembly.MainModule.GetType('MissionPlanner.MAVLinkInterface')
    $count = $type.Methods | Where-Object Name -ceq 'setWPTotalAsync'
    $dispatch = $type.Methods | Where-Object { $_.Name -ceq 'setWPAsync' -and $_.Parameters.Count -gt 1 }
    $item = $type.Methods | Where-Object {
        $_.Name -ceq 'setWPAsync' -and $_.Parameters.Count -eq 1 -and
        $_.Parameters[0].ParameterType.Name -ceq 'mavlink_mission_item_int_t'
    }
    $upload = $ap.Assembly.MainModule.GetType('MissionPlanner.ArduPilot.mav_mission').Methods |
        Where-Object Name -ceq 'upload'
    Show-Async $upload 'upload'
    Show-Async $count 'count'
    Show-Async $dispatch 'dispatch'
    Show-Async $item 'integer-item'
} finally {
    foreach ($entry in $releases) {
        $entry.Assembly.Dispose()
        $entry.Stream.Dispose()
    }
    $zip.Dispose()
}
