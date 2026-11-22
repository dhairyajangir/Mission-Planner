# Read assembly metadata. No target assembly is loaded into the CLR.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$null = [Reflection.Assembly]::LoadFrom((Join-Path $root "research-tools/Mono.Cecil.dll"))

function Show-Method($method, $pattern) {
    if ($null -eq $method) { throw "Missing release method" }
    "METHOD $($method.FullName)"
    foreach ($instruction in $method.Body.Instructions) {
        $operand = [string]$instruction.Operand
        $opcode = [string]$instruction.OpCode.Name
        if ("$opcode $operand" -match $pattern) {
            if ($instruction.Operand -is [Mono.Cecil.Cil.Instruction]) {
                $operand = "IL_{0:x4}" -f $instruction.Operand.Offset
            }
            ("{0:x4} {1} {2}" -f $instruction.Offset,$opcode,$operand).TrimEnd()
        }
    }
}

foreach ($name in @("MissionPlanner.Comms.dll", "MissionPlanner.Utilities.dll")) {
    $path = Join-Path $root "mission-planner-portable/$name"
    "ASSEMBLY $name $((Get-FileHash $path -Algorithm SHA256).Hash.ToLowerInvariant())"
    $assembly = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($path)
    try {
        if ($name -eq "MissionPlanner.Comms.dll") {
            $type = $assembly.MainModule.GetType("MissionPlanner.Comms.TcpSerial")
            $field = $type.Fields | Where-Object Name -eq "autoReconnect"
            "FIELD $($field.FullName) literal=$($field.IsLiteral) constant=$($field.HasConstant)"
            foreach ($methodName in @(".ctor","get_IsOpen","doAutoReconnect","VerifyConnected")) {
                $method = $type.Methods | Where-Object Name -eq $methodName
                Show-Method $method 'stfld|ldfld|brtrue|brfalse|ble|ldc\.i4\.3|get_Connected|doAutoReconnect|Get_IsOpen|ldstr (?:tcp reconnect|doAutoReconnect|The socket/serialproxy)|TcpClient::Connect|^sub |^throw '
            }
            foreach ($method in $type.Methods) {
                if ($method.HasBody -and ($method.Body.Instructions | Where-Object {
                    $_.OpCode.Name -eq "call" -and ([string]$_.Operand).EndsWith("TcpSerial::VerifyConnected()")
                })) { "VERIFY_CALLER $($method.FullName)" }
            }
        } else {
            $type = $assembly.MainModule.GetType("MissionPlanner.Utilities.AutoConnect")
            $nested = $type.NestedTypes | Where-Object Name -eq "<>c__DisplayClass4_0"
            $method = $nested.Methods | Where-Object Name -eq "<ProcessEntry>b__0"
            Show-Method $method 'TcpSerial::|ReadPacket|::msgid|NewMavlinkConnection|::BeginInvoke|brtrue|brfalse'
        }
    } finally { $assembly.Dispose() }
}
