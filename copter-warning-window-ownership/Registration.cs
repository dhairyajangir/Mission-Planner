using System;
using System.Linq;
using Mono.Cecil;

public class Registration
{
    static void Handler(TypeDefinition owner, string eventMethod)
    {
        var setup = owner.Methods.Single(m => m.Name == "InitializeComponent");
        var il = setup.Body.Instructions;
        var pointer = il.Single(i => i.OpCode.Name == "ldftn" && ((MethodReference)i.Operand).Name == eventMethod);
        var at = il.IndexOf(pointer);
        Console.WriteLine(setup.FullName);
        for (int i = at - 2; i <= at + 2; i++)
            Console.WriteLine(il[i]);
        var handler = owner.Methods.Single(m => m.Name == eventMethod);
        Console.WriteLine(handler.FullName);
        foreach (var instruction in handler.Body.Instructions)
            Console.WriteLine(instruction);
    }

    public static void Main(string[] args)
    {
        using (var assembly = AssemblyDefinition.ReadAssembly(args[0]))
        {
            var module = assembly.MainModule;
            var manager = module.GetType("MissionPlanner.Warnings.WarningsManager");
            Console.WriteLine("MVID " + module.Mvid);
            Console.WriteLine("Owner " + manager.FullName + " : " + manager.BaseType.FullName);
            Handler(module.GetType("MissionPlanner.temp"), "button3_Click");
            Handler(module.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigAdvanced"), "but_warningmanager_Click");
            foreach (var method in manager.Methods.Where(m => m.Name == ".ctor" || m.Name == "BUT_save_Click"))
            {
                Console.WriteLine(method.FullName);
                foreach (var instruction in method.Body.Instructions)
                    Console.WriteLine(instruction);
            }
        }
    }
}
