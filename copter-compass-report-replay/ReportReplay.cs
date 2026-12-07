using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using MissionPlanner.GCSViews.ConfigurationView;
using MissionPlanner.Utilities;

class ReportReplay
{
    const BindingFlags PrivateInstance = BindingFlags.NonPublic | BindingFlags.Instance;

    static T Field<T>(ConfigHWCompass2 page, string name)
    {
        return (T)typeof(ConfigHWCompass2).GetField(name, PrivateInstance).GetValue(page);
    }

    static void Observe(ConfigHWCompass2 page, byte compassId, string label)
    {
        string slot = (compassId + 1).ToString();
        var bar = Field<Control>(page, "horizontalProgressBar" + slot);
        object value = bar.GetType().GetProperty("Value").GetValue(bar, null);
        var indicator = Field<PictureBox>(page, "pictureBox" + slot);
        string text = Field<Control>(page, "lbl_obmagresult").Text;
        Console.WriteLine("OBS\t{0}\t{1}\t{2:X8}\t{3}", label, value,
            indicator.BackColor.ToArgb(), Convert.ToBase64String(Encoding.UTF8.GetBytes(text)));
    }

    [STAThread]
    static void Main()
    {
        Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        Thread.CurrentThread.CurrentUICulture = CultureInfo.InvariantCulture;
        Settings.CustomUserDataDirectory = Path.GetFullPath("profile");
        Directory.CreateDirectory(Path.Combine(Settings.CustomUserDataDirectory, "Mission Planner"));
        if (System.Diagnostics.Debugger.IsAttached)
            throw new InvalidOperationException("Run the disconnected replay without an attached debugger");
        var received = typeof(ConfigHWCompass2).GetMethod("ReceviedPacket", PrivateInstance);
        var tick = typeof(ConfigHWCompass2).GetMethod("timer1_Tick", PrivateInstance);
        foreach (string line in File.ReadAllLines("inputs.tsv"))
        {
            string[] parts = line.Split('\t');
            var packet = new MAVLink.MAVLinkMessage(Convert.FromBase64String(parts[1]));
            var report = (MAVLink.mavlink_mag_cal_report_t)packet.data;
            if (report.autosaved != 0 || report.compass_id > 2)
                throw new InvalidDataException("Unexpected report in archive fixture");
            using (var page = new ConfigHWCompass2())
            {
                var progress = Field<List<MAVLink.MAVLinkMessage>>(page, "mprog");
                var results = Field<List<MAVLink.MAVLinkMessage>>(page, "mrep");
                var timer = Field<System.Windows.Forms.Timer>(page, "timer1");
                if (progress.Count != 0 || results.Count != 0 || timer.Enabled)
                    throw new InvalidOperationException("Expected an idle component");
                if (parts.Length == 3)
                {
                    var prior = new MAVLink.MAVLinkMessage(Convert.FromBase64String(parts[2]));
                    var state = (MAVLink.mavlink_mag_cal_progress_t)prior.data;
                    if (state.compass_id != report.compass_id || state.cal_mask != report.cal_mask)
                        throw new InvalidDataException("Progress and report must belong to the same compass");
                    if (!(bool)received.Invoke(page, new object[] { prior }) || results.Count != 0 ||
                        progress.Count != 1 || !Object.ReferenceEquals(progress[0], prior))
                        throw new InvalidOperationException("Unexpected progress dispatch");
                    tick.Invoke(page, new object[] { null, EventArgs.Empty });
                    Observe(page, state.compass_id, "ordered-progress");
                }
                bool handled = (bool)received.Invoke(page, new object[] { packet });
                if (!handled || results.Count != 1 || !Object.ReferenceEquals(results[0], packet) || progress.Count != parts.Length - 2)
                    throw new InvalidOperationException("The stock callback did not queue the report as expected");
                tick.Invoke(page, new object[] { null, EventArgs.Empty });
                Observe(page, report.compass_id, parts[0]);
            }
        }
    }
}
