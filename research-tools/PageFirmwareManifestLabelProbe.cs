using System;
using System.Drawing;
using System.IO;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;
using System.Windows.Forms;

internal static class PageFirmwareManifestLabelProbe
{
    private const BindingFlags Fields = BindingFlags.Instance | BindingFlags.NonPublic;

    [STAThread]
    private static int Main(string[] args)
    {
        string isolated = Path.GetFullPath(args[0]);
        string output = Path.GetFullPath(args[1]);
        // The tested constructor and label handler need no catalogue or device.
        WebRequest.DefaultWebProxy = new WebProxy("http://127.0.0.1:1");
        AppDomain.CurrentDomain.AssemblyResolve += (sender, e) =>
        {
            string dependency = Path.Combine(isolated, new AssemblyName(e.Name).Name + ".dll");
            return File.Exists(dependency) ? Assembly.LoadFrom(dependency) : null;
        };
        try
        {
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            string executable = Path.Combine(isolated, "MissionPlanner.exe");
            Assembly release = Assembly.LoadFrom(executable);
            using (var sha = SHA256.Create())
                Console.WriteLine("SHA256 " + BitConverter.ToString(sha.ComputeHash(File.ReadAllBytes(executable))).Replace("-", "").ToLowerInvariant());
            Type type = release.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigFirmwareManifest", true);
            MethodInfo update = type.GetMethod("UpdateIconName", Fields);
            Console.WriteLine("TOKENS type=0x{0:X8} update=0x{1:X8}", type.MetadataToken, update.MetadataToken);
            Type infoType = update.GetParameters()[1].ParameterType;
            using (var page = (Control)Activator.CreateInstance(type))
            using (var host = new Form { ClientSize = new Size(1100, 760), ShowInTaskbar = false,
                StartPosition = FormStartPosition.Manual, Location = new Point(-20000, -20000) })
            {
                page.Dock = DockStyle.Fill;
                host.Controls.Add(page);
                host.Show();
                Pump();
                Control quad = GetControl(page, "pictureBoxQuad");
                Control hexa = GetControl(page, "pictureBoxHexa");
                Control all = GetControl(page, "lbl_alloptions");
                Control beta = GetControl(page, "lbl_devfw");
                Require("quad and hexa tagged Copter", quad.Tag.ToString() == "Copter" && hexa.Tag.ToString() == "Copter");
                quad.Enabled = hexa.Enabled = all.Enabled = beta.Enabled = false;
                string original = quad.Text;
                update.Invoke(page, new object[] { quad, null });
                Pump();
                Require("null leaves caption and disabled controls unchanged",
                    quad.Text == original && !quad.Enabled && !hexa.Enabled && !all.Enabled && !beta.Enabled);
                object info = Activator.CreateInstance(infoType);
                infoType.GetProperty("VehicleType").SetValue(info, "FixtureCopter", null);
                infoType.GetProperty("MavFirmwareVersion").SetValue(info, new Version(9, 8, 7), null);
                infoType.GetProperty("MavFirmwareVersionType").SetValue(info, "OFFICIAL", null);
                infoType.GetProperty("MavFirmwareVersionStr").SetValue(info, "", null);
                update.Invoke(page, new[] { (object)quad, info });
                Require("callback queued before pump", quad.Text == original && !quad.Enabled);
                Pump();
                Console.WriteLine("FALLBACK " + quad.Text);
                Require("empty display version falls back to numeric version", quad.Text == "FixtureCopter 9.8.7 OFFICIAL");
                Require("first label enables shared controls but leaves sibling disabled",
                    quad.Enabled && all.Enabled && beta.Enabled && !hexa.Enabled);
                infoType.GetProperty("MavFirmwareVersionStr").SetValue(info, "9.8.7-fixture", null);
                infoType.GetProperty("MavFirmwareVersionType").SetValue(info, "BETA", null);
                update.Invoke(page, new[] { (object)hexa, info });
                Pump();
                Console.WriteLine("EXPLICIT " + hexa.Text);
                Require("explicit display version wins", hexa.Enabled && hexa.Text == "FixtureCopter 9.8.7-fixture BETA");
                Require("previous caption remains unchanged", quad.Text == "FixtureCopter 9.8.7 OFFICIAL");
                using (var bitmap = new Bitmap(page.Width, page.Height))
                {
                    page.DrawToBitmap(bitmap, page.ClientRectangle);
                    bitmap.Save(Path.Combine(output, "labels.png"), System.Drawing.Imaging.ImageFormat.Png);
                }
            }
            Console.WriteLine("RESULT PASS");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
    }

    private static Control GetControl(Control page, string field)
    {
        return (Control)page.GetType().GetField(field, Fields).GetValue(page);
    }

    private static void Require(string name, bool condition)
    {
        if (!condition) throw new InvalidOperationException(name);
        Console.WriteLine("PASS " + name);
    }

    private static void Pump()
    {
        for (int i = 0; i < 10; i++)
        {
            Application.DoEvents();
            Thread.Sleep(10);
        }
    }
}
