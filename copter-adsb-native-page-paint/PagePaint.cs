using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using System.Xml.Linq;

public class PagePaint : IMessageFilter
{
    [DllImport("user32.dll")] static extern IntPtr GetThreadDesktop(uint id);
    [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
    [DllImport("user32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool GetUserObjectInformation(IntPtr h, int index, StringBuilder value, int bytes, out int needed);

    readonly Dictionary<Control,int> queued = new Dictionary<Control,int>();
    readonly Dictionary<Control,int> callbacks = new Dictionary<Control,int>();
    Control page;
    bool natural;
    int uiId, tick, posted;
    readonly List<string> records = new List<string>();
    MemorySerial memory;

    static IEnumerable<Control> Tree(Control c)
    {
        yield return c;
        foreach (Control child in c.Controls)
            foreach (var descendant in Tree(child)) yield return descendant;
    }
    static void Count(Dictionary<Control,int> counts, Control c)
    {
        counts[c] = counts.ContainsKey(c) ? counts[c]+1 : 1;
    }
    public bool PreFilterMessage(ref Message message)
    {
        if(natural && message.Msg==15) {
            var c=Control.FromHandle(message.HWnd);
            if(c!=null && (c==page || page.Contains(c))) Count(queued,c);
        }
        return false;
    }

    void Watch(Control c)
    {
        c.Paint += delegate { if(natural) Count(callbacks,c); };
        c.ControlAdded += (s,e) => Watch(e.Control);
        foreach(Control child in c.Controls) Watch(child);
    }

    static void Seed(Assembly app, Assembly util, MemorySerial transport)
    {
        dynamic port=app.GetType("MissionPlanner.MainV2").GetProperty("comPort").GetValue(null,null);
        port.BaseStream=transport;
        port.sysidcurrent=1;
        port.compidcurrent=1;
        dynamic mav=port.MAV;
        dynamic state=mav.cs;
        var firmware=((Type)state.GetType()).GetField("firmware");
        firmware.SetValue(state,Enum.Parse(firmware.FieldType,"ArduCopter2"));
        var parameter=Assembly.LoadFrom("MAVLink.dll").GetType("MAVLink+MAVLinkParam",true);
        var ctor=parameter.GetConstructors().Single(c=>c.GetParameters().Length==4 && c.GetParameters()[1].ParameterType==typeof(double));
        var real=Enum.Parse(ctor.GetParameters()[2].ParameterType,"REAL32");
        var cache=util.GetType("MissionPlanner.Utilities.ParameterMetaDataRepository")
            .GetField("_cache",BindingFlags.Static|BindingFlags.NonPublic).GetValue(null);
        var source=XDocument.Load("ParameterMetaDataBackup.xml").Root.Element("ArduCopter2");
        foreach(var key in new[]{"ADSB_TYPE","AVD_ENABLE"}) {
            mav.param.Add((dynamic)ctor.Invoke(new object[]{key,0.0,real,null}));
            mav.param_types.TryAdd(key,(dynamic)real);
            var xml=source.Element(key);
            foreach(var field in new[]{"DisplayName","Description","Units","Range","Values","Increment","User","Bitmask","ReadOnly","RebootRequired"}) {
                var entry=cache.GetType().GetMethod("CreateEntry").Invoke(cache,new object[]{key+field+"ArduCopter2"});
                entry.GetType().GetProperty("Value").SetValue(entry,(string)xml.Element(field)??"",null);
                ((IDisposable)entry).Dispose();
            }
        }
    }

    static string TextLine(string s)
    {
        return (s??"").Replace('\n',' ').Replace('\r',' ').Replace('\t',' ');
    }
    void Activate(Control view, object descriptor)
    {
        page=(Control)descriptor.GetType().GetProperty("Page").GetValue(descriptor,null);
        Watch(page);
        tick=posted=0;
        queued.Clear();
        callbacks.Clear();
        natural=true;
        view.GetType().GetMethod("ActivatePage").Invoke(view,new[]{descriptor});
        page.BeginInvoke((Action)delegate {
            if(Thread.CurrentThread.ManagedThreadId!=uiId) throw new Exception("wrong UI thread");
            posted++;
        });
    }
    void Capture(string stage)
    {
        natural=false;
        var all=Tree(page).ToList();
        records.Add(String.Join("\t",new object[]{"stage",stage,tick,posted,queued.Values.Sum(),callbacks.Values.Sum(),page.Width,page.Height,memory.WriteCalls}));
        foreach(var c in all) {
            var xy=page.PointToClient(c.PointToScreen(Point.Empty));
            records.Add(String.Join("\t",new object[]{"control",stage,c.Name,c.GetType().FullName,TextLine(c.Text),xy.X,xy.Y,c.Width,c.Height,c.Visible,c.Enabled,queued.ContainsKey(c)?queued[c]:0,callbacks.ContainsKey(c)?callbacks[c]:0}));
        }
        using(var bitmap=new Bitmap(page.Width,page.Height)) {
            page.DrawToBitmap(bitmap,new Rectangle(Point.Empty,page.Size));
            bitmap.Save(stage+"-requested.png",System.Drawing.Imaging.ImageFormat.Png);
        }
    }
    void Run()
    {
        uiId=Thread.CurrentThread.ManagedThreadId;
        var util=Assembly.LoadFrom("MissionPlanner.Utilities.dll");
        var app=Assembly.LoadFrom("MissionPlanner.exe");
        var profile=Path.GetFullPath("profile");
        Directory.CreateDirectory(Path.Combine(profile,"Mission Planner"));
        util.GetType("MissionPlanner.Utilities.Settings").GetField("CustomUserDataDirectory").SetValue(null,profile);
        memory=new MemorySerial(new byte[0]);
        Seed(app,util,memory);
        var viewType=AppDomain.CurrentDomain.GetAssemblies().SelectMany(a=>new[]{a.GetType("MissionPlanner.Controls.BackstageView.BackstageView")}).FirstOrDefault(t=>t!=null);
        if(viewType==null) viewType=Assembly.LoadFrom("MissionPlanner.Controls.dll").GetType("MissionPlanner.Controls.BackstageView.BackstageView",true);
        var reference=app.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigMandatory",true);
        var adsb=app.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigADSB",true);
        records.Add("runtime\t"+(Environment.Is64BitProcess?"x64":"x86")+"\t"+RuntimeEnvironment.GetSystemVersion()+"\t"+Environment.Version+"\t"+app.GetName().Version+"\t"+viewType.Assembly.GetName().Name);
        using(var form=new Form())
        using(var view=(Control)Activator.CreateInstance(viewType))
        using(var timer=new System.Windows.Forms.Timer()) {
            form.ShowInTaskbar=false;
            form.ClientSize=new Size(1100,650);
            view.Dock=DockStyle.Fill;
            form.Controls.Add(view);
            var add=viewType.GetMethod("AddPage");
            var first=add.Invoke(view,new object[]{reference,"Mandatory Hardware",null,false});
            var second=add.Invoke(view,new object[]{adsb,"ADSB",first,false});
            int stage=0;
            timer.Interval=150;
            timer.Tick += delegate {
                if(Thread.CurrentThread.ManagedThreadId!=uiId) throw new Exception("timer off UI thread");
                if(stage==0) { Activate(view,first); stage=1; return; }
                if(++tick<5) return;
                Capture(stage==1?"mandatory":"adsb");
                if(stage==1) { Activate(view,second); stage=2; }
                else { timer.Stop(); form.Close(); }
            };
            form.Shown += delegate { timer.Start(); };
            Application.AddMessageFilter(this);
            Application.Run(form);
            Application.RemoveMessageFilter(this);
        }
        File.WriteAllLines("facts.tsv",records);
    }
    [STAThread]
    public static int Main(string[] args)
    {
        try {
            var name=new StringBuilder(256); int needed;
            if(!GetUserObjectInformation(GetThreadDesktop(GetCurrentThreadId()),2,name,512,out needed)
                    || name.ToString()!=args[0] || !name.ToString().StartsWith("mp-adsb-"))
                throw new Exception("Private desktop identity mismatch");
            Thread.CurrentThread.CurrentCulture=Thread.CurrentThread.CurrentUICulture=CultureInfo.GetCultureInfo("en-US");
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
            Application.EnableVisualStyles();
            new PagePaint().Run();
            return 0;
        } catch(Exception e) { File.WriteAllText("error.txt",e.ToString()); return 1; }
    }
}