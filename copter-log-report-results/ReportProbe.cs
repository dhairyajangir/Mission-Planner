using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using System.Web.Script.Serialization;
using System.Text.RegularExpressions;
using System.Windows.Forms;

class ReportProbe
{
    static object Field(object instance, string name)
    {
        return instance.GetType().GetField(name).GetValue(instance);
    }

    [STAThread]
    static void Main(string[] inputs)
    {
        Type reader = Assembly.LoadFrom("MissionPlanner.exe").GetType("MissionPlanner.Utilities.LogAnalyzer", true);
        Type formType = reader.Assembly.GetType("MissionPlanner.Controls.LogAnalyzer", true);
        MethodInfo parse = reader.GetMethod("Results", new Type[] { typeof(string) });
        foreach (string input in inputs)
        {
            object report = parse.Invoke(null, new object[] { input });
            var rows = new List<object>();
            foreach (object row in (IEnumerable)Field(report, "results"))
                rows.Add(new { name = Field(row, "name"), status = Field(row, "status") });
            using (var form = (Form)Activator.CreateInstance(formType, new object[] { report }))
            {
                string text = form.Controls.Find("textBox1", true)[0].Text;
                var formRows = new List<object>();
                foreach (Match line in Regex.Matches(text, @"^Test: ([^\r\n]+?) = ([^\r\n]+?) - ", RegexOptions.Multiline))
                    formRows.Add(new { name = line.Groups[1].Value, status = line.Groups[2].Value });
                var output = new { input, firmware = Field(report, "firmwarehash"), rows, formRows };
                Console.WriteLine(new JavaScriptSerializer().Serialize(output));
            }
        }
    }
}
