using System;
using System.IO;
using System.Linq;
using Mono.Cecil;

class InspectDriverEntry
{
    static void Inspect(string name, string typeName, string methodName)
    {
        using (var mod = ModuleDefinition.ReadModule(name))
        {
            var method = mod.GetType(typeName).Methods.Single(m => m.Name == methodName);
            Console.WriteLine(Path.GetFileName(name) + " | " + method.FullName);
            foreach (var ins in method.Body.Instructions)
            {
                var called = ins.Operand as MethodReference;
                if (typeName == "MissionPlanner.temp" || (called != null &&
                    (called.DeclaringType.FullName == "System.Diagnostics.Process"
                    || called.DeclaringType.FullName == "System.Diagnostics.ProcessStartInfo"
                    || called.DeclaringType.FullName == "System.IO.Directory"
                    || called.DeclaringType.FullName.Contains("MessageBox")))
                    || ins.OpCode.Code == Mono.Cecil.Cil.Code.Ldstr &&
                       (ins.Operand.ToString().Contains("DPInst")
                        || ins.Operand.ToString().StartsWith("pnputil")))
                    Console.WriteLine("  " + ins);
            }
        }
    }

    static void Main()
    {
        Inspect("MissionPlanner.exe", "MissionPlanner.temp", "BUT_driverclean_Click");
        Inspect("MissionPlanner.Utilities.dll", "MissionPlanner.Utilities.CleanDrivers", "Clean");
        Inspect("DriverCleanup.exe", "DriverCleanup.Program", "Main");
    }
}
