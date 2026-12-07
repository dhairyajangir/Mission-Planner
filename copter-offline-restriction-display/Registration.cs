using System;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

class Registration
{
    static void Main(string[] args)
    {
        using(var binary = AssemblyDefinition.ReadAssembly(args[0]))
        {
            var module = binary.MainModule;
            Console.WriteLine("MVID " + module.Mvid);
            var types = new[]{"MissionPlanner.MainV2", "MissionPlanner.GCSViews.FlightData", "MissionPlanner.NoFly.NoFly"};
            var relevant = new[]{"::BGNoFly(", "NoFly::Scan(", "NoFly::LoadNoFly(", "NoFly::processKML(",
                "NoFly::parser_ElementAdded(", "::add_NoFlyEvent(", "::NoFly_NoFlyEvent(", "NoFly_NoFlyEvent>",
                "::get_NoFlyZones(", "NoFlyEventArgs::.ctor(", "::get_Overlays(", "::get_Polygons(",
                "System.IO.Directory::GetFiles(", "System.IO.Directory::Exists(", "::ExtractAll(", "::ParseString(",
                "::get_Purple(", "::get_Blue(", "::get_NoFlyZones(", "GMapPolygon::.ctor(", "GMapOverlay>::Add(",
                "GMapPolygon>::Add(", "MissionPlanner.Utilities.nfz.EU::LoadNFZ(", "MissionPlanner.Utilities.nfz.HK::LoadNFZ("};
            foreach(var name in types)
            {
                var type = module.GetType(name);
                var methods = type.Methods.Concat(type.NestedTypes.SelectMany(n=>n.Methods));
                foreach(var method in methods.Where(m=>m.HasBody))
                {
                    var rows = method.Body.Instructions.Where(i=>{
                        var reference = i.Operand as MethodReference;
                        if(reference != null) return relevant.Any(s=>reference.FullName.Contains(s));
                        return i.OpCode==OpCodes.Ldstr && Equals(i.Operand,"*.kmz");
                    }).ToList();
                    if(rows.Count == 0) continue;
                    bool selected = name.EndsWith("NoFly") || method.Name.Contains("NoFly") || method.Name=="FlightData_Load" ||
                        rows.Any(i=>i.ToString().Contains("::BGNoFly("));
                    if(!selected) continue;
                    Console.WriteLine(method.FullName);
                    foreach(var row in rows) Console.WriteLine("  " + row);
                }
            }
        }
    }
}
