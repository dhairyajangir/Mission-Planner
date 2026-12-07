using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Reflection;
using System.Windows.Forms;
using MissionPlanner;
using MissionPlanner.Controls;
using MissionPlanner.GCSViews.ConfigurationView;
using MissionPlanner.Utilities;

class CompassBinding
{
    sealed class Traffic
    {
        public int Received, Sent;
        public void OnReceive(object sender, MAVLink.MAVLinkMessage message) { Received++; }
        public void OnSend(object sender, MAVLink.MAVLinkMessage message) { Sent++; }
    }

    static void Put(string name, double value)
    {
        MainV2.comPort.MAV.param[name] = new MAVLink.MAVLinkParam(name, value, MAVLink.MAV_PARAM_TYPE.REAL32);
    }

    static void CacheOptions(string name)
    {
        var field = typeof(ParameterMetaDataRepository).GetField("_cache", BindingFlags.NonPublic | BindingFlags.Static);
        var cache = field.GetValue(null);
        var key = name + "ValuesArduCopter2";
        var entry = cache.GetType().GetMethod("CreateEntry").Invoke(cache, new object[]{key});
        entry.GetType().GetProperty("Value").SetValue(entry, File.ReadAllText(name + ".txt"), null);
        ((IDisposable)entry).Dispose();
    }

    static void Tree(Control c, string parent, TextWriter writer)
    {
        string path = parent + "/" + c.Name;
        var box = c as MavlinkCheckBox;
        writer.WriteLine(String.Join("\t", new string[]{path, c.GetType().Name,
            c.Visible.ToString(), c.Enabled.ToString(), box == null ? "" : box.CheckState.ToString(),
            box == null ? "" : box.ParamName, box == null ? "" : box.Text}));
        foreach (Control child in c.Controls) Tree(child, path, writer);
    }

    static void Capture(ConfigHWCompass2 page, string name, MemorySerial memory, Traffic traffic)
    {
        page.CreateControl();
        page.Activate();
        var target = (MavlinkCheckBox)page.Controls.Find("mavlinkCheckBoxUseCompass3", true)[0];
        var refBox = (MavlinkCheckBox)page.Controls.Find("mavlinkCheckBoxUseCompass2", true)[0];
        using (var image = new Bitmap(page.Width, page.Height))
        {
            page.DrawToBitmap(image, page.ClientRectangle);
            using (var crop = image.Clone(target.Bounds, image.PixelFormat))
                crop.Save(name + ".png", ImageFormat.Png);
        }
        using (var writer = File.CreateText(name + ".tsv")) Tree(page, "", writer);
        var cache = MainV2.comPort.MAV.param;
        Console.WriteLine(String.Join("\t", new string[]{"OBS", name,
            cache.ContainsKey("COMPASS_USE3").ToString(), cache.ContainsKey("COMPASS3_USE").ToString(),
            target.Text, target.ParamName, target.Visible.ToString(), target.Enabled.ToString(),
            target.CheckState.ToString(), refBox.ParamName, refBox.CheckState.ToString(), refBox.Enabled.ToString(),
            memory.IsOpen.ToString(), memory.BytesToRead.ToString(),
            memory.WriteCalls.ToString(), traffic.Received.ToString(), traffic.Sent.ToString()}));
        if (memory.WriteCalls != 0 || traffic.Received != 0 || traffic.Sent != 0)
            throw new InvalidOperationException("Unexpected in-memory traffic");
    }

    [STAThread]
    static int Main()
    {
        try { Run(); return 0; }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }

    static void Run()
    {
        Application.EnableVisualStyles();
        Settings.CustomUserDataDirectory = Path.GetFullPath("profile");
        Directory.CreateDirectory(Path.Combine(Settings.CustomUserDataDirectory, "Mission Planner"));
        CacheOptions("COMPASS_ORIENT");
        CacheOptions("COMPASS_CAL_FIT");
        var port = MainV2.comPort;
        using (var memory = new MemorySerial(new byte[0]))
        {
            port.BaseStream = memory;
            port.sysidcurrent = port.compidcurrent = 1;
            port.MAV.cs.firmware = MissionPlanner.ArduPilot.Firmwares.ArduCopter2;
            var traffic = new Traffic();
            port.OnPacketReceived += traffic.OnReceive;
            port.OnPacketSent += traffic.OnSend;
            Put("COMPASS_ORIENT", 0);
            Put("COMPASS_USE", 1);
            Put("COMPASS_USE2", 1);
            Put("COMPASS_LEARN", 0);
            Put("COMPASS_USE3", 1);
            using (var page = new ConfigHWCompass2())
            {
                Capture(page, "present", memory, traffic);
                port.MAV.param.Remove(port.MAV.param["COMPASS_USE3"]);
                Capture(page, "removed_reused", memory, traffic);
            }
            using (var page = new ConfigHWCompass2())
            {
                Capture(page, "absent_fresh", memory, traffic);
                Put("COMPASS_USE3", 1);
                Capture(page, "restored_reused", memory, traffic);
            }
        }
    }
}
