using System;
using System.Collections.Generic;
using System.Collections;
using System.Text;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Linq.Expressions;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

public static class TuningBinding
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
        var log = Expression.Call(typeof(TuningBinding).GetMethod("RecordBox"), args[0], args[1]);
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
        var app = Assembly.LoadFrom("MissionPlanner.exe");
        dynamic port = app.GetType("MissionPlanner.MainV2").GetProperty("comPort").GetValue(null,null);
        var transport = new MemorySerial(args[0]=="ack" ? File.ReadAllBytes("reply.bin") : new byte[0]);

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
        var repo = util.GetType("MissionPlanner.Utilities.ParameterMetaDataRepository");
        var cache = repo.GetField("_cache",BindingFlags.NonPublic|BindingFlags.Static).GetValue(null);
        foreach (var line in File.ReadAllLines("metadata.tsv")) {
            var cells=line.Split('\t');
            var entry=cache.GetType().GetMethod("CreateEntry").Invoke(cache,new object[]{cells[0]+"ArduCopter2"});
            entry.GetType().GetProperty("Value").SetValue(entry,Encoding.UTF8.GetString(Convert.FromBase64String(cells[1])),null);
            ((IDisposable)entry).Dispose();
        }
        const string key="INS_ACCEL_FILTER";
        if(args[0]!="missing") {
            mav.param.Add((dynamic)ctor.Invoke(new object[]{key,20.0,real32,null}));
            mav.param_types.TryAdd(key,(dynamic)real32);
        }
        var pageType=app.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigArducopter",true);
        using(var page=(Control)Activator.CreateInstance(pageType)) {
            page.BindingContext=new BindingContext();
            page.CreateControl();
            var activate=pageType.GetMethod("Activate");
            activate.Invoke(page,null);
            var field=(NumericUpDown)page.Controls.Find(key,true).Single();
            var write=page.Controls.Find("BUT_writePIDS",true).Single();
            var changes=(Hashtable)pageType.GetField("changes",BindingFlags.NonPublic|BindingFlags.Instance).GetValue(page);
            Action<string> snapshot=phase=>{
                string cached=mav.param.ContainsKey(key)?((double)mav.param[key].Value).ToString():"";
                Console.WriteLine("OBS\t"+String.Join("\t",new object[]{phase,field.Enabled,field.Visible,field.Value,field.BackColor.ToArgb().ToString("X8"),
                    cached,changes.Count,changes[key],transport.IsOpen,transport.WriteCalls,transport.BytesToRead,String.Join("|",Boxes)}));
            };
            snapshot("activated");
            if(args[0]!="missing") { field.Value=21; snapshot("edited"); }
            if(args[0]=="closed") transport.Close();
            typeof(Control).GetMethod("OnClick",BindingFlags.NonPublic|BindingFlags.Instance).Invoke(write,new object[]{EventArgs.Empty});
            snapshot("write");
            transport.Open();
            activate.Invoke(page,null);
            snapshot("reactivated");
            Console.WriteLine("SENT\t"+Convert.ToBase64String(transport.Sent.ToArray()));
        }
    }
}
