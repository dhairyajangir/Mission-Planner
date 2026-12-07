using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Linq.Expressions;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

public static class SaveFeedback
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
        var log = Expression.Call(typeof(SaveFeedback).GetMethod("RecordBox"), args[0], args[1]);
        var response = Expression.Constant(Enum.Parse(invoke.ReturnType, "OK"), invoke.ReturnType);
        evt.AddEventHandler(null, Expression.Lambda(evt.EventHandlerType, Expression.Block(log, response), args).Compile());
    }

    [STAThread]
    public static void Main(string[] args)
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
        var transport = new MemorySerial(new byte[0]);
        transport.Close();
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
        int[] current = {7,9,6,3,5,0};
        for (int i=0;i<6;i++)
        {
            var key = "FLTMODE"+(i+1);
            mav.param.Add((dynamic)ctor.Invoke(new object[] {key,(double)current[i],real32,null}));
            mav.param_types.TryAdd(key,(dynamic)real32);
        }
        var timeouts = new HashSet<string>();
        AppDomain.CurrentDomain.FirstChanceException += (s,e) => {
            if (e.Exception is TimeoutException && e.Exception.Message.Contains("setParam"))
                lock(timeouts) timeouts.Add(e.Exception.Message);
        };
        using (var page=(Control)Activator.CreateInstance(app.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigFlightModes")))
        {
            page.BindingContext = new BindingContext();
            var combos=Enumerable.Range(1,6).Select(i=>(ComboBox)page.Controls.Find("CMB_fmode"+i,true).Single()).ToArray();
            var button=page.Controls.Find("BUT_SaveModes",true).Single();
            for (int i=0;i<6;i++)
            {
                var choices=new Dictionary<int,string>{{0,"Stabilize"},{7,"Circle"},{9,"Land"},{6,"RTL"},{3,"Auto"},{5,"Loiter"}};
                combos[i].DisplayMember="Value"; combos[i].ValueMember="Key"; combos[i].DataSource=choices.ToList();
                combos[i].SelectedValue=current[i];
            }
            if(args[0]=="changed") combos[0].SelectedValue=9;
            string before=button.Text;
            if(transport.IsOpen || transport.WriteCalls!=0 || Boxes.Count!=0) throw new InvalidOperationException("dirty initial state");
            typeof(Control).GetMethod("OnClick",BindingFlags.Instance|BindingFlags.NonPublic)
                .Invoke(button,new object[]{EventArgs.Empty});
            string cached=String.Join(",",Enumerable.Range(1,6).Select(i=>((double)mav.param["FLTMODE"+i].Value).ToString()));
            string selected=String.Join(",",combos.Select(c=>c.SelectedValue.ToString()));
            Console.WriteLine("OBS\t{0}\t{1}\t{2}\t{3}\t{4}\t{5}\t{6}\t{7}\t{8}\t{9}",
                args[0],before,button.Text,transport.IsOpen,transport.WriteCalls,cached,selected,
                String.Join(";",Boxes),String.Join(";",timeouts),transport.BytesToRead);
        }
    }
}
