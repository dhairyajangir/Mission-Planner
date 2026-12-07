using System;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

class ReportWindow
{
    [STAThread]
    public static int Main(string[] args)
    {
        try {
            var app=Assembly.LoadFrom("MissionPlanner.exe");
            var reader=app.GetType("MissionPlanner.Utilities.LogAnalyzer",true);
            var formType=app.GetType("MissionPlanner.Controls.LogAnalyzer",true);
            var report=reader.GetMethod("Results",new[]{typeof(string)}).Invoke(null,new object[]{"analysis.xml"});
            using(var form=(Form)Activator.CreateInstance(formType,new[]{report}))
            using(var observer=new Timer()) {
                var theme=app.GetType("MissionPlanner.Utilities.ThemeManager",true);
                if(args.Length==0) theme.GetMethod("ApplyThemeTo",new[]{typeof(Control)}).Invoke(null,new object[]{form});
                var box=(TextBox)form.Controls.Find("textBox1",true)[0];
                observer.Interval=100;
                observer.Tick += delegate {
                    foreach(var stage in new[]{"top","bottom","selected","plain"}) {
                        var target=stage+"-position.txt";
                        if(File.Exists(stage+".signal")&&!File.Exists(target)) {
                            var origin=box.PointToScreen(Point.Empty);
                            var first=box.GetCharIndexFromPosition(new Point(2,2));
                            var pos=String.Join("\t",new object[]{form.Text,box.Text.Length,box.SelectionStart,first,
                                box.GetLineFromCharIndex(first),origin.X,origin.Y,box.Width,box.Height,box.ForeColor.ToArgb().ToString("X8"),box.BackColor.ToArgb().ToString("X8"),box.SelectionLength});
                            File.WriteAllText(target,pos+"\n");
                        }
                    }
                    if(File.Exists("done.signal")) form.Close();
                };
                form.Shown += delegate {
                    File.WriteAllText("report-text.txt",box.Text);
                    File.WriteAllText("runtime.txt",form.GetType().FullName+"\n"+form.GetType().Assembly.FullName+"\n"+
                        reader.FullName+"\n"+(Environment.Is64BitProcess?"x64":"x86")+"\n"+Environment.Version+"\n");
                    box.Focus();
                    observer.Start();
                };
                Application.Run(form);
            }
            return 0;
        } catch(Exception e) {Console.Error.WriteLine(e);return 1;}
    }
}