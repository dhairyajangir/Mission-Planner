using System;
using System.Linq;
using Mono.Cecil;

class PlaybackIL
{
    public static void Main(string[] args)
    {
        using (var assembly = AssemblyDefinition.ReadAssembly(args[0]))
        {
            Console.WriteLine(assembly.Name.Name + " MVID " + assembly.MainModule.Mvid);
            foreach (var spec in args.Skip(1))
            {
                var parts = spec.Split('/');
                var type = assembly.MainModule.GetType(parts[0]);
                var method = type.Methods.Single(m => m.Name == parts[1]);
                Console.WriteLine("METHOD " + method.FullName);
                foreach (var ins in method.Body.Instructions) Console.WriteLine(ins);
            }
        }
    }
}
