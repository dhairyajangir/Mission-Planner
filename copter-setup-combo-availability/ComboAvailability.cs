using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

class ComboAvailability
{
    const string Parameter = "ARSPD_PIN";

    static object DictionaryFor(Type listType, bool present)
    {
        object list = Activator.CreateInstance(listType);
        Type item = listType.BaseType.GetGenericArguments()[0];
        Type wire = listType.Assembly.GetType("MAVLink+MAV_PARAM_TYPE", true);
        ConstructorInfo ctor = item.GetConstructor(new[] { typeof(string), typeof(double), wire, typeof(double?) });
        MethodInfo add = listType.GetMethod("Add", new[] { item });
        object real32 = Enum.Parse(wire, "REAL32");
        add.Invoke(list, new[] { ctor.Invoke(new object[] { "ARSPD_ENABLE", 0.0, real32, null }) });
        if (present)
            add.Invoke(list, new[] { ctor.Invoke(new object[] { Parameter, 15.0, real32, null }) });
        return list;
    }

    static List<KeyValuePair<int, string>> Options(string filename)
    {
        var choices = new List<KeyValuePair<int, string>>();
        foreach (string line in File.ReadAllLines(filename))
        {
            string[] fields = line.Split('\t');
            choices.Add(new KeyValuePair<int, string>(int.Parse(fields[0]), fields[1]));
        }
        return choices;
    }

    static void Run(Type pageType, string optionsPath, string output, bool present, bool reuse)
    {
        using (Control page = (Control)Activator.CreateInstance(pageType))
        {
            page.BindingContext = new BindingContext();
            var combo = (ComboBox)pageType.GetField("mavlinkCheckBoxAirspeed_pin",
                BindingFlags.NonPublic | BindingFlags.Instance).GetValue(page);
            page.CreateControl();
            combo.CreateControl();
            MethodInfo setup = Array.Find(combo.GetType().GetMethods(), m => m.Name == "setup" &&
                m.GetParameters()[0].ParameterType == typeof(List<KeyValuePair<int, string>>));
            Type listType = setup.GetParameters()[2].ParameterType;
            int writeEvents = 0;
            EventHandler intercept = (sender, args) => { writeEvents++; };
            combo.GetType().GetEvent("ValueUpdated").AddEventHandler(combo, intercept);
            if (reuse)
                setup.Invoke(combo, new object[] { Options(optionsPath), Parameter, DictionaryFor(listType, true) });
            setup.Invoke(combo, new object[] { Options(optionsPath), Parameter, DictionaryFor(listType, present) });
            string label = reuse ? "rebound_absent" : (present ? "fresh_present" : "fresh_absent");
            using (var bitmap = new Bitmap(combo.Width, combo.Height))
            {
                combo.DrawToBitmap(bitmap, new Rectangle(0, 0, bitmap.Width, bitmap.Height));
                bitmap.Save(Path.Combine(output, label + ".png"), ImageFormat.Png);
            }
            Console.WriteLine(string.Join("\t", new object[] {label, combo.GetType().FullName,
                combo.Enabled, combo.Visible, combo.Items.Count, combo.SelectedIndex, combo.SelectedValue,
                combo.Text, combo.GetType().GetProperty("ParamName").GetValue(combo, null), writeEvents}));
        }
    }

    [STAThread]
    static void Main(string[] args)
    {
        Application.EnableVisualStyles();
        Assembly exe = Assembly.LoadFrom(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "MissionPlanner.exe"));
        Type page = exe.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigHWAirspeed", true);
        Console.WriteLine("case\tcontrol\tenabled\tvisible\titems\tindex\tkey\ttext\tparameter\twrite_events");
        Run(page, args[0], args[1], true, false);
        Run(page, args[0], args[1], false, false);
        Run(page, args[0], args[1], false, true);
        using (var baseline = new Bitmap(Path.Combine(args[1], "fresh_present.png")))
        using (var absent = new Bitmap(Path.Combine(args[1], "fresh_absent.png")))
        using (var rebound = new Bitmap(Path.Combine(args[1], "rebound_absent.png")))
        {
            int absentDiff = 0, reboundDiff = 0;
            for (int y = 0; y < baseline.Height; y++)
                for (int x = 0; x < baseline.Width; x++)
                {
                    int color = baseline.GetPixel(x, y).ToArgb();
                    if (color != absent.GetPixel(x, y).ToArgb()) absentDiff++;
                    if (color != rebound.GetPixel(x, y).ToArgb()) reboundDiff++;
                }
            File.WriteAllText(Path.Combine(args[1], "raster.tsv"), string.Join("\t",
                new object[] {baseline.Width, baseline.Height, absentDiff, reboundDiff}));
        }
    }
}
