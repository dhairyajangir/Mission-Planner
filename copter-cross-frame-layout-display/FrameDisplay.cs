using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Reflection;
using System.Windows.Forms;
using MissionPlanner;
using MissionPlanner.GCSViews.ConfigurationView;
using MissionPlanner.Utilities;

class FrameDisplay
{
    class Traffic
    {
        public int Sent, Received;
        public void OnSend(object s, MAVLink.MAVLinkMessage m) { Sent++; }
        public void OnReceive(object s, MAVLink.MAVLinkMessage m) { Received++; }
    }

    static void CacheOptions(string name)
    {
        var field = typeof(ParameterMetaDataRepository).GetField("_cache", BindingFlags.Static | BindingFlags.NonPublic);
        var cache = field.GetValue(null);
        object entry = cache.GetType().GetMethod("CreateEntry").Invoke(cache, new object[]{name + "ValuesArduCopter2"});
        entry.GetType().GetProperty("Value").SetValue(entry, File.ReadAllText(name + ".txt"), null);
        ((IDisposable)entry).Dispose();
    }

    static void Visit(Control parent, Control root, TextWriter writer)
    {
        foreach (Control c in parent.Controls)
        {
            var p = root.PointToClient(c.PointToScreen(Point.Empty));
            writer.WriteLine(String.Join("\t", c.GetType().Name, c.Name,
                c.Text.Replace("\r", " ").Replace("\n", " ").Replace("\t"," "), c.Enabled, c.Visible,
                p.X, p.Y, c.Width, c.Height));
            Visit(c, root, writer);
        }
    }

    [STAThread]
    static int Main(string[] args)
    {
        try { Capture(args); return 0; }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }

    static void Capture(string[] args)
    {
        var frame = int.Parse(args[0]);
        if (frame != 2 && frame != 3) throw new ArgumentException("Unsupported fixture");
        Application.EnableVisualStyles();
        Settings.CustomUserDataDirectory = Path.GetFullPath("profile");
        Directory.CreateDirectory(Path.Combine(Settings.CustomUserDataDirectory, "Mission Planner"));
        CacheOptions("FRAME_CLASS");
        CacheOptions("FRAME_TYPE");
        var port = MainV2.comPort;
        if (port.BaseStream != null && port.BaseStream.IsOpen) throw new InvalidOperationException("Open transport");
        port.MAV.aptype = frame == 2 ? MAVLink.MAV_TYPE.HEXAROTOR : MAVLink.MAV_TYPE.OCTOROTOR;
        port.MAV.cs.firmware = MissionPlanner.ArduPilot.Firmwares.ArduCopter2;
        port.MAV.param["FRAME_CLASS"] = new MAVLink.MAVLinkParam("FRAME_CLASS", frame, MAVLink.MAV_PARAM_TYPE.REAL32);
        port.MAV.param["FRAME_TYPE"] = new MAVLink.MAVLinkParam("FRAME_TYPE", 0, MAVLink.MAV_PARAM_TYPE.REAL32);
        var traffic = new Traffic();
        port.OnPacketReceived += traffic.OnReceive;
        port.OnPacketSent += traffic.OnSend;
        using (var page = new ConfigMotorTest())
        {
            page.Size = new Size(920, 640);
            page.CreateControl();
            page.Activate();
            page.PerformLayout();
            using (var bitmap = new Bitmap(page.Width, page.Height))
            {
                page.DrawToBitmap(bitmap, page.ClientRectangle);
                bitmap.Save(args[1] + ".png", ImageFormat.Png);
            }
            using (var w = File.CreateText(args[1] + ".tsv"))
            {
                w.WriteLine("type\tname\ttext\tenabled\tvisible\tx\ty\twidth\theight");
                Visit(page, page, w);
            }
            var open = port.BaseStream != null && port.BaseStream.IsOpen;
            Console.WriteLine(String.Join("\t","OBS", port.MAV.cs.firmware,port.MAV.aptype,
                port.MAV.param["FRAME_CLASS"].Value, port.MAV.param["FRAME_TYPE"].Value,
                page.Enabled, page.Visible, open, traffic.Received, traffic.Sent));
            if (open || traffic.Received != 0 || traffic.Sent != 0) throw new InvalidOperationException("Traffic");
        }
    }
}
