// Offline ConfigTerminal reflection probe. Never invoke Start/connect/reboot handlers.
// A closed-port Load fixture and open in-memory CommsInjection are the only transports.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Linq.Expressions;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;

public static class PageTerminalProbe
{
    static string output;
    static int failures, boxes;
    static readonly object gate = new object();
    static readonly List<byte[]> writes = new List<byte[]>();
    static readonly BindingFlags instance = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    static readonly BindingFlags statics = BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;
    static readonly List<string> states = new List<string> { "step,text_base64,input_start,history_index,history_count" };
    static void Say(string text) {
        string line = DateTime.UtcNow.ToString("o", CultureInfo.InvariantCulture) + " " + text;
        lock (gate) { Console.WriteLine(line); File.AppendAllText(Path.Combine(output, "probe-log.txt"), line + "\n", new UTF8Encoding(false)); }
    }
    static void Check(string name, bool pass) { Say((pass ? "PASS " : "FAIL ") + name); if (!pass) failures++; }
    public static void Box(string text, string caption) { boxes++; Say("MESSAGEBOX answer=Cancel caption=" + caption + " text=" + text.Replace("\r", " ").Replace("\n", " ")); }
    public static void Written(object sender, IEnumerable<byte> bytes) { var b = bytes.ToArray(); writes.Add(b); Say("TX " + BitConverter.ToString(b)); }
    static object Field(object obj, string name) { return obj.GetType().GetField(name, instance).GetValue(obj); }
    static void Set(object obj, string name, object value) { obj.GetType().GetField(name, instance).SetValue(obj, value); }
    static void Call(object obj, string name, params object[] args) {
        var method = obj.GetType().GetMethod(name, instance);
        Say("CALL " + name + " token=0x" + method.MetadataToken.ToString("X8")); method.Invoke(obj, args);
    }
    static void Pump() { for (int i = 0; i < 20; i++) { Application.DoEvents(); Thread.Sleep(10); } }
    static Form Host(Control page) {
        var form = new Form { ClientSize = new Size(1100, 760), ShowInTaskbar = false, StartPosition = FormStartPosition.Manual, Location = new Point(-20000, -20000) };
        page.Dock = DockStyle.Fill; form.Controls.Add(page); form.Show(); Pump(); return form;
    }
    static void Capture(Control page, string name) { using (var bmp = new Bitmap(page.Width, page.Height)) { page.DrawToBitmap(bmp, page.ClientRectangle); bmp.Save(Path.Combine(output, name + ".png")); } }
    static void State(object page, RichTextBox text, string label) {
        states.Add(label + "," + Convert.ToBase64String(Encoding.UTF8.GetBytes(text.Text)) + "," + Field(page, "inputStartPos") + "," + Field(page, "history") + "," + ((List<string>)Field(page, "cmdHistory")).Count);
        File.WriteAllLines(Path.Combine(output, "states.csv"), states.ToArray(), new UTF8Encoding(false));
    }
    static KeyEventArgs Key(object page, RichTextBox text, Keys key) { var e = new KeyEventArgs(key); Call(page, "TXT_terminal_KeyDown", text, e); Pump(); return e; }
    static string Hash(string path) { using (var sha = SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(File.ReadAllBytes(path))).Replace("-", "").ToLowerInvariant(); }

