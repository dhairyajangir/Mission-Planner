using System;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

class Registration
{
    static void Main(string[] args)
    {
        using (var module = ModuleDefinition.ReadModule(args[0]))
        {
            Console.WriteLine("MVID " + module.Mvid);
            var host = module.GetType("MissionPlanner.Utilities.Update");
            foreach (var name in new[] {"DoUpdate", "updateCheckMain"})
            {
                var method = host.Methods.Single(m => m.Name == name);
                Console.WriteLine(method.FullName);
                foreach (var instruction in method.Body.Instructions)
                {
                    var operand = instruction.Operand as MethodReference;
                    var literal = instruction.Operand as string;
                    if (literal == "Check for Updates" || literal == "Starting Updater" || literal == "Updater.exe" ||
                        (operand != null && (
                            (instruction.OpCode == OpCodes.Newobj && operand.DeclaringType.Name == "ProgressReporterDialogue") ||
                            operand.Name == "RunBackgroundOperationAsync" ||
                            (operand.Name == "Start" && operand.DeclaringType.FullName == "System.Diagnostics.Process"))))
                        Console.WriteLine(instruction);
                }
            }
        }
    }
}
