using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Windows.Forms;
using System.Threading;

class MotorLayoutDisplay
{
    static object Member(Type type, object instance, string name)
    {
        var prop=type.GetProperty(name);
        return prop==null ? type.GetField(name).GetValue(instance) : prop.GetValue(instance,null);
    }

    static IEnumerable<Control> Children(Control parent)
    {
        foreach (Control c in parent.Controls)
        {
            yield return c;
            foreach (var child in Children(c)) yield return child;
        }
    }

    [STAThread]
    static void Main(string[] args)
    {
        string phase=args[0];
        string output="/evidence/";
        var app=Assembly.LoadFrom("/opt/mp/MissionPlanner.exe");
        var main=app.GetType("MissionPlanner.MainV2",true);
        var port=Member(main,null,"comPort");
        var mav=Member(port.GetType(),port,"MAV");
        var vessel=mav.GetType().GetProperty("aptype");
        vessel.SetValue(mav,Enum.Parse(vessel.PropertyType,"QUADROTOR"),null);
        var state=Member(mav.GetType(),mav,"cs");
        var firmware=state.GetType().GetField("firmware");
        firmware.SetValue(state,Enum.Parse(firmware.FieldType,"ArduCopter2"));
        if (Member(state.GetType(),state,"firmware").ToString()!="ArduCopter2")
            throw new InvalidOperationException("Unexpected local firmware fixture");
        var list=Member(mav.GetType(),mav,"param");
        var ty=Assembly.LoadFrom("/opt/mp/MAVLink.dll").GetType("MAVLink+MAVLinkParam",true);
        var ctor=ty.GetConstructors().Single(c=>c.GetParameters().Length==4 && c.GetParameters()[1].ParameterType==typeof(double));
        var wire=Enum.Parse(ctor.GetParameters()[2].ParameterType,"REAL32");
        var add=list.GetType().GetMethod("Add",new[]{ty});
        foreach(var pair in new[]{new KeyValuePair<string,double>("FRAME_CLASS",1),new KeyValuePair<string,double>("FRAME_TYPE",0)})
            add.Invoke(list,new[]{ctor.Invoke(new object[]{pair.Key,pair.Value,wire,null})});
        var stream=Member(port.GetType(),port,"BaseStream");
        bool open=stream!=null && (bool)Member(stream.GetType(),stream,"IsOpen");
        if(open) throw new InvalidOperationException("Display probe requires a closed stream");
        var pageType=app.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigMotorTest",true);
        using(var form=new Form())
        using(var page=(Control)Activator.CreateInstance(pageType))
        {
            form.Text="Motor layout display";
            form.StartPosition=FormStartPosition.Manual;
            form.Location=new Point(10,10);
            form.ClientSize=new Size(920,640);
            page.Dock=DockStyle.Fill;
            form.Controls.Add(page);
            form.Show();
            pageType.GetMethod("Activate").Invoke(page,null);
            page.Refresh();
            for(int i=0;i<12;i++){Application.DoEvents();Thread.Sleep(45);}
            var lines=new List<string>();
            lines.Add("type="+pageType.FullName);
            lines.Add("stream_open="+open);
            lines.Add("vehicle_type="+vessel.GetValue(mav,null));
            lines.Add("input=FRAME_CLASS:1,FRAME_TYPE:0");
            lines.Add("firmware="+Member(Member(mav.GetType(),mav,"cs").GetType(),Member(mav.GetType(),mav,"cs"),"firmware"));
            lines.Add("layout_exists="+File.Exists("/opt/mp/APMotorLayout.json"));
            foreach(var c in Children(page).Where(c=>c.Visible && !String.IsNullOrWhiteSpace(c.Text)))
            {
                var pos=c.PointToScreen(Point.Empty);
                lines.Add(String.Join("\t",new[]{c.GetType().Name,c.Text.Replace("\r"," ").Replace("\n"," "),pos.X.ToString(),pos.Y.ToString(),c.Width.ToString(),c.Height.ToString()}));
            }
            File.WriteAllLines(output+phase+".txt",lines);
            for(int i=0;i<1000 && !File.Exists(output+phase+".captured");i++){Application.DoEvents();Thread.Sleep(25);}
            if(!File.Exists(output+phase+".captured")) throw new TimeoutException("Framebuffer capture");
        }
    }
}
