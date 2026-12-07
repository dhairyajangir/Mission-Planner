using System;
using System.Collections;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

class AnnotationProbe
{
    const BindingFlags member = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;

    [STAThread]
    static void Main(string[] args)
    {
        string release = args[0];
        AppDomain.CurrentDomain.AssemblyResolve += (s, e) => {
            var path = Path.Combine(release, new AssemblyName(e.Name).Name + ".dll");
            return File.Exists(path) ? Assembly.LoadFrom(path) : null;
        };
        var utilities = Assembly.LoadFrom(Path.Combine(release, "MissionPlanner.Utilities.dll"));
        utilities.GetType("MissionPlanner.Utilities.Settings").GetField("CustomUserDataDirectory").SetValue(null, args[2]);
        utilities.GetType("MissionPlanner.Utilities.Tracking").GetField("OptOut").SetValue(null, true);
        var maps = Assembly.LoadFrom(Path.Combine(release, "GMap.NET.Core.dll")).GetType("GMap.NET.GMaps");
        var manager = maps.GetProperty("Instance", BindingFlags.Static | BindingFlags.Public |
            BindingFlags.FlattenHierarchy).GetValue(null, null);
        var mode = maps.GetField("Mode");
        mode.SetValue(manager, Enum.Parse(mode.FieldType, "CacheOnly"));

        var app = Assembly.LoadFrom(Path.Combine(release, "MissionPlanner.exe"));
        var type = app.GetType("MissionPlanner.Log.LogBrowse", true);
        var field = type.GetField("logdata", member);
        using (var form = (Form)Activator.CreateInstance(type))
        using (var buffer = (IDisposable)Activator.CreateInstance(field.FieldType, args[1]))
        {
            field.SetValue(form, buffer);
            var formats = field.FieldType.GetProperty("dflog").GetValue(buffer, null);
            type.GetField("dflog", member).SetValue(form, formats);
            var handle = form.Handle;
            ((CheckBox)type.GetField("chk_time", member).GetValue(form)).Checked = false;
            dynamic graph = type.GetField("zg1", member).GetValue(form);
            var before = (int)graph.GraphPane.GraphObjList.Count;
            var task = (Task)type.GetMethod("DrawErrors", member).Invoke(form, null);
            var timer = Stopwatch.StartNew();
            while (!task.IsCompleted && timer.Elapsed.TotalSeconds < 30) {
                Application.DoEvents();
                Thread.Sleep(3);
            }
            if (!task.IsCompleted) throw new TimeoutException("DrawErrors");
            task.GetAwaiter().GetResult();
            Application.DoEvents();
            Console.WriteLine("COUNTS\t{0}\t{1}\t{2}", before, graph.GraphPane.GraphObjList.Count,
                ((ICollection)type.GetField("ErrorCache", member).GetValue(form)).Count);
            foreach (dynamic label in graph.GraphPane.GraphObjList)
                Console.WriteLine("LABEL\t{0}\t{1}\t{2}", label.Text, label.Location.X, label.FontSpec.Fill.Color.Name);
        }
    }
}
