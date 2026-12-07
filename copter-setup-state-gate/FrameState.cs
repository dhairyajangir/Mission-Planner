using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using MissionPlanner;
using MissionPlanner.GCSViews.ConfigurationView;

class FrameState
{
    class PacketCounter
    {
        public int Sent;
        public void OnSent(object sender, MAVLink.MAVLinkMessage message) { Sent++; }
    }
    static readonly PacketCounter Counter = new PacketCounter();

    static void Param(string name, int value)
    {
        MainV2.comPort.MAV.param[name] = new MAVLink.MAVLinkParam(name, value, MAVLink.MAV_PARAM_TYPE.REAL32);
    }

    static void ReadCase(string name, bool initialFrame, bool insertLater, string output)
    {
        var link = MainV2.comPort;
        if (link.BaseStream != null && link.BaseStream.IsOpen) throw new InvalidOperationException("Unexpected open transport");
        link.MAV.param.Clear();
        Param("FRAME_CLASS", 1);
        Param("FRAME_TYPE", 1);
        if (initialFrame) Param("FRAME", 1);
        int startPackets = Counter.Sent;
        using (var page = new ConfigFrameType())
        {
            var defaults = page.Controls.Find("configDefaultSettings1", true)[0];
            // Seed the unrelated preset list identically, keeping its Load handler fully offline.
            FieldInfo presets = defaults.GetType().GetField("paramfiles", BindingFlags.Instance | BindingFlags.NonPublic);
            presets.SetValue(defaults, Activator.CreateInstance(presets.FieldType));
            page.CreateControl();
            page.Activate();
            if (insertLater)
            {
                Param("FRAME", 1);
                page.Activate();
            }
            for (int i = 0; i < 36; i++) { Application.DoEvents(); Thread.Sleep(20); }
            var buttons = new List<RadioButton>();
            foreach (string kind in new [] { "Plus", "X", "V", "H", "Y", "VTail" })
                buttons.Add((RadioButton)page.Controls.Find("radioButton_" + kind, true)[0]);
            var selected = buttons.FindAll(b => b.Checked).ConvertAll(b => b.Name);
            using (var bitmap = new Bitmap(page.Width, page.Height))
            {
                page.DrawToBitmap(bitmap, page.ClientRectangle);
                bitmap.Save(Path.Combine(output, name + ".png"), ImageFormat.Png);
            }
            Console.WriteLine(String.Join("\t", new string[] {name, link.MAV.param.Count.ToString(), page.Enabled.ToString(),
                page.Visible.ToString(), buttons.FindAll(b => b.Visible).Count.ToString(), buttons.FindAll(b => b.Enabled).Count.ToString(),
                String.Join(",",selected.ToArray()), (Counter.Sent-startPackets).ToString()}));
        }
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
        MainV2.comPort.OnPacketSent += Counter.OnSent;
        Console.WriteLine("case\tcache_count\tpage_enabled\tpage_visible\tvisible_radios\tenabled_radios\tchecked\tpackets_sent");
        ReadCase("missing",false,false,args[0]);
        ReadCase("present",true,false,args[0]);
        ReadCase("missing_then_present",false,true,args[0]);
    }
}
