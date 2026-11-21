using System;
using System.Linq;
using Mono.Cecil;

class Registration
{
    static void Main(string[] args)
    {
        using (var assembly = AssemblyDefinition.ReadAssembly(args[0]))
        {
            var module = assembly.MainModule;
            Console.WriteLine("MVID " + module.Mvid);
            var type = module.GetType("MissionPlanner.GCSViews.InitialSetup");
            foreach (var method in type.Methods.Where(m => m.HasBody))
            {
                var code = method.Body.Instructions;
                for (int i = 0; i < code.Count; i++)
                {
                    if (code[i].OpCode.Name != "ldtoken")
                        continue;
                    var operand = Convert.ToString(code[i].Operand).Split('.').Last();
                    if (operand != "ConfigHWBT" && operand != "ConfigHWESP8266")
                        continue;
                    Console.WriteLine(method.FullName + " / " + operand);
                    for (int j = Math.Max(0, i - 4); j < Math.Min(code.Count, i + 22); j++)
                    {
                        Console.WriteLine(code[j]);
                        if (Convert.ToString(code[j].Operand).Contains("::AddBackstageViewPage("))
                            break;
                    }
                }
            }
        }
    }
}
