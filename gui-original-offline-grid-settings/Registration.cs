using System;
using System.Linq;
using Mono.Cecil;
public class Registration {
    static void Method(TypeDefinition type,string name) {
        var method=type.Methods.Single(m=>m.Name==name);
        Console.WriteLine(method.FullName);
        foreach(var i in method.Body.Instructions) Console.WriteLine(i);
    }
    public static void Main(string[] args) {
        using(var release=AssemblyDefinition.ReadAssembly(args[0])) {
            var module=release.MainModule;
            Console.WriteLine("MVID "+module.Mvid);
            Method(module.GetType("MissionPlanner.GCSViews.FlightPlanner"),"surveyGridToolStripMenuItem_Click");
            Method(module.GetType("MissionPlanner.Grid.GridPlugin"),"but_Click");
            var dialog=module.GetType("MissionPlanner.Grid.GridUI");
            Console.WriteLine("Dialog type "+dialog.FullName+" : "+dialog.BaseType.FullName);
        }
    }
}