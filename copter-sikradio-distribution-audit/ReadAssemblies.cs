using System;
using System.IO;
using System.Linq;
using Mono.Cecil;

class ReadAssemblies
{
    static void Main(string[] args)
    {
        var types = new[] {"SikRadio.Program", "SikRadio.Config", "SikRadio.Terminal", "SikRadio.Rssi",
                           "MissionPlanner.Radio.Sikradio"};
        foreach (var file in Directory.GetFiles(args[0]))
        {
            using (var module = ModuleDefinition.ReadModule(file))
            {
                var method = module.EntryPoint;
                var entry = method == null ? "" : method.DeclaringType.FullName + "::" + method.Name;
                var hits = types.Where(type => module.GetType(type) != null);
                Console.WriteLine("{0}\t{1}\t{2}\t{3}", Path.GetFileName(file),
                    module.Assembly.Name.Name, entry, String.Join("|", hits));
            }
        }
    }
}
