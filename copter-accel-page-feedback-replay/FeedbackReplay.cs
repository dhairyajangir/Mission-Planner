using System;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using MissionPlanner.GCSViews.ConfigurationView;
using MissionPlanner.Utilities;

class FeedbackReplay
{
    const BindingFlags Private = BindingFlags.NonPublic | BindingFlags.Instance;

    static void Observe(ConfigAccelerometerCalibration page, string key)
    {
        var type = page.GetType();
        var button = (Control)type.GetField("BUT_calib_accell", Private).GetValue(page);
        var label = (Control)type.GetField("lbl_Accel_user", Private).GetValue(page);
        var active = (bool)type.GetField("_incalibrate", Private).GetValue(page);
        Console.WriteLine("OBS\t{0}\t{1}\t{2}\t{3}\t{4}", key, button.Text, button.Enabled, active,
            Convert.ToBase64String(Encoding.UTF8.GetBytes(label.Text)));
    }

    [STAThread]
    static void Main(string[] args)
    {
        Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        Thread.CurrentThread.CurrentUICulture = CultureInfo.InvariantCulture;
        Settings.CustomUserDataDirectory = Path.GetFullPath("profile");
        Directory.CreateDirectory(Path.Combine(Settings.CustomUserDataDirectory, "Mission Planner"));
        using (var page = new ConfigAccelerometerCalibration())
        {
            // A handle permits same-thread Control.Invoke without showing a window.
            page.CreateControl();
            if (!page.IsHandleCreated) throw new InvalidOperationException("No page handle");
            var type = page.GetType();
            if (args[0] != "armed_observed")
            {
                type.GetField("_incalibrate", Private).SetValue(page, true);
                var button = (Control)type.GetField("BUT_calib_accell", Private).GetValue(page);
                var strings = Assembly.Load("MissionPlanner.Strings").GetType("MissionPlanner.Strings", true);
                button.Text = (string)strings.GetProperty("Click_when_Done",
                    BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public).GetValue(null, null);
            }
            Observe(page, "initial");
            var received = type.GetMethod("receivedPacket", Private);
            foreach (string line in File.ReadAllLines("input-" + args[0] + ".tsv"))
            {
                string[] parts = line.Split('\t');
                var packet = new MAVLink.MAVLinkMessage(Convert.FromBase64String(parts[1]));
                if (!(bool)received.Invoke(page, new object[] {packet}))
                    throw new InvalidDataException("Callback rejected archived packet");
                Observe(page, parts[0]);
            }
        }
    }
}
