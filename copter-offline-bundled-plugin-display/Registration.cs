using System;
using System.Linq;
using Mono.Cecil;

class Registration
{
    static void Main(string[] args)
    {
        using (var binary = AssemblyDefinition.ReadAssembly(args[0]))
        {
            var module = binary.MainModule;
            Console.WriteLine("MVID " + module.Mvid);
            var host = module.GetType("MissionPlanner.Plugin.PluginHost");
            var getter = host.Methods.Single(m => m.Name == "get_FDMenuHud");
            Console.WriteLine(getter.FullName);
            foreach (var instruction in getter.Body.Instructions)
                Console.WriteLine(instruction);
            var loader = module.GetType("MissionPlanner.Plugin.PluginLoader");
            var methods = loader.Methods.Concat(loader.NestedTypes.SelectMany(t => t.Methods));
            foreach (var method in methods.Where(m => m.HasBody))
            {
                var selected = method.Body.Instructions.Where(i => {
                    var call = i.Operand as MethodReference;
                    return call != null && (call.DeclaringType.FullName == "MissionPlanner.Plugin.Plugin" &&
                        (call.Name == "Init" || call.Name == "Loaded") || call.DeclaringType.Name == "CodeGenRoslyn" && call.Name == "BuildCode");
                }).ToList();
                if (selected.Count == 0) continue;
                Console.WriteLine(method.FullName);
                foreach (var instruction in selected) Console.WriteLine(instruction);
            }
        }
    }
}
