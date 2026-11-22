using System;
using System.Linq;
using Mono.Cecil;
class InspectRelease
{
    public static void Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "--report-references")
        {
            ReportReferences.Inspect(args[1]);
            return;
        }
        using (var app = AssemblyDefinition.ReadAssembly(args[0]))
        {
            Console.WriteLine("MVID " + app.MainModule.Mvid);
            foreach (var spec in new[] { "MissionPlanner.GCSViews.FlightData/BUT_loganalysis_Click",
                                         "MissionPlanner.Utilities.LogAnalyzer/CheckLogFile" })
            {
                var pair = spec.Split('/');
                var method = app.MainModule.GetType(pair[0]).Methods.Single(m => m.Name == pair[1]);
                Console.WriteLine(method.FullName);
                foreach (var instruction in method.Body.Instructions) Console.WriteLine(instruction);
            }
        }
    }
}
