// L3 lift harness: drives bounded behaviours of the original Mission Planner 1.3.83 assemblies (MissionPlanner.exe and its
// DLLs, loaded from the data-redirected isolated copy whose only code change is the two data-directory methods in
// MissionPlanner.Utilities.dll). No hardware, no vehicle, no simulator. All HTTP(S) traffic is forced through a local
// proxy implemented here: requests for local fixtures are served from memory, everything else (CONNECT to any external
// host, absolute URLs to other hosts) is logged and refused, so nothing leaves the machine.
// Usage: mp-lift-probe.exe <mp dir> <out dir> <subcommand> [fixture dir]
// Subcommands: env, manifest, fwlist, dronecan, nofly, script, utilities, plugins, controls, terminal, sitl, construct <list file>
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

public static class MpLiftProbe
{
    static string Dir, Out;
    static StringBuilder Log = new StringBuilder();
    static void W(string s) { Console.WriteLine(s); lock (Log) Log.AppendLine(s); }
    static string Inner(Exception ex) { while (ex is TargetInvocationException && ex.InnerException != null) ex = ex.InnerException; while (ex is AggregateException && ex.InnerException != null) ex = ex.InnerException; return ex.GetType().FullName + ": " + ex.Message; }

    [STAThread]
    public static int Main(string[] args)
    {
        Dir = Path.GetFullPath(args[0]);
        Out = Path.GetFullPath(args[1]);
        Directory.CreateDirectory(Out);
        AppDomain.CurrentDomain.AssemblyResolve += (s, e) =>
        {
            string n = new AssemblyName(e.Name).Name;
            if (n.EndsWith(".resources")) return null;
            foreach (var sub in new[] { "", "plugins" })
            {
                string p = Path.Combine(Path.Combine(Dir, sub), n + ".dll");
                if (!File.Exists(p)) p = Path.Combine(Path.Combine(Dir, sub), n + ".exe");
                if (File.Exists(p)) return Assembly.LoadFrom(p);
            }
            return null;
        };
        Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
        Application.ThreadException += (s, e) => W("THREAD-EXCEPTION " + Inner(e.Exception));
        AppDomain.CurrentDomain.UnhandledException += (s, e) => W("UNHANDLED " + e.ExceptionObject);
        Proxy.Start();
        WebRequest.DefaultWebProxy = new WebProxy("http://127.0.0.1:" + Proxy.Port + "/", false);
        W("proxy 127.0.0.1:" + Proxy.Port + " (all HTTP/HTTPS forced through it; external hosts refused)");
        int rc = 0;
        try { rc = Dispatch(args); }
        catch (Exception ex) { W("HARNESS-FAIL " + Inner(ex)); rc = 2; }
        Thread.Sleep(500);
        File.WriteAllText(Path.Combine(Out, "result.txt"), Log.ToString());
        File.WriteAllText(Path.Combine(Out, "http-requests.log"), Proxy.Requests());
        Console.Out.Flush();
        Environment.Exit(rc);
        return rc;
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    static int Dispatch(string[] args)
    {
        string fx = args.Length > 3 ? Path.GetFullPath(args[3]) : null;
        switch (args[2])
        {
            case "env": return Env();
            case "manifest": return Manifest(fx);
            case "fwlist": return FwList(fx);
            case "dronecan": return DroneCanTest();
            case "nofly": return NoFlyTest(fx);
            case "script": return ScriptTest(fx);
            case "utilities": return UtilitiesTest(fx);
            case "plugins": return PluginsTest(fx);
            case "controls": return ControlsTest();
            case "terminal": return TerminalTest();
            case "sitl": return SitlTest(fx);
            case "construct": return Construct(File.ReadAllLines(args[3]));
            case "motorlayout": return MotorLayout(args[3]);
        }
        W("unknown subcommand " + args[2]);
        return 1;
    }

    // ---------------- reflection helpers ----------------
    static Assembly A(string name) { return Assembly.LoadFrom(Path.Combine(Dir, name)); }
    static Type T(string asm, string type) { var t = A(asm).GetType(type, false); if (t == null) throw new Exception("type not found " + type); return t; }
    const BindingFlags All = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static | BindingFlags.Instance | BindingFlags.FlattenHierarchy;
    static object Call(Type t, object o, string name, params object[] a)
    {
        var ms = t.GetMethods(All).Where(m => m.Name == name && m.GetParameters().Length >= a.Length &&
            m.GetParameters().Skip(a.Length).All(p => p.IsOptional)).ToList();
        if (ms.Count == 0) throw new Exception("no method " + t.Name + "." + name);
        var mm = ms.OrderBy(m => m.GetParameters().Length).First();
        var full = a.Concat(mm.GetParameters().Skip(a.Length).Select(p => p.DefaultValue)).ToArray();
        return mm.Invoke(o, full);
    }
    static object Get(Type t, object o, string name)
    {
        var f = t.GetField(name, All); if (f != null) return f.GetValue(o);
        var p = t.GetProperty(name, All); if (p != null) return p.GetValue(o, null);
        throw new Exception("no member " + t.Name + "." + name);
    }
    static void Set(Type t, object o, string name, object v)
    {
        var f = t.GetField(name, All); if (f != null) { f.SetValue(o, v); return; }
        var p = t.GetProperty(name, All); if (p != null) { p.SetValue(o, v, null); return; }
        throw new Exception("no member " + t.Name + "." + name);
    }
    static void Pump(int ms) { var end = DateTime.UtcNow.AddMilliseconds(ms); while (DateTime.UtcNow < end) { Application.DoEvents(); Thread.Sleep(10); } }

    // ---------------- env ----------------
    static int Env()
    {
        var st = T("MissionPlanner.Utilities.dll", "MissionPlanner.Utilities.Settings");
        W("GetRunningDirectory=" + Call(st, null, "GetRunningDirectory"));
        W("GetUserDataDirectory=" + Call(st, null, "GetUserDataDirectory"));
        W("GetDataDirectory=" + Call(st, null, "GetDataDirectory"));
        W("MissionPlanner.exe version=" + A("MissionPlanner.exe").GetName().Version);
        return 0;
    }

    // ---------------- ConfigFirmwareManifest: APFirmware.GetList / GetRelease / GetBoardID ----------------
    static byte[] Gz(string s) { var ms = new MemoryStream(); using (var gz = new GZipStream(ms, CompressionMode.Compress, true)) { var b = Encoding.UTF8.GetBytes(s); gz.Write(b, 0, b.Length); } return ms.ToArray(); }
    static int Manifest(string fx)
    {
        string good = File.ReadAllText(Path.Combine(fx, "manifest-good.json"));
        string bad = File.ReadAllText(Path.Combine(fx, "manifest-malformed.json"));
        Proxy.Serve("/manifest-good.json.gz", Gz(good));
        Proxy.Serve("/manifest-malformed.json.gz", Gz(bad));
        Proxy.Serve("/manifest-not-gzip.json.gz", Encoding.UTF8.GetBytes(good));
        Proxy.Serve("/manifest-bad-version.json.gz", Gz(File.ReadAllText(Path.Combine(fx, "manifest-bad-version.json"))));
        string b = "http://127.0.0.1:" + Proxy.Port;
        var ap = T("MissionPlanner.ArduPilot.dll", "MissionPlanner.ArduPilot.APFirmware");
        var relT = ap.GetNestedType("RELEASE_TYPES");
        Action<string> show = label =>
        {
            var man = Get(ap, null, "Manifest");
            if (man == null) { W(label + ": Manifest=null"); return; }
            var fw = (Array)Get(man.GetType(), man, "Firmware");
            W(label + ": Manifest.Firmware.Length=" + (fw == null ? -1 : fw.Length) + " format-version=" + Get(man.GetType(), man, "FormatVersion"));
        };
        Thread.Sleep(1500); // let the static constructor's background GetList() (default ardupilot.org URL) fail against the proxy
        show("after static-ctor background GetList (default URL, refused by proxy)");
        Call(ap, null, "GetList", b + "/manifest-good.json.gz", true);
        show("GetList(good fixture, force)");
        foreach (var rel in new[] { "OFFICIAL", "BETA", "DEV" })
        {
            var list = (System.Collections.IEnumerable)Call(ap, null, "GetRelease", Enum.Parse(relT, rel));
            foreach (var fi in list)
                W("  GetRelease(" + rel + ") -> " + Get(fi.GetType(), fi, "MavType") + " " + Get(fi.GetType(), fi, "MavFirmwareVersion") + " " + Get(fi.GetType(), fi, "Platform") + " " + Get(fi.GetType(), fi, "Format") + " " + Get(fi.GetType(), fi, "Url"));
            W("  GetRelease(" + rel + ") count=" + list.Cast<object>().Count());
        }
        var diT = T("MissionPlanner.ArduPilot.dll", "MissionPlanner.ArduPilot.DeviceInfo");
        foreach (var dev in new[] { new[] { "CubeOrange", null }, new[] { "CubeOrange-BL", null }, new[] { "UnknownBoard", "USB\\VID_2DAE&PID_1016&REV_0200" }, new[] { "UnknownBoard", "USB\\VID_1234&PID_5678&REV_0200" }, new[] { "UnknownBoard", null } })
        {
            object di = Activator.CreateInstance(diT);
            Set(diT, di, "board", dev[0]); Set(diT, di, "hardwareid", dev[1]); Set(diT, di, "name", "fixture"); Set(diT, di, "description", "fixture");
            try { var ids = (long[])Call(ap, null, "GetBoardID", di, true); W("  GetBoardID(board=" + dev[0] + ", hwid=" + dev[1] + ") -> " + (ids == null ? "null" : string.Join(",", ids))); }
            catch (Exception ex) { W("  GetBoardID(board=" + dev[0] + ", hwid=" + dev[1] + ") -> EXCEPTION " + Inner(ex)); }
        }
        W("FAULT malformed JSON:");
        Call(ap, null, "GetList", b + "/manifest-malformed.json.gz", true); show("  GetList(malformed, force) [manifest from previous good load retained?]");
        W("FAULT one entry has mav-firmware-version \"4.6.0-beta2\" (not a System.Version):");
        Call(ap, null, "GetList", b + "/manifest-bad-version.json.gz", true); show("  GetList(bad version, force)");
        W("FAULT body not gzip:");
        Call(ap, null, "GetList", b + "/manifest-not-gzip.json.gz", true); show("  GetList(not gzip, force)");
        W("FAULT 404:");
        Call(ap, null, "GetList", b + "/missing.json.gz", true); show("  GetList(404, force)");
        W("FAULT malformed JSON with no previous manifest:");
        Set(ap, null, "Manifest", null);
        Call(ap, null, "GetList", b + "/manifest-malformed.json.gz", true); show("  GetList(malformed, force)");
        try { var l = (System.Collections.IEnumerable)Call(ap, null, "GetRelease", Enum.Parse(relT, "OFFICIAL")); W("  GetRelease(OFFICIAL) count=" + l.Cast<object>().Count()); }
        catch (Exception ex) { W("  GetRelease(OFFICIAL) with no manifest -> EXCEPTION " + Inner(ex)); }
        return 0;
    }

    // ---------------- ConfigFirmware: Firmware.getFWList (firmware2.xml) + getAPMVersion ----------------
    static int FwList(string fx)
    {
        string b = "http://127.0.0.1:" + Proxy.Port;
        string xml = File.ReadAllText(Path.Combine(fx, "firmware2-good.xml")).Replace("{BASE}", b);
        Proxy.Serve("/firmware2.xml", Encoding.UTF8.GetBytes(xml));
        Proxy.Serve("/firmware2-malformed.xml", File.ReadAllBytes(Path.Combine(fx, "firmware2-malformed.xml")));
        Proxy.Serve("/fw/copter/fmuv3/arducopter.apj", Encoding.ASCII.GetBytes("{}"));
        Proxy.Serve("/fw/copter/fmuv3/git-version.txt", Encoding.ASCII.GetBytes("commit fixture\nAPMVERSION: ArduCopter V9.9.9-fixture\n"));
        Proxy.Serve("/fw/plane/px4v2/git-version.txt", Encoding.ASCII.GetBytes("commit fixture\nno version line here\n"));
        var fwT = T("MissionPlanner.exe", "MissionPlanner.Utilities.Firmware");
        object fw = Activator.CreateInstance(fwT);
        var ev = fwT.GetEvent("Progress");
        W("Firmware.getUrl(\"http://h/a/b.xml\",\"c.apj\") = " + Call(fwT, null, "getUrl", "http://h/a/b.xml", "c.apj"));
        W("Firmware.getUrl(\"unknownhash\",\"c.apj\") = '" + Call(fwT, null, "getUrl", "unknownhash", "c.apj") + "'");
        try
        {
            var list = (System.Collections.IEnumerable)Call(fwT, fw, "getFWList", b + "/firmware2.xml");
            foreach (var s in list)
                W("  software name='" + Get(s.GetType(), s, "name") + "' desc='" + Get(s.GetType(), s, "desc") + "' urlfmuv3='" + Get(s.GetType(), s, "urlfmuv3") + "' urlpx4v2='" + Get(s.GetType(), s, "urlpx4v2") + "' k_format_version=" + Get(s.GetType(), s, "k_format_version"));
        }
        catch (Exception ex) { W("getFWList(good) EXCEPTION " + Inner(ex)); }
        W("FAULT malformed XML:");
        try { var l = (System.Collections.IEnumerable)Call(fwT, Activator.CreateInstance(fwT), "getFWList", b + "/firmware2-malformed.xml"); W("  returned count=" + l.Cast<object>().Count()); }
        catch (Exception ex) { W("  getFWList(malformed) EXCEPTION " + Inner(ex)); }
        W("FAULT both mirrors fail (404 then refused external host):");
        try { var l = (System.Collections.IEnumerable)Call(fwT, Activator.CreateInstance(fwT), "getFWList", b + "/nothere.xml;https://firmware.ardupilot.org/Tools/MissionPlanner/Firmware/firmware2.xml"); W("  returned count=" + l.Cast<object>().Count()); }
        catch (Exception ex) { W("  getFWList(404;external) EXCEPTION " + Inner(ex)); }
        return 0;
    }

    // ---------------- ConfigDroneCAN: DroneCAN SLCAN encode/decode ----------------
    static int DroneCanTest()
    {
        var dcAsm = A("DroneCAN.dll");
        var dcT = dcAsm.GetType("DroneCAN.DroneCAN");
        object tx = Activator.CreateInstance(dcT, (byte)10);
        object rx = Activator.CreateInstance(dcT, (byte)127);
        var received = new List<string>(); int frameErrors = 0;
        // subscribe via reflection-built delegates
        var mr = dcT.GetEvent("MessageReceived"); var fe = dcT.GetEvent("FrameError");
        var sink = new Sink();
        sink.OnMsg = (frame, msg) => { lock (received) received.Add(msg.GetType().Name + " src=" + Get(frame.GetType(), frame, "SourceNode") + " " + Describe(msg)); };
        sink.OnErr = () => { Interlocked.Increment(ref frameErrors); };
        mr.AddEventHandler(rx, Delegate.CreateDelegate(mr.EventHandlerType, sink, typeof(Sink).GetMethod("Msg")));
        fe.AddEventHandler(rx, Delegate.CreateDelegate(fe.EventHandlerType, sink, typeof(Sink).GetMethod("Err")));
        var nsT = dcT.GetNestedType("uavcan_protocol_NodeStatus");
        object ns = Activator.CreateInstance(nsT);
        Set(nsT, ns, "uptime_sec", (uint)4242); Set(nsT, ns, "health", (byte)1); Set(nsT, ns, "mode", (byte)0); Set(nsT, ns, "vendor_specific_status_code", (ushort)0xBEEF);
        string nsLine = (string)Call(dcT, tx, "PackageMessageSLCAN", (byte)0, (byte)20, (byte)3, ns, false);
        var lmT = dcT.GetNestedType("uavcan_protocol_debug_LogMessage");
        object lm = Activator.CreateInstance(lmT);
        var text = Encoding.ASCII.GetBytes("mp-lift multi-frame log message over SLCAN fixture");
        var tarr = (byte[])Get(lmT, lm, "text"); Array.Copy(text, tarr, text.Length); Set(lmT, lm, "text_len", (byte)text.Length);
        var src = Encoding.ASCII.GetBytes("lift"); var sarr = (byte[])Get(lmT, lm, "source"); Array.Copy(src, sarr, src.Length); Set(lmT, lm, "source_len", (byte)src.Length);
        object lvl = Get(lmT, lm, "level"); Set(lvl.GetType(), lvl, "value", (byte)2);
        string lmLine = (string)Call(dcT, tx, "PackageMessageSLCAN", (byte)0, (byte)24, (byte)5, lm, false);
        W("encoded NodeStatus SLCAN: " + nsLine.Replace("\r", "\\r"));
        W("encoded LogMessage SLCAN (" + lmLine.Split('\r').Count(x => x.Length > 0) + " frames): " + lmLine.Replace("\r", "\\r"));
        Func<string, string> run = lines =>
        {
            int before; lock (received) before = received.Count; int errBefore = frameErrors; string exc = "";
            foreach (var l in lines.Split('\r').Where(x => x.Length > 0))
            {
                try { Call(dcT, rx, "ReadMessageSLCAN", l); }
                catch (Exception ex) { exc += " EXCEPTION " + Inner(ex) + ";"; }
            }
            List<string> got; lock (received) got = received.Skip(before).ToList();
            return "messages=" + got.Count + " frameErrors=" + (frameErrors - errBefore) + exc + (got.Count > 0 ? " | " + string.Join(" | ", got) : "");
        };
        W("decode NodeStatus (ReadMessageSLCAN): " + run(nsLine));
        W("decode LogMessage (ReadMessageSLCAN): " + run(lmLine));
        // byte-wise path used by the serial reader
        int before2; lock (received) before2 = received.Count;
        foreach (char c in lmLine) Call(dcT, rx, "ReadSLCAN", (byte)c);
        lock (received) W("decode LogMessage (ReadSLCAN byte stream): messages=" + (received.Count - before2));
        var frames = lmLine.Split('\r').Where(x => x.Length > 0).ToList();
        // faults
        var corrupt = frames.ToList(); var mid = corrupt[1].ToCharArray(); int pos = 1 + 8 + 1 + 4; mid[pos] = mid[pos] == '0' ? '1' : '0'; corrupt[1] = new string(mid);
        W("FAULT one payload nibble flipped in frame 2 (CRC must fail): " + run(string.Join("\r", corrupt)));
        var dropped = frames.ToList(); dropped.RemoveAt(1);
        W("FAULT middle frame dropped: " + run(string.Join("\r", dropped)));
        W("FAULT last frame only (no start-of-transfer): " + run(frames.Last()));
        W("FAULT non-hex identifier 'TZZZZZZZZ8...': " + run("TZZZZZZZZ80102030405060708"));
        W("FAULT truncated line 'T1E': " + run("T1E"));
        W("FAULT dlc larger than data: " + run(nsLine.Split('\r')[0].Substring(0, 14)));
        W("FAULT unknown message type id: " + run("T107FFF0A8" + "0102030405060708".Substring(0, 14) + "C0"));
        return 0;
    }
    public class Sink
    {
        public Action<object, object> OnMsg; public Action OnErr;
        public void Msg(object frame, object msg, byte tid) { OnMsg(frame, msg); }
        public void Err(object frame, object payload) { OnErr(); }
    }
    static string Describe(object msg)
    {
        var sb = new StringBuilder();
        foreach (var f in msg.GetType().GetFields(BindingFlags.Public | BindingFlags.Instance))
        {
            var v = f.GetValue(msg);
            if (v is byte[]) { var len = msg.GetType().GetField(f.Name + "_len"); int n = len != null ? Convert.ToInt32(len.GetValue(msg)) : ((byte[])v).Length; v = "'" + Encoding.ASCII.GetString((byte[])v, 0, Math.Min(n, ((byte[])v).Length)) + "'"; }
            else if (v != null && !v.GetType().IsPrimitive && !(v is string)) { var vf = v.GetType().GetField("value"); if (vf != null) v = vf.GetValue(v); }
            if (f.Name.EndsWith("_len")) continue;
            sb.Append(f.Name + "=" + v + " ");
        }
        return sb.ToString().Trim();
    }

    // ---------------- NoFly: NoFly.LoadNoFly on local KML fixtures ----------------
    static int NoFlyTest(string fx)
    {
        var nfT = T("MissionPlanner.exe", "MissionPlanner.NoFly.NoFly");
        Func<string> counts = () =>
        {
            var ov = Get(nfT, null, "kmlpolygonsoverlay");
            var polys = (System.Collections.ICollection)Get(ov.GetType(), ov, "Polygons");
            var routes = (System.Collections.ICollection)Get(ov.GetType(), ov, "Routes");
            string first = "";
            foreach (var p in polys) { var pts = (System.Collections.ICollection)Get(p.GetType(), p, "Points"); first += " [" + Get(p.GetType(), p, "Name") + ":" + pts.Count + "pts]"; if (first.Length > 300) break; }
            return "polygons=" + polys.Count + " routes=" + routes.Count + first;
        };
        foreach (var f in Directory.GetFiles(fx, "*.kml").OrderBy(x => x))
        {
            string label = Path.GetFileName(f);
            try { Call(nfT, null, "LoadNoFly", f); W("LoadNoFly(" + label + ") ok -> cumulative " + counts()); }
            catch (Exception ex) { W("LoadNoFly(" + label + ") EXCEPTION " + Inner(ex) + " -> cumulative " + counts()); }
        }
        return 0;
    }

    // ---------------- Scripts: IronPython Script host ----------------
    static int ScriptTest(string fx)
    {
        var sT = T("MissionPlanner.exe", "MissionPlanner.Script");
        object sc;
        try { sc = Activator.CreateInstance(sT, new object[] { true }); W("Script(redirectOutput:true) constructed"); }
        catch (Exception ex) { W("Script ctor EXCEPTION " + Inner(ex)); return 1; }
        var ow = Get(sT, sc, "OutputWriter");
        foreach (var f in Directory.GetFiles(fx, "*.py").OrderBy(x => x).Concat(new[] { Path.Combine(Path.Combine(Dir, "Scripts"), "datetime.py") }))  // last one: shipped script
        {
            string extra = "";
            try { Call(sT, sc, "runScript", f); }
            catch (Exception ex) { extra = " [exception escaped runScript: " + Inner(ex) + "]"; }
            string all = (string)Call(ow.GetType(), ow, "RetrieveWrittenString");
            string delta = all; // RetrieveWrittenString returns and clears the buffer
            W("runScript(" + Path.GetFileName(f) + ") OutputWriter: '" + delta.Replace("\r", "").Replace("\n", "\\n") + "'" + extra);
        }        return 0;
    }
    public class LineSink { public StringBuilder Sb; public void On(object s, string line) { lock (Sb) Sb.Append(line); } }

    // ---------------- Utilities: POI file load/save, XmlColor, Firmware.getUrl ----------------
    static int UtilitiesTest(string fx)
    {
        var poiT = T("MissionPlanner.exe", "MissionPlanner.Utilities.POI");
        string tmp = Path.Combine(Out, "poi-autosave-redirect.txt");
        Set(poiT, null, "filename", tmp); // keep POI autosave away from the user data directory
        var pois = (System.Collections.IList)Get(poiT, null, "POIs");
        Func<string> list = () => string.Join(" ; ", pois.Cast<object>().Select(p => p.ToString().Replace("\n", "|")));
        foreach (var f in new[] { "poi-good.txt", "poi-short-lines.txt", "poi-bad-number.txt" })
        {
            int before = pois.Count;
            try { Call(poiT, null, "LoadFile", Path.Combine(fx, f)); W("POI LoadFile(" + f + ") ok, added " + (pois.Count - before)); }
            catch (Exception ex) { W("POI LoadFile(" + f + ") EXCEPTION " + Inner(ex) + ", added " + (pois.Count - before)); }
            W("  loading flag after = " + Get(poiT, null, "loading"));
        }
        W("POIs: " + list());
        Set(poiT, null, "loading", false);
        string saved = Path.Combine(Out, "poi-saved.txt");
        try { Call(poiT, null, "SaveFile", saved); W("POI SaveFile -> " + File.ReadAllText(saved).Replace("\r\n", "\\n")); }
        catch (Exception ex) { W("POI SaveFile EXCEPTION " + Inner(ex)); }
        var xcT = T("MissionPlanner.exe", "MissionPlanner.Utilities.XmlColor");
        var ser = new System.Xml.Serialization.XmlSerializer(xcT);
        object c = Activator.CreateInstance(xcT, Color.FromArgb(128, 10, 20, 30));
        var sw = new StringWriter(); ser.Serialize(sw, c);
        string x = sw.ToString(); W("XmlColor(ARGB 128,10,20,30) serialised: " + x.Substring(x.IndexOf("<XmlColor")).Replace("\r\n", " "));
        foreach (var web in new[] { "Red", "#0A141E", "not-a-colour" })
        {
            string doc = "<?xml version=\"1.0\"?><XmlColor Web=\"" + web + "\" />";
            object back = ser.Deserialize(new StringReader(doc));
            W("XmlColor Web='" + web + "' -> " + Call(xcT, back, "ToColor"));
        }
        return 0;
    }

    // ---------------- Plugins: CodeGenRoslyn.BuildCode on bundled loose plugin sources + InitPlugin ----------------
    static int PluginsTest(string fx)
    {
        var exe = A("MissionPlanner.exe");
        // load what the real app has loaded when it compiles plugins (its references, transitively)
        var seen = new HashSet<string>(); var q = new Queue<Assembly>(); q.Enqueue(exe);
        while (q.Count > 0)
        {
            var a = q.Dequeue();
            foreach (var r in a.GetReferencedAssemblies())
            {
                if (!seen.Add(r.Name)) continue;
                try { q.Enqueue(Assembly.Load(r)); } catch { }
            }
        }
        foreach (var n in new[] { "MissionPlanner.WebAPIs.dll" }) try { A(n); } catch { }
        W("assemblies loaded before compile: " + AppDomain.CurrentDomain.GetAssemblies().Length);
        var cg = T("MissionPlanner.Utilities.dll", "MissionPlanner.CodeGenRoslyn");
        string cache = Path.Combine(Path.GetTempPath(), "mp-lift-plugin-cache-" + DateTime.Now.Ticks) + Path.DirectorySeparatorChar;
        Set(cg, null, "CachePath", cache); // fresh cache, outside the user data directory, so every file is really compiled
        var pl = T("MissionPlanner.exe", "MissionPlanner.Plugin.PluginLoader");
        var sources = Directory.GetFiles(Path.Combine(Dir, "plugins-disabled-for-test"), "*.cs").Concat(Directory.GetFiles(fx, "*.cs")).ToList();
        var built = new Dictionary<string, Assembly>();
        int ok = 0, fail = 0;
        foreach (var f in sources)
        {
            Assembly asm = null; string err;
            try { asm = (Assembly)Call(cg, null, "BuildCode", f); err = (string)Get(cg, null, "lasterror"); }
            catch (Exception ex) { err = "EXCEPTION " + Inner(ex); }
            string first = (err ?? "").Split('\n').FirstOrDefault(l => l.Contains("error")) ?? (err ?? "").Split('\n')[0];
            W("BuildCode(" + Path.GetFileName(f) + ") -> " + (asm != null ? "assembly " + asm.GetName().Name + " types=" + asm.GetTypes().Length : "null; " + (err ?? "").Split('\n').Count(l => l.Contains("error")) + " error lines; first: " + first.Trim()));
            if (asm != null) { ok++; built[Path.GetFileName(f)] = asm; } else fail++;
        }
        W("compiled " + ok + " of " + sources.Count + " (" + fail + " failed)");
        var loading = (System.Collections.IList)Get(pl, null, "LoadingPlugins");
        foreach (var name in new[] { "example.cs", "example3-fencedist.cs" })
        {
            if (!built.ContainsKey(name)) { W("InitPlugin(" + name + ") skipped: not compiled"); continue; }
            int before = loading.Count;
            try { Call(pl, null, "InitPlugin", built[name], name); W("InitPlugin(" + name + ") returned; LoadingPlugins +" + (loading.Count - before)); }
            catch (Exception ex) { W("InitPlugin(" + name + ") EXCEPTION " + Inner(ex)); }
        }
        foreach (var p in loading) W("  loading: " + p.GetType().FullName + " Name=" + Get(p.GetType(), p, "Name") + " Version=" + Get(p.GetType(), p, "Version"));
        var errs = (System.Collections.IDictionary)Get(pl, null, "ErrorInfo");
        W("PluginLoader.ErrorInfo entries=" + errs.Count);
        return 0;
    }

    // ---------------- Controls (GUI, unshown): DistanceBar and ParamCompare ----------------
    static int ControlsTest()
    {
        var exe = A("MissionPlanner.exe");
        var dbT = exe.GetType("MissionPlanner.Controls.DistanceBar");
        var db = (Control)Activator.CreateInstance(dbT);
        db.Size = new Size(600, 40);
        W("DistanceBar constructed: totaldist=" + Get(dbT, db, "totaldist"));
        foreach (var d in new float[] { 120f, 80f, 300f }) Call(dbT, db, "AddWPDist", d);
        Set(dbT, db, "traveleddist", 150f);
        W("after AddWPDist(120,80,300) traveleddist=150: totaldist=" + Get(dbT, db, "totaldist") + " wpdist=" + string.Join(",", ((System.Collections.IEnumerable)Get(dbT, db, "wpdist")).Cast<object>()));
        Call(dbT, db, "ClearWPDist");
        W("after ClearWPDist: totaldist=" + Get(dbT, db, "totaldist") + " wpdist=" + string.Join(",", ((System.Collections.IEnumerable)Get(dbT, db, "wpdist")).Cast<object>()));
        foreach (var d in new float[] { 120f, 80f, 300f }) Call(dbT, db, "AddWPDist", d);
        try { using (var bmp = new Bitmap(600, 40)) { db.DrawToBitmap(bmp, new Rectangle(0, 0, 600, 40)); bmp.Save(Path.Combine(Out, "DistanceBar.png")); } W("DistanceBar rendered -> DistanceBar.png"); }
        catch (Exception ex) { W("DistanceBar render EXCEPTION " + Inner(ex)); }
        var pcT = exe.GetType("MissionPlanner.Controls.ParamCompare");
        var a = new Dictionary<string, double> { { "ARMING_CHECK", 1 }, { "FRAME_CLASS", 1 }, { "WPNAV_SPEED", 500 }, { "RTL_ALT", 1500 }, { "ONLY_IN_A", 3 }, { "", 9 } };
        var b2 = new Dictionary<string, double> { { "ARMING_CHECK", 0 }, { "FRAME_CLASS", 1 }, { "WPNAV_SPEED", 750 }, { "RTL_ALT", 1500.0001 }, { "ONLY_IN_B", 4 } };
        var pc = (Form)Activator.CreateInstance(pcT, new object[] { null, a, b2 });
        var grid = (DataGridView)Get(pcT, pc, "Params");
        W("ParamCompare rows=" + grid.Rows.Count);
        foreach (DataGridViewRow r in grid.Rows) W("  " + string.Join(" | ", r.Cells.Cast<DataGridViewCell>().Select(cell => Convert.ToString(cell.Value))));
        var calls = new List<string>();
        var evt = pcT.GetEvent("dtlvcallback");
        var cs = new CbSink { Calls = calls };
        evt.AddEventHandler(pc, Delegate.CreateDelegate(evt.EventHandlerType, cs, typeof(CbSink).GetMethod("On")));
        grid.Rows[0].Cells[3].Value = false; // untick the first difference
        Call(pcT, pc, "BUT_save_Click", null, EventArgs.Empty);
        W("BUT_save_Click with first row unticked -> dtlvcallback calls: " + string.Join("; ", calls) + " DialogResult=" + pc.DialogResult);
        W("FAULT non-numeric new value in a ticked row:");
        var pc2 = (Form)Activator.CreateInstance(pcT, new object[] { null, a, b2 });
        var grid2 = (DataGridView)Get(pcT, pc2, "Params");
        grid2.Rows[0].Cells[2].Value = "abc";
        calls.Clear();
        evt.AddEventHandler(pc2, Delegate.CreateDelegate(evt.EventHandlerType, cs, typeof(CbSink).GetMethod("On")));
        var cmb = T("MissionPlanner.Controls.dll", "MissionPlanner.MsgBox.CustomMessageBox");
        Thread closer = StartDialogCloser();
        Call(pcT, pc2, "BUT_save_Click", null, EventArgs.Empty);
        W("  callbacks before failure: " + string.Join("; ", calls) + " DialogResult=" + pc2.DialogResult + " dialogs closed by harness: " + string.Join(" / ", DialogsSeen));
        return 0;
    }
    public class CbSink { public List<string> Calls; public void On(string p, double v) { Calls.Add(p + "=" + v); } }

    // close any modal message box the code under test raises (records its text)
    static List<string> DialogsSeen = new List<string>();
    [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
    [System.Runtime.InteropServices.DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
    [System.Runtime.InteropServices.DllImport("user32.dll")] static extern IntPtr PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    delegate bool EnumProc(IntPtr h, IntPtr l);
    static Thread StartDialogCloser()
    {
        var mainThreadForms = new HashSet<IntPtr>();
        var t = new Thread(() =>
        {
            uint me = (uint)System.Diagnostics.Process.GetCurrentProcess().Id;
            for (int i = 0; i < 300; i++)
            {
                Thread.Sleep(100);
                foreach (Form f in Application.OpenForms.Cast<Form>().ToList())
                {
                    try
                    {
                        if (f.Visible && f.GetType().FullName.Contains("MsgBox"))
                        {
                            string txt = ""; foreach (Control c in f.Controls) txt += c.Text + " ";
                            lock (DialogsSeen) DialogsSeen.Add(f.Text + ": " + txt.Trim());
                            f.BeginInvoke(new Action(() => f.Close()));
                        }
                    }
                    catch { }
                }
            }
        });
        t.IsBackground = true; t.Start(); return t;
    }

    // ---------------- ConfigTerminal (GUI, unshown) fed by an in-memory serial port ----------------
    static int TerminalTest()
    {
        var exe = A("MissionPlanner.exe");
        var ctT = exe.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigTerminal");
        var port = MemSerialFactory.Create();
        Set(ctT, null, "comPort", port); // set before the handle exists so Terminal_Load's setcomport() keeps it
        var ct = (Control)Activator.CreateInstance(ctT);
        W("ConfigTerminal constructed");
        ct.Size = new Size(800, 500);
        var h = ct.Handle; // creates the handle without showing (BeginInvoke needs it)
        Pump(200);
        var txt = (TextBoxBase)Get(ctT, ct, "TXT_terminal");
        Call(port.GetType(), port, "Open");
        Action<string, byte[]> feed = (label, data) =>
        {
            Call(port.GetType(), port, "Push", data);
            int guard = 0;
            while ((int)Get(port.GetType(), port, "BytesToRead") > 0 && guard++ < 50) Call(ctT, ct, "comPort_DataReceived", null, null);
            Pump(300);
            W(label + " -> TXT_terminal.Text='" + txt.Text.Replace("\r", "\\r").Replace("\n", "\\n").Replace("\x1b", "\\e") + "'");
        };
        feed("plain line", Encoding.ASCII.GetBytes("ArduPilot NSH> help\n"));
        feed("second line", Encoding.ASCII.GetBytes("ver 4.5.7\r\n"));
        W("FAULT injection: control bytes, NUL, 0xFF, ESC[K");
        feed("binary noise", new byte[] { 0x00, 0xFF, 0x07, 0x41, 0x1b, (byte)'[', (byte)'K', 0x42, (byte)'\n' });
        feed("backspace", Encoding.ASCII.GetBytes("abc\bdef\n"));
        feed("line longer than the 256-byte read buffer", Encoding.ASCII.GetBytes(new string('x', 300) + "\n"));
        Call(port.GetType(), port, "SetFail", true);
        Set(ctT, null, "threadrun", true);
        Call(port.GetType(), port, "Push", Encoding.ASCII.GetBytes("zz\n"));
        Call(ctT, ct, "comPort_DataReceived", null, null);
        Pump(300);
        W("FAULT ReadByte throws IOException (threadrun=true) -> tail '" + txt.Text.Substring(Math.Max(0, txt.Text.Length - 40)).Replace("\r", "\\r").Replace("\n", "\\n") + "'");
        Set(ctT, null, "threadrun", false);
        return 0;
    }

    // ---------------- SITL page: GetDefaultConfig against local files, downloads refused ----------------
    static int SitlTest(string fx)
    {
        var exe = A("MissionPlanner.exe");
        var sT = exe.GetType("MissionPlanner.GCSViews.SITL");
        var dl = T("MissionPlanner.Utilities.dll", "MissionPlanner.Utilities.Download");
        var st = T("MissionPlanner.Utilities.dll", "MissionPlanner.Utilities.Settings");
        string realSitlDir = Call(st, null, "GetUserDataDirectory") + "sitl" + Path.DirectorySeparatorChar;
        W("SITL default sitldirectory " + realSitlDir + " existed before construction: " + Directory.Exists(realSitlDir));
        var page = (Control)Activator.CreateInstance(sT);
        W("SITL page constructed (not shown, Activate not called)");
        string dir = Path.Combine(Out, "sitl-work") + Path.DirectorySeparatorChar;
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        Directory.CreateDirectory(dir);
        Set(sT, page, "sitldirectory", dir);
        W("BraceMatch('x = {a{b}c} tail') = " + Call(sT, null, "BraceMatch", "x = {a{b}c} tail", '{', '}'));
        W("BraceMatch('no braces') = '" + Call(sT, null, "BraceMatch", "no braces", '{', '}') + "'");
        Func<string, string> cfg = model =>
        {
            try
            {
                var task = (System.Threading.Tasks.Task<string>)Call(sT, page, "GetDefaultConfig", model);
                if (!task.Wait(60000)) return "TIMEOUT";
                string p = task.Result;
                return "'" + p + "'" + (p != "" && File.Exists(p) ? " (" + new FileInfo(p).Length + " bytes, first line: " + File.ReadAllLines(p).FirstOrDefault(l => l.Trim().Length > 0) + ")" : "");
            }
            catch (Exception ex) { return "EXCEPTION " + Inner(ex); }
        };
        W("case 1: empty sitl directory, all downloads refused by proxy: GetDefaultConfig(quad) -> " + cfg("quad"));
        File.Copy(Path.Combine(fx, "vehicleinfo.py"), dir + "vehicleinfo.py");
        foreach (var sub in new[] { "default_params", "models" }) foreach (var f in Directory.GetFiles(Path.Combine(fx, sub))) { Directory.CreateDirectory(dir + sub); File.Copy(f, dir + sub + Path.DirectorySeparatorChar + Path.GetFileName(f)); }
        W("case 2: local vehicleinfo.py (ArduPilot snapshot vehicleinfo.json copy) + default_params/ and models/plane.parm, downloads refused:");
        foreach (var m in new[] { "quad", "plane", "rover", "heli", "no-such-frame" }) W("  GetDefaultConfig(" + m + ") -> " + cfg(m));
        W("  vehicleinfo.py after cleanupJson starts with: " + File.ReadAllText(dir + "vehicleinfo.py").Substring(0, 60).Replace("\n", "\\n"));
        W("FAULT case 3: corrupt vehicleinfo.py (unbalanced braces / not JSON):");
        File.WriteAllText(dir + "vehicleinfo.py", "{ \"ArduCopter\": { \"frames\": { \"quad\": { \"default_params_filename\": ");
        W("  GetDefaultConfig(quad) -> " + cfg("quad"));
        return 0;
    }

    // ---------------- motor test page: ConfigMotorTest.lookup_frame_layout over APMotorLayout.json ----------------
    static int MotorLayout(string csvPath)
    {
        var exe = A("MissionPlanner.exe");
        var mtT = exe.GetType("MissionPlanner.GCSViews.ConfigurationView.ConfigMotorTest");
        var page = Activator.CreateInstance(mtT);
        var fld = mtT.GetField("motor_layout", All);
        W("ConfigMotorTest constructed; motor_layout field type " + fld.FieldType.FullName + " (value type: " + fld.FieldType.IsValueType + ")");
        Func<string> desc = () =>
        {
            var l = fld.GetValue(page);
            if (l == null) return "null";
            var motors = (Array)Get(l.GetType(), l, "motors");
            if (motors == null) return "class=" + Get(l.GetType(), l, "Class") + " type=" + Get(l.GetType(), l, "Type") + " motors=null";
            return "class=" + Get(l.GetType(), l, "Class") + " type=" + Get(l.GetType(), l, "Type") + " motors=" + motors.Length + " order(number:rotation)=" +
                string.Join(" ", motors.Cast<object>().OrderBy(m => (int)Get(m.GetType(), m, "TestOrder")).Select(m => Get(m.GetType(), m, "Number") + ":" + Get(m.GetType(), m, "Rotation")));
        };
        var csv = new StringBuilder("frame_class,frame_type,source_verdict,source_motors,page_layout\n");
        foreach (var line in File.ReadAllLines(csvPath).Skip(1))
        {
            var p = line.Split(',');
            int cls = int.Parse(p[0]), typ = int.Parse(p[1]);
            fld.SetValue(page, fld.FieldType.IsValueType ? Activator.CreateInstance(fld.FieldType) : null); // independent lookup
            Call(mtT, page, "lookup_frame_layout", cls, typ);
            string d = desc();
            csv.AppendLine(cls + "," + typ + "," + p[4] + "," + p[3] + ",\"" + d + "\"");
        }
        File.WriteAllText(Path.Combine(Out, "page-lookup.csv"), csv.ToString());
        W("independent lookups written to page-lookup.csv");
        W("INVALID INPUT sequence without reset (as the page does across Activate calls):");
        fld.SetValue(page, fld.FieldType.IsValueType ? Activator.CreateInstance(fld.FieldType) : null);
        foreach (var ct in new[] { new[] { 1, 1 }, new[] { 1, 99 }, new[] { 99, 0 }, new[] { -1, -1 } })
        {
            Call(mtT, page, "lookup_frame_layout", ct[0], ct[1]);
            W("  lookup_frame_layout(" + ct[0] + "," + ct[1] + ") -> " + desc());
        }
        return 0;
    }

    // ---------------- generic headless construction (no Show) ----------------
    static int Construct(string[] names)
    {
        var exe = A("MissionPlanner.exe");
        Type[] types; try { types = exe.GetTypes(); } catch (ReflectionTypeLoadException ex) { types = ex.Types.Where(t => t != null).ToArray(); }
        var csv = new StringBuilder("screen,type,status,ms,controls,detail\n");
        StartDialogCloser();
        foreach (var raw in names)
        {
            string name = raw.Trim(); if (name.Length == 0) continue;
            var cands = types.Where(t => t.Name == name && typeof(Control).IsAssignableFrom(t)).ToList();
            if (cands.Count == 0) { csv.AppendLine(name + ",,no-control-type,,,"); W(name + ": no Control type"); continue; }
            var type = cands[0];
            string status = "timeout", detail = ""; int controls = 0; long ms = 0;
            var th = new Thread(() =>
            {
                var sw = System.Diagnostics.Stopwatch.StartNew();
                try
                {
                    var c = (Control)Activator.CreateInstance(type);
                    var all = new List<Control>(); Action<Control> walk = null; walk = x => { all.Add(x); foreach (Control k in x.Controls) walk(k); }; walk(c);
                    controls = all.Count; status = "ok";
                    try { c.Dispose(); } catch { }
                }
                catch (Exception ex) { status = "exception"; detail = Inner(ex); }
                ms = sw.ElapsedMilliseconds;
            });
            th.SetApartmentState(ApartmentState.STA); th.IsBackground = true; th.Start();
            if (!th.Join(20000)) detail = "constructor did not return in 20 s (thread abandoned)";
            csv.AppendLine(name + "," + type.FullName + "," + status + "," + ms + "," + controls + ",\"" + detail.Replace("\"", "'").Replace("\r", " ").Replace("\n", " ") + "\"");
            W(name + ": " + status + " " + ms + " ms controls=" + controls + " " + detail);
        }
        File.WriteAllText(Path.Combine(Out, "construct.csv"), csv.ToString());
        return 0;
    }

    // ---------------- local proxy / fixture server ----------------
    static class Proxy
    {
        public static int Port;
        static TcpListener L;
        static Dictionary<string, byte[]> files = new Dictionary<string, byte[]>();
        static StringBuilder reqs = new StringBuilder();
        public static void Serve(string path, byte[] data) { lock (files) files[path] = data; }
        public static string Requests() { lock (reqs) return reqs.ToString(); }
        public static void Start()
        {
            L = new TcpListener(IPAddress.Loopback, 0); L.Start(); Port = ((IPEndPoint)L.LocalEndpoint).Port;
            var t = new Thread(() => { while (true) { var c = L.AcceptTcpClient(); ThreadPool.QueueUserWorkItem(_ => Handle(c)); } });
            t.IsBackground = true; t.Start();
        }
        static void Handle(TcpClient c)
        {
            try
            {
                using (c)
                {
                    var s = c.GetStream(); s.ReadTimeout = 5000;
                    var head = new StringBuilder(); int b; int crlf = 0;
                    while ((b = s.ReadByte()) >= 0) { head.Append((char)b); if (b == '\r' || b == '\n') { crlf++; if (crlf >= 4) break; } else crlf = 0; }
                    string first = head.ToString().Split('\n')[0].Trim();
                    var parts = first.Split(' ');
                    if (parts.Length < 2) return;
                    string method = parts[0], target = parts[1];
                    string path = target;
                    string localPrefix = "http://127.0.0.1:" + Port;
                    string verdict; byte[] body = null; int code;
                    if (method == "CONNECT") { verdict = "REFUSED (external TLS tunnel)"; code = 403; }
                    else
                    {
                        if (path.StartsWith(localPrefix)) path = path.Substring(localPrefix.Length);
                        if (path.StartsWith("http://")) { verdict = "REFUSED (external host)"; code = 403; }
                        else { lock (files) files.TryGetValue(path, out body); code = body != null ? 200 : 404; verdict = body != null ? "SERVED fixture " + body.Length + " bytes" : "404 no fixture"; }
                    }
                    lock (reqs) reqs.AppendLine(DateTime.UtcNow.ToString("HH:mm:ss.fff") + " " + method + " " + target + " -> " + verdict);
                    string status = code == 200 ? "200 OK" : code == 404 ? "404 Not Found" : "403 Forbidden";
                    var hdr = "HTTP/1.1 " + status + "\r\nContent-Length: " + (body == null ? 0 : body.Length) + "\r\nConnection: close\r\n\r\n";
                    var hb = Encoding.ASCII.GetBytes(hdr); s.Write(hb, 0, hb.Length);
                    if (body != null && method != "HEAD") s.Write(body, 0, body.Length);
                    s.Flush();
                }
            }
            catch { }
        }
    }
// in-memory ICommsSerial used only by the terminal test
    public sealed class MemSerial : MissionPlanner.Comms.ICommsSerial
    {
        readonly Queue<byte> q = new Queue<byte>(); bool fail;
        public void Push(byte[] d) { lock (q) foreach (var x in d) q.Enqueue(x); }
        public void SetFail(bool f) { fail = f; }
        public Stream BaseStream { get { return Stream.Null; } }
        public int BaudRate { get; set; }
        public int BytesToRead { get { lock (q) return q.Count; } }
        public int BytesToWrite { get { return 0; } }
        public int DataBits { get; set; }
        public bool DtrEnable { get; set; }
        public bool IsOpen { get; private set; }
        public string PortName { get; set; }
        public int ReadBufferSize { get; set; }
        public int ReadTimeout { get; set; }
        public bool RtsEnable { get; set; }
        public int WriteBufferSize { get; set; }
        public int WriteTimeout { get; set; }
        public void Open() { IsOpen = true; }
        public void Close() { IsOpen = false; }
        public void Dispose() { IsOpen = false; }
        public void DiscardInBuffer() { lock (q) q.Clear(); }
        public int Read(byte[] b, int o, int c) { int n = 0; lock (q) while (n < c && q.Count > 0) b[o + n++] = q.Dequeue(); return n; }
        public int ReadByte() { if (fail) throw new IOException("injected read failure"); lock (q) { if (q.Count == 0) throw new TimeoutException(); return q.Dequeue(); } }
        public int ReadChar() { return ReadByte(); }
        public string ReadExisting() { var b = new byte[BytesToRead]; return Encoding.ASCII.GetString(b, 0, Read(b, 0, b.Length)); }
        public string ReadLine() { var sb = new StringBuilder(); int x; while ((x = ReadByte()) != 10) sb.Append((char)x); return sb.ToString(); }
        public void Write(string t) { }
        public void Write(byte[] b, int o, int c) { }
        public void WriteLine(string t) { }
        public void toggleDTR() { }
    }
    static class MemSerialFactory { public static object Create() { return new MemSerial(); } }
}