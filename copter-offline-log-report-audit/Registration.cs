using System;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

class Registration
{
    static string Key(Instruction i) {
        var method=i.Operand as MethodReference;
        return method!=null ? method.DeclaringType.FullName+"::"+method.Name : "";
    }
    static void Main(string[] args) {
        using(var release=AssemblyDefinition.ReadAssembly(args[0])) {
            var m=release.MainModule;
            Console.WriteLine("MVID "+m.Mvid);
            var handler=m.GetType("MissionPlanner.GCSViews.FlightData").Methods.Single(x=>x.Name=="BUT_loganalysis_Click");
            Console.WriteLine(handler.FullName);
            foreach(var i in handler.Body.Instructions) {
                var k=Key(i);
                if(i.OpCode==OpCodes.Ldstr || new[]{"::CheckLogFile","::Results","::Exists","::Show","::ApplyThemeTo","Controls.LogAnalyzer::.ctor"}.Any(s=>k.Contains(s))) Console.WriteLine(i);
            }
            var helper=m.GetType("MissionPlanner.Utilities.LogAnalyzer").Methods.Single(x=>x.Name=="CheckLogFile");
            Console.WriteLine(helper.FullName);
            foreach(var i in helper.Body.Instructions) Console.WriteLine(i);
        }
    }
}