using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Web.Script.Serialization;

class ReadRelease
{
    static object Field(object obj, string name)
    {
        return obj.GetType().GetField(name).GetValue(obj);
    }

    static void Main(string[] args)
    {
        Type reader = Assembly.LoadFrom("MissionPlanner.exe").GetType("MissionPlanner.Utilities.LogAnalyzer", true);
        var method = reader.GetMethod("Results", new Type[] { typeof(string) });
        object analysis = method.Invoke(null, new object[] { args[0] });
        var rows = new List<object>();
        foreach (object item in (IEnumerable)Field(analysis, "results"))
            rows.Add(new { name = Field(item, "name"), status = Field(item, "status") });
        var fields = analysis.GetType().GetFields(BindingFlags.Public | BindingFlags.Instance);
        var observed = new {
            analysis_type = analysis.GetType().FullName,
            public_instance_fields = fields.Select(x => x.Name).OrderBy(x => x, StringComparer.Ordinal),
            size_lines = Field(analysis, "sizelines"),
            firmware_hash = Field(analysis, "firmwarehash"),
            rows
        };
        Console.WriteLine(new JavaScriptSerializer().Serialize(observed));
    }
}
