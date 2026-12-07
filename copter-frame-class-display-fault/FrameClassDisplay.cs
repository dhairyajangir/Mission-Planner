using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Threading;
using System.Windows.Forms;
using MissionPlanner;
using MissionPlanner.GCSViews.ConfigurationView;

class FrameClassDisplay
{
    static int sent;
    sealed class PacketObserver
    {
        public void OnSent(object sender, MAVLink.MAVLinkMessage message) { sent++; }
    }

    static void Seed(bool withClass, bool withType)
    {
        var cache = MainV2.comPort.MAV.param;
        cache.Clear();
        if (withClass) cache["FRAME_CLASS"] = new MAVLink.MAVLinkParam("FRAME_CLASS", 1, MAVLink.MAV_PARAM_TYPE.REAL32);
        if (withType) cache["FRAME_TYPE"] = new MAVLink.MAVLinkParam("FRAME_TYPE", 0, MAVLink.MAV_PARAM_TYPE.REAL32);
    }

    static void Capture(ConfigFrameClassType page, string name, string output)
    {
        var link = MainV2.comPort;
        var cache = link.MAV.param;
        if (link.BaseStream != null && link.BaseStream.IsOpen) throw new InvalidOperationException("Open transport");
        page.CreateControl();
        page.Activate();
        for (int i = 0; i < 48; i++) { Application.DoEvents(); Thread.Sleep(20); }
        var radios = page.Controls.Find("groupBox3", true)[0].Controls.OfType<RadioButton>()
            .Concat(page.Controls.Find("groupBox2", true)[0].Controls.OfType<RadioButton>()).OrderBy(r => r.Name).ToArray();
        using (var bitmap = new Bitmap(page.Width, page.Height))
        {
            page.DrawToBitmap(bitmap, page.ClientRectangle);
            bitmap.Save(Path.Combine(output, name + ".png"), ImageFormat.Png);
        }
        string frameClass = cache.ContainsKey("FRAME_CLASS") ? cache["FRAME_CLASS"].ToString() : "absent";
        string frameType = cache.ContainsKey("FRAME_TYPE") ? cache["FRAME_TYPE"].ToString() : "absent";
        Console.WriteLine(String.Join("\t", new string[] {name,frameClass,frameType,page.Visible.ToString(),
            page.Enabled.ToString(),radios.Count(r => r.Visible).ToString(),radios.Count(r => r.Enabled).ToString(),
            String.Join(",", radios.Where(r => r.Checked).Select(r => r.Name).ToArray()),sent.ToString()}));
        if (sent != 0) throw new InvalidOperationException("Observed outgoing packet");
    }

    [STAThread]
    static int Main(string[] args)
    {
        try { Execute(args); return 0; }
        catch (Exception err) { Console.Error.WriteLine(err); return 1; }
    }

    static void Execute(string[] args)
    {
        Application.EnableVisualStyles();
        MainV2.comPort.MAV.cs.firmware = MissionPlanner.ArduPilot.Firmwares.ArduCopter2;
        var observer = new PacketObserver();
        MainV2.comPort.OnPacketSent += observer.OnSent;
        Console.WriteLine("case\tframe_class\tframe_type\tvisible\tenabled\tvisible_radios\tenabled_radios\tchecked\tpackets_sent_cumulative");
        Seed(true, true);
        using (var page = new ConfigFrameClassType()) Capture(page, "baseline", args[0]);
        Seed(false, true);
        using (var page = new ConfigFrameClassType())
        {
            Capture(page, "missing_class", args[0]);
            Seed(true, true);
            Capture(page, "restored_same_instance", args[0]);
        }
        Seed(true, false);
        using (var page = new ConfigFrameClassType()) Capture(page, "missing_type", args[0]);
        Seed(true, true);
        using (var page = new ConfigFrameClassType()) Capture(page, "restored_fresh", args[0]);
    }
}
