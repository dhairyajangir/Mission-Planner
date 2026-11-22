using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Threading;

internal class LinkQuality
{
    [STAThread]
    static void Main(string[] args)
    {
        Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        Thread.CurrentThread.CurrentUICulture = CultureInfo.GetCultureInfo("en-US");
        string profile = Path.GetFullPath("profile");
        Directory.CreateDirectory(Path.Combine(profile, "Mission Planner"));
        var utilities = Assembly.LoadFrom("MissionPlanner.Utilities.dll");
        utilities.GetType("MissionPlanner.Utilities.Settings", true)
            .GetField("CustomUserDataDirectory").SetValue(null, profile);
        var core = Assembly.LoadFrom("MissionPlanner.ArduPilot.dll");
        var controls = Assembly.LoadFrom("MissionPlanner.Controls.dll");
        var hudType = controls.GetType("MissionPlanner.Controls.HUD", true);
        var paint = hudType.GetMethod("doPaint", BindingFlags.NonPublic | BindingFlags.Instance);
        string output = args[0];
        using (var stream = File.OpenRead(Path.Combine(output, "heartbeat.tlog")))
        using (var csv = new StreamWriter(Path.Combine(output, "stages.csv")))
        {
            dynamic link = Activator.CreateInstance(core.GetType("MissionPlanner.MAVLinkInterface", true), stream);
            dynamic hud = Activator.CreateInstance(hudType);
            try
            {
                hud.Size = new Size(800, 480);
                hud.opengl = false;
                hud.displayconninfo = true;
                dynamic mav = link.MAVlist[1, 1];
                dynamic state = mav.cs;
                csv.WriteLine("stage,read_count,last_valid_utc,age_ms,kept,lost,quality,hud,log_mode,open,armed");
                int count = 0;
                Action read = () => {
                    dynamic message = link.readPacket();
                    if (message.msgid != 0 || message.sysid != 1 || message.compid != 1)
                        throw new InvalidDataException("Expected a vehicle heartbeat");
                    count++;
                };
                Action<string> render = stage => {
                    state.UpdateCurrentSettings(null, true, link, mav);
                    DateTime last = mav.lastvalidpacket;
                    double age = (DateTime.UtcNow - last).TotalMilliseconds;
                    hud.linkqualitygcs = (float)state.linkqualitygcs;
                    paint.Invoke(hud, null);
                    Bitmap bitmap = hud.objBitmap;
                    using (var crop = bitmap.Clone(new Rectangle(698,55,98,31), PixelFormat.Format32bppArgb))
                        crop.Save(Path.Combine(output, stage + ".png"), ImageFormat.Png);
                    csv.WriteLine("{0},{1},{2:O},{3:F3},{4:R},{5:R},{6},{7},{8},{9},{10}",
                        stage, count, last, age, (float)mav.packetsnotlost, (float)mav.packetslost,
                        state.linkqualitygcs, hud.linkqualitygcs, link.logreadmode,
                        link.BaseStream != null && link.BaseStream.IsOpen, state.armed);
                };
                read();
                read();
                render("fresh");
                Thread.Sleep(2100);
                render("two-seconds");
                Thread.Sleep(9000);
                render("stale");
                read();
                render("resumed");
            }
            finally { hud.Dispose(); link.Dispose(); }
        }
    }
}
