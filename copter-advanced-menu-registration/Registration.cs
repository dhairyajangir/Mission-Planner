using System;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

public class Registration
{
    static MethodDefinition Method(TypeDefinition t,string name) { return t.Methods.Single(m=>m.Name==name); }
    static string Name(Instruction instruction) {
        var member=instruction.Operand as MemberReference;
        return member!=null ? member.Name : "";
    }
    static void Full(MethodDefinition m) {
        Console.WriteLine("METHOD "+m.FullName);
        foreach(var i in m.Body.Instructions) Console.WriteLine(i);
    }
    public static void Main(string[] args) {
        using(var app=AssemblyDefinition.ReadAssembly(args[0]))
        using(var util=AssemblyDefinition.ReadAssembly(args[1])) {
            Console.WriteLine("MVID app "+app.MainModule.Mvid+" utilities "+util.MainModule.Mvid);
            foreach(var name in new[]{"ConfigAdvanced","ConfigTerminal","ConfigREPL"}) {
                var t=app.MainModule.GetType("MissionPlanner.GCSViews.ConfigurationView."+name);
                Console.WriteLine("TYPE "+t.FullName+" : "+t.BaseType.FullName);
            }
            var setup=app.MainModule.GetType("MissionPlanner.GCSViews.InitialSetup");
            var load=Method(setup,"HardwareConfig_Load");
            var il=load.Body.Instructions;
            int last=il.IndexOf(il.Single(i=>i.OpCode==OpCodes.Ldtoken && Name(i)=="ConfigREPL"));
            while(Name(il[last])!="AddBackstageViewPage") last++;
            int first=last;
            while(Name(il[first])!="get_isAdvancedMode") first--;
            Console.WriteLine("REGISTRATION "+load.FullName);
            for(int i=first-1;i<=last+2;i++) Console.WriteLine(il[i]);
            Full(Method(setup,"get_isConnected"));
            Full(Method(setup,"AddBackstageViewPage"));
            var presets=util.MainModule.Types.Single(t=>t.Methods.Any(m=>m.Name=="Basic" && m.ReturnType.Name=="DisplayView"));
            foreach(var name in new[]{"Basic","Advanced"}) {
                var m=Method(presets,name);
                var body=m.Body.Instructions;
                Console.WriteLine("PRESET "+name);
                foreach(var i in body.Where(i=>new[]{"set_isAdvancedMode","set_displayTerminal","set_displayREPL"}.Contains(Name(i)))) {
                    Console.WriteLine(body[body.IndexOf(i)-1]);Console.WriteLine(i);
                }
            }
        }
    }
}
