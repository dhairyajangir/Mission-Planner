using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

public static class CompareRows
{
    [STAThread]
    public static void Main(string[] args)
    {
        string portable = Path.GetFullPath(args[0]);
        Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        AppDomain.CurrentDomain.AssemblyResolve += (sender, e) => {
            string dll = Path.Combine(portable, new AssemblyName(e.Name).Name + ".dll");
            return File.Exists(dll) ? Assembly.LoadFrom(dll) : null;
        };
        var utilities = Assembly.LoadFrom(Path.Combine(portable, "MissionPlanner.Utilities.dll"));
        var read = utilities.GetType("MissionPlanner.Utilities.ParamFile", true).GetMethod("loadParamFile");
        var candidate = (Dictionary<string, double>)read.Invoke(null, new object[] {args[1]});
        var current = candidate.ToDictionary(entry => entry.Key, entry => (double)(float)entry.Value);
        if (args[2] == "controls")
        {
            candidate = new Dictionary<string, double> {
                {"SAME", 1}, {"ROUND", 0.1}, {"CHANGE", 3}, {"FILE_ONLY", 2}
            };
            current = new Dictionary<string, double> {
                {"SAME", 1}, {"ROUND", (double)(float)0.1}, {"CHANGE", 1}, {"CURRENT_ONLY", 7}
            };
        }
        var mp = Assembly.LoadFrom(Path.Combine(portable, "MissionPlanner.exe"));
        var formType = mp.GetType("MissionPlanner.Controls.ParamCompare", true);
        using (var form = (Form)Activator.CreateInstance(formType, new object[] {null, current, candidate}))
        {
            var grid = (DataGridView)form.Controls["Params"];
            foreach (DataGridViewRow row in grid.Rows)
                Console.WriteLine("ROW\t{0}\t{1}\t{2}\t{3}", row.Cells["Command"].Value,
                    row.Cells["Value"].Value, row.Cells["newvalue"].Value, row.Cells["Use"].Value);
            Console.WriteLine("COUNT\t{0}\t{1}\t{2}", current.Count, candidate.Count, grid.Rows.Count);
        }
        foreach (var assembly in AppDomain.CurrentDomain.GetAssemblies().Where(a => !a.IsDynamic))
            if (string.Equals(Path.GetDirectoryName(assembly.Location), portable, StringComparison.OrdinalIgnoreCase))
                Console.WriteLine("MODULE\t{0}", Path.GetFileName(assembly.Location));
    }
}
