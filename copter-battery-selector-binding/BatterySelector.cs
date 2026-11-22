using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Linq.Expressions;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

public static class BatterySelector
{
    public static readonly List<string> Boxes = new List<string>();

    public static void RecordBox(string text, string title)
    {
        Boxes.Add(title + "|" + text);
    }

    static void HookBox(Assembly utilities)
    {
        var evt = utilities.GetType("System.CustomMessageBox").GetEvent("ShowEvent");
        var invoke = evt.EventHandlerType.GetMethod("Invoke");
        var args = invoke.GetParameters().Select(p => Expression.Parameter(p.ParameterType, p.Name)).ToArray();
        var log = Expression.Call(typeof(BatterySelector).GetMethod("RecordBox"), args[0], args[1]);
        var response = Expression.Constant(Enum.Parse(invoke.ReturnType, "OK"), invoke.ReturnType);
        evt.AddEventHandler(null, Expression.Lambda(evt.EventHandlerType, Expression.Block(log, response), args).Compile());
    }

    [STAThread]
    public static int Main(string[] args)
    {
        try { Observe(args); return 0; }
        catch(Exception error) { Console.Error.WriteLine(error); return 1; }
    }

    static void Observe(string[] args)
    {
        Thread.CurrentThread.CurrentCulture = Thread.CurrentThread.CurrentUICulture = CultureInfo.GetCultureInfo("en-US");
        var util = Assembly.LoadFrom("MissionPlanner.Utilities.dll");
        var settings = util.GetType("MissionPlanner.Utilities.Settings");
        var profile = Path.GetFullPath("profile");
        Directory.CreateDirectory(Path.Combine(profile,"Mission Planner"));
        settings.GetField("CustomUserDataDirectory").SetValue(null, profile);
        HookBox(util);
        var appender = new log4net.Appender.MemoryAppender();
        log4net.Config.BasicConfigurator.Configure(appender);
        var app = Assembly.LoadFrom("MissionPlanner.exe");
        dynamic port = app.GetType("MissionPlanner.MainV2").GetProperty("comPort").GetValue(null,null);
        var transport = new MemorySerial(new byte[0]);

        port.BaseStream = transport;
        port.sysidcurrent = 1;
        port.compidcurrent = 1;
        dynamic mav = port.MAV;
        dynamic state = mav.cs;
        var firmware = ((Type)state.GetType()).GetField("firmware");
        firmware.SetValue(state, Enum.Parse(firmware.FieldType,"ArduCopter2"));
        var parameter = Assembly.LoadFrom("MAVLink.dll").GetType("MAVLink+MAVLinkParam",true);
        var ctor = parameter.GetConstructors().Single(c=>c.GetParameters().Length==4 && c.GetParameters()[1].ParameterType==typeof(double));
        var real32 = Enum.Parse(ctor.GetParameters()[2].ParameterType,"REAL32");
        // Supply only the release XML Values entry the page needs. A cache hit avoids the
        // pdef repository's network refresh entirely.
        var repo = util.GetType("MissionPlanner.Utilities.ParameterMetaDataRepository");
        var cache = repo.GetField("_cache", BindingFlags.NonPublic | BindingFlags.Static).GetValue(null);
        var entry = cache.GetType().GetMethod("CreateEntry").Invoke(cache,new object[]{"BATT_MONITORValuesArduCopter2"});
        entry.GetType().GetProperty("Value").SetValue(entry, File.ReadAllText("values.txt"),null);
        ((IDisposable)entry).Dispose();

        Action<string,double> add = (key,val) => {
            mav.param.Add((dynamic)ctor.Invoke(new object[] {key,val,real32,null}));
            mav.param_types.TryAdd(key,(dynamic)real32);
        };
        add("BATT_VOLT_MULT",2);
        add("BATT_AMP_PERVLT",3);
        var type = app.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigBatteryMonitoring");
        using(var page = (Control)Activator.CreateInstance(type))
        {
            page.BindingContext = new BindingContext();
            page.CreateControl();
            var combo = (ComboBox)type.GetField("CMB_batmontype",BindingFlags.Instance | BindingFlags.NonPublic).GetValue(page);
            foreach(string step in args)
            {
                if(step=="present") add("BATT_MONITOR",4);
                else if(mav.param.ContainsKey("BATT_MONITOR")) mav.param.Remove(mav.param["BATT_MONITOR"]);
                int priorWrites = transport.WriteCalls;
                Boxes.Clear();
                appender.Clear();
                type.GetMethod("Activate").Invoke(page,null);
                var requested = appender.GetEvents().Select(e => e.RenderedMessage)
                    .Where(m => m.StartsWith("setParam ") || m.StartsWith("Param not found")).ToArray();
                Console.WriteLine("OBS\t{0}\t{1}\t{2}\t{3}\t{4}\t{5}\t{6}\t{7}\t{8}\t{9}\t{10}\t{11}\t{12}\t{13}",
                    step,transport.IsOpen,page.Enabled,combo.Enabled,combo.Visible,combo.Name,
                    combo.Items.Count,combo.SelectedIndex,combo.SelectedValue,combo.Text,
                    transport.WriteCalls-priorWrites,String.Join(";",Boxes),mav.param.ContainsKey("BATT_MONITOR"),String.Join("|", requested));
                type.GetMethod("Deactivate").Invoke(page,null);
            }
        }
    }
}