    [STAThread]
    public static int Main(string[] args) {
        string isolated = Path.GetFullPath(args[0]); output = Path.GetFullPath(args[1]);
        if (Directory.Exists(output)) throw new IOException("Evidence exists; use a new sibling run directory.");
        Directory.CreateDirectory(output);
        new Thread(() => { Thread.Sleep(45000); Say("FAIL watchdog timeout"); Environment.Exit(2); }) { IsBackground = true }.Start();
        try {
            AppDomain.CurrentDomain.AssemblyResolve += (s, e) => {
                string n = new AssemblyName(e.Name).Name, p = Path.Combine(isolated, n + ".dll");
                if (!File.Exists(p)) p = Path.Combine(isolated, n + ".exe");
                return File.Exists(p) ? Assembly.LoadFrom(p) : null;
            };
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
            Application.ThreadException += (s, e) => { failures++; Say("FAIL thread exception " + e.Exception); };
            Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
            var asm = Assembly.LoadFrom(Path.Combine(isolated, "MissionPlanner.exe"));
            Say("ASSEMBLY " + asm.FullName + " sha256=" + Hash(asm.Location) + " mvid=" + asm.ManifestModule.ModuleVersionId);
            var utilities = Assembly.LoadFrom(Path.Combine(isolated, "MissionPlanner.Utilities.dll"));
            var evt = utilities.GetType("System.CustomMessageBox").GetEvent("ShowEvent");
            var invoke = evt.EventHandlerType.GetMethod("Invoke");
            var ps = invoke.GetParameters().Select(p => Expression.Parameter(p.ParameterType, p.Name)).ToArray();
            var body = Expression.Block(Expression.Call(typeof(PageTerminalProbe).GetMethod("Box"), ps[0], ps[1]), Expression.Constant(Enum.Parse(invoke.ReturnType, "Cancel"), invoke.ReturnType));
            evt.AddEventHandler(null, Expression.Lambda(evt.EventHandlerType, body, ps).Compile());
            var main = asm.GetType("MissionPlanner.MainV2");
            Say("FIXTURE MainV2.instanceNull=" + (main.GetField("instance", statics).GetValue(null) == null) + " connectionControlNull=" + (main.GetField("_connectionControl", statics).GetValue(null) == null));
            Check("Windows non-MONO command branch", !(bool)main.GetField("MONO", statics).GetValue(null));
            var type = asm.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigTerminal", true);
            var portField = type.GetField("comPort", statics);
            var runField = type.GetField("threadrun", statics);
            Say("TYPE " + type.FullName + " token=0x" + type.MetadataToken.ToString("X8"));
            Check("baseline terminal transport null", portField.GetValue(null) == null);
            using (var page = (Control)Activator.CreateInstance(type))
            using (var form = Host(page)) {
                object closed = portField.GetValue(null);
                Say("BASELINE portType=" + (closed == null ? "null" : closed.GetType().FullName));
                Check("Load warning intercepted instead of blocking", boxes == 1);
                Check("baseline serial wrapper remains closed", closed != null && !(bool)closed.GetType().GetProperty("IsOpen").GetValue(closed, null));
                Capture(page, "baseline-load-warning-intercepted");
                Call(page, "Terminal_FormClosing", form, new FormClosingEventArgs(CloseReason.None, false));
            }
            var comms = Assembly.LoadFrom(Path.Combine(isolated, "MissionPlanner.Comms.dll"));
            object memory = Activator.CreateInstance(comms.GetType("MissionPlanner.Comms.CommsInjection", true));
            memory.GetType().GetField("WriteCallback").SetValue(memory, new EventHandler<IEnumerable<byte>>(Written));
            portField.SetValue(null, memory);
            using (var page = (Control)Activator.CreateInstance(type))
            using (var form = Host(page)) {
                var text = (RichTextBox)Field(page, "TXT_terminal");
                Check("in-memory Load raises no additional warning", boxes == 1 && (bool)memory.GetType().GetProperty("IsOpen").GetValue(memory, null));
                text.Clear(); Set(page, "inputStartPos", 0); Set(page, "history", 0); ((List<string>)Field(page, "cmdHistory")).Clear();
                text.AppendText("typed");
                Call(page, "addText", "boot\0" + (char)0x1b + "[Kready\r"); Pump(); State(page, text, "sanitized-output");
                Check("addText strips NUL escape-K trailing CR and preserves draft", text.Text == "bootreadytyped" && (int)Field(page, "inputStartPos") == 9);
                Call(page, "addText", "\nnext\n"); Pump(); State(page, text, "second-output");
                string prefix = "bootready\nnext\n";
                Check("new output inserted before pending draft", text.Text == prefix + "typed" && (int)Field(page, "inputStartPos") == prefix.Length);
                byte[] incoming = Encoding.ASCII.GetBytes("sensor\0" + (char)0x1b + "[K\r\n");
                File.WriteAllBytes(Path.Combine(output, "rx-fixture.bin"), incoming);
                memory.GetType().GetMethod("AppendBuffer").Invoke(memory, new object[] { incoming });
                Call(page, "comPort_DataReceived", null, null); Pump(); State(page, text, "received-output");
                prefix += "sensor\n";
                Check("reader sanitizes memory bytes and preserves pending draft", text.Text == prefix + "typed" && (int)memory.GetType().GetProperty("BytesToRead").GetValue(memory, null) == 0);
                Call(page, "addText", "\bdiscard"); Pump(); State(page, text, "direct-backspace");
                Check("direct addText backspace truncates itself and following text", text.Text == prefix + "typed");
                Say("RICH-TEXT visible=" + text.Visible + " handle=" + text.IsHandleCreated + " bounds=" + text.Bounds + " textLength=" + text.TextLength);
                Check("populated RichTextBox is visible with a created handle", text.Visible && text.IsHandleCreated && text.Width > 0 && text.Height > 0 && text.TextLength == prefix.Length + 5);
                File.WriteAllText(Path.Combine(output, "output-and-draft.rtf"), text.Rtf, new UTF8Encoding(false));
                Capture(page, "output-and-draft");
                text.Text = prefix;
                Check("Back blocked at input boundary", Key(page, text, Keys.Back).Handled);
                Check("Left blocked at input boundary", Key(page, text, Keys.Left).Handled);
                Action<string> submit = command => {
                    // Explicit handler fixture: one newline already present, matching its -1 substring branch.
                    text.Text = prefix + command + "\n"; text.SelectionStart = text.Text.Length;
                    Call(page, "TXT_terminal_KeyPress", text, new KeyPressEventArgs('\r')); Pump(); State(page, text, "submit-" + writes.Count);
                };
                submit("status"); submit("status"); submit("help"); submit("+++"); submit("");
                var expected = new[] { "status\r", "status\r", "help\r", "+++", "\r" };
                Check("commands include CR except raw plus escape", writes.Count == expected.Length && writes.Select(b => Encoding.ASCII.GetString(b)).SequenceEqual(expected));
                var history = (List<string>)Field(page, "cmdHistory");
                Check("history excludes empty and consecutive duplicate commands", history.SequenceEqual(new[] { "status", "help", "+++" }));
                text.Text = prefix + "draft";
                Key(page, text, Keys.Up); State(page, text, "up-newest"); Check("Up replaces draft with newest command", text.Text == prefix + "+++");
                Key(page, text, Keys.Up); Check("Up reaches previous command", text.Text == prefix + "help");
                Key(page, text, Keys.Up); Key(page, text, Keys.Up); State(page, text, "up-oldest"); Check("Up stays at oldest command", text.Text == prefix + "status");
                Key(page, text, Keys.Down); Key(page, text, Keys.Down); Key(page, text, Keys.Down); State(page, text, "down-newest");
                Check("Down at newest retains command rather than restoring draft", text.Text == prefix + "+++");
                Capture(page, "history-newest");
                runField.SetValue(null, true);
                Call(page, "Terminal_FormClosing", form, new FormClosingEventArgs(CloseReason.None, false));
                Check("closing clears synthetic run flag and closes memory stream", !(bool)runField.GetValue(null) && !(bool)memory.GetType().GetProperty("IsOpen").GetValue(memory, null));
                var tx = new List<string> { "index,bytes_base64,hex" };
                for (int i = 0; i < writes.Count; i++) tx.Add(i + "," + Convert.ToBase64String(writes[i]) + "," + BitConverter.ToString(writes[i]));
                File.WriteAllLines(Path.Combine(output, "tx.csv"), tx.ToArray(), new UTF8Encoding(false));
            }
            Say("RESULT failures=" + failures + " messageBoxes=" + boxes + " writes=" + writes.Count);
            return failures == 0 ? 0 : 1;
        } catch (Exception ex) { Say("FAIL exception " + ex); return 1; }
    }
}
