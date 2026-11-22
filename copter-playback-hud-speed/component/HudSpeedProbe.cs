using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Threading;

internal class HudSpeedProbe
{
    [STAThread]
    private static void Main(string[] args)
    {
        Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        Thread.CurrentThread.CurrentUICulture = CultureInfo.GetCultureInfo("en-US");
        var utilities = Assembly.LoadFrom("MissionPlanner.Utilities.dll");
        var profile = Path.GetFullPath("profile");
        Directory.CreateDirectory(Path.Combine(profile, "Mission Planner"));
        utilities.GetType("MissionPlanner.Utilities.Settings", true)
            .GetField("CustomUserDataDirectory").SetValue(null, profile);
        var controls = Assembly.LoadFrom("MissionPlanner.Controls.dll");
        var type = controls.GetType("MissionPlanner.Controls.HUD", true);
        var paint = type.GetMethod("doPaint", BindingFlags.NonPublic | BindingFlags.Instance);
        using (var csv = new StreamWriter(Path.Combine(args[0], "inputs.csv")))
        {
            csv.WriteLine("case,airspeed_mps,groundspeed_mps");
            Action<string,float,float> render = (name, air, ground) => {
                dynamic hud = Activator.CreateInstance(type);
                try
                {
                    hud.Size = new Size(800, 480);
                    hud.opengl = false;
                    hud.speedunit = "m/s";
                    hud.airspeed = air;
                    hud.groundspeed = ground;
                    paint.Invoke(hud, null);
                    Bitmap image = hud.objBitmap;
                    using (var crop = image.Clone(new Rectangle(0,215,140,195), PixelFormat.Format32bppArgb))
                        crop.Save(Path.Combine(args[0], name + ".png"), ImageFormat.Png);
                    csv.WriteLine("{0},{1:R},{2:R}", name, (float)hud.airspeed, (float)hud.groundspeed);
                }
                finally { hud.Dispose(); }
            };
            render("zero-air", 0f, 17f);
            render("near-zero-air", 0.01f, 17f);
            render("positive-reference", 17f, 3f);
            render("zero-reference", 0f, 0f);
        }
    }
}
