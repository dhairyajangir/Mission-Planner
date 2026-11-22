using System;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

class Registrations
{
    static void Main(string[] args)
    {
        using (var file = AssemblyDefinition.ReadAssembly(args[0]))
        {
            Console.WriteLine("MissionPlanner.exe MVID " + file.MainModule.Mvid);
            foreach (var view in new[] { "InitialSetup", "SoftwareConfig" })
            {
                var type = file.MainModule.GetType("MissionPlanner.GCSViews." + view);
                var method = type.Methods.Single(m => m.Name == (view == "InitialSetup" ? "HardwareConfig_Load" : "SoftwareConfig_Load"));
                var il = method.Body.Instructions;
                for (int i = 0; i < il.Count; i++)
                {
                    var entry = il[i].Operand as TypeReference;
                    if (il[i].OpCode != OpCodes.Ldtoken || entry == null || !args.Skip(1).Contains(entry.Name))
                        continue;
                    Console.WriteLine("PAGE {0} {1} IL_{2:x4}", entry.Name, method.FullName, il[i].Offset);
                    int end = i;
                    while (end < il.Count && !(il[end].Operand is MethodReference && ((MethodReference)il[end].Operand).Name == "AddBackstageViewPage"))
                        end++;
                    if (end == il.Count) throw new Exception("Missing page registration");
                    for (int j = Math.Max(i-15,0); j <= end; j++) Console.WriteLine(il[j]);
                }
            }
        }
    }
}
