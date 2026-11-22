// Fault-injection harness for the original Mission Planner 1.3.83 antenna-tracker output drivers
// (MissionPlanner.Antenna.dll: Maestro, ArduTracker, DegreeTracker), loaded from the data-redirected isolated copy.
// The drivers talk to MissionPlanner.Comms.SerialPort; its public _baseport seam is filled with FaultSerial, an
// in-memory ICommsSerial defined here. No hardware, no real COM port, no network, no simulator, no vehicle.
// FaultSerial's failure modes are emulations chosen by this harness (exception types modelled on
// System.IO.Ports.SerialPort); they are not captures of a real port.
// Usage: mp-tracker-drivers-fault.exe <mp dir> <out dir>
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Text;
using System.Threading;
using MissionPlanner.Antenna;
using MissionPlanner.Comms;

sealed class FaultSerial : ICommsSerial
{
    public readonly List<byte> Written = new List<byte>();
    public readonly Queue<byte> Rx = new Queue<byte>();
    public Exception OpenThrows, ReadThrows;
    public int WriteFailAfter = -1;          // number of successful Write calls before every later Write throws
    public bool EnforceOpen = true;          // Write/Discard on a closed port throw InvalidOperationException
    public int Writes, Reads, Discards, BytesToReadPolls;
    public bool IsOpen { get; private set; }
    public Stream BaseStream { get { return Stream.Null; } }
    public int BaudRate { get; set; }
    public int BytesToRead { get { Interlocked.Increment(ref BytesToReadPolls); lock (Rx) return Rx.Count; } }
    public int BytesToWrite { get { return 0; } }
    public int DataBits { get; set; }
    public bool DtrEnable { get; set; }
    public string PortName { get; set; }
    public int ReadBufferSize { get; set; }
    public int ReadTimeout { get; set; }
    public bool RtsEnable { get; set; }
    public int WriteBufferSize { get; set; }
    public int WriteTimeout { get; set; }
    public void Open() { if (OpenThrows != null) throw OpenThrows; IsOpen = true; }
    public void Close() { IsOpen = false; }
    public void Dispose() { }
    void CheckOpen() { if (EnforceOpen && !IsOpen) throw new InvalidOperationException("The port is closed."); }
    public void DiscardInBuffer() { Discards++; CheckOpen(); lock (Rx) Rx.Clear(); }
    public int Read(byte[] buffer, int offset, int count)
    {
        Reads++; CheckOpen(); if (ReadThrows != null) throw ReadThrows;
        int n = 0; lock (Rx) while (n < count && Rx.Count > 0) buffer[offset + n++] = Rx.Dequeue();
        return n;
    }
    public int ReadByte() { var b = new byte[1]; return Read(b, 0, 1) == 1 ? b[0] : -1; }
    public int ReadChar() { return ReadByte(); }
    public string ReadExisting() { return ""; }
    public string ReadLine() { return ""; }
    void Gate()
    {
        CheckOpen();
        if (WriteFailAfter >= 0 && Writes >= WriteFailAfter) throw new IOException("injected: write failed (device removed)");
        Writes++;
    }
    public void Write(string text) { Gate(); Written.AddRange(Encoding.ASCII.GetBytes(text)); }
    public void Write(byte[] buffer, int offset, int count) { Gate(); for (int i = 0; i < count; i++) Written.Add(buffer[offset + i]); }
    public void WriteLine(string text) { Write(text + "\n"); }
    public void toggleDTR() { }
}

public static class MpTrackerDriversFault
{
    static readonly CultureInfo IC = CultureInfo.InvariantCulture;
    static readonly StringBuilder Csv = new StringBuilder("driver,case,step,call,return,exception,bytes_hex,decoded,messagebox\n");
    static readonly List<string> Boxes = new List<string>();
    static int Rows;
    static string Q(string s) { return "\"" + (s ?? "").Replace("\"", "\"\"").Replace("\r", "").Replace("\n", "\\n") + "\""; }
    static string F(double v) { return v.ToString("R", IC); }
    static string Inner(Exception ex) { while (ex is TargetInvocationException && ex.InnerException != null) ex = ex.InnerException; return ex.GetType().FullName + ": " + ex.Message; }

    public static int Main(string[] args)
    {
        string dir = Path.GetFullPath(args[0]);
        AppDomain.CurrentDomain.AssemblyResolve += (s, e) =>
        {
            string n = new AssemblyName(e.Name).Name;
            if (n.EndsWith(".resources")) return null;
            string p = Path.Combine(dir, n + ".dll");
            return File.Exists(p) ? Assembly.LoadFrom(p) : null;
        };
        string outDir = Path.GetFullPath(args[1]);
        Directory.CreateDirectory(outDir);
        int rc = Run(outDir);
        Console.Out.Flush();
        Environment.Exit(rc);   // abandoned spinning threads (no-device read cases) must not keep the process alive
        return rc;
    }

    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
    static int Run(string outDir)
    {
        Console.WriteLine("Antenna dll: " + typeof(Maestro).Assembly.Location);
        Console.WriteLine("Comms dll: " + typeof(SerialPort).Assembly.Location);
        CustomMessageBox.ShowDelegate rec = (text, caption, b, i, y, n) => { lock (Boxes) Boxes.Add(caption + ": " + text); return CustomMessageBox.DialogResult.OK; };
        CustomMessageBox.ShowEvent += rec;
        try
        {
            foreach (var d in new[] { "Maestro", "ArduTracker", "DegreeTracker" }) Driver(d, rec);
            NoDeviceReads();
        }
        catch (Exception ex) { Console.WriteLine("HARNESS-FAIL " + Inner(ex)); return 2; }
        File.WriteAllText(Path.Combine(outDir, "driver-faults.csv"), Csv.ToString(), new UTF8Encoding(false));
        Console.WriteLine("ROWS=" + Rows);
        return 0;
    }

    static ITrackerOutput Make(string d) { return d == "Maestro" ? (ITrackerOutput)new Maestro() : d == "ArduTracker" ? (ITrackerOutput)new ArduTracker() : new DegreeTracker(); }

    // dialog defaults from TrackerUI.Designer: pan range 360, tilt range 90, PWM range 1000, centre 1500
    static ITrackerOutput New(string d, FaultSerial fs, Action<ITrackerOutput> cfg = null)
    {
        var port = new SerialPort(); port._baseport = fs;
        var t = Make(d);
        t.ComPort = port;
        t.PanStartRange = -180; t.PanEndRange = 180; t.TiltStartRange = -45; t.TiltEndRange = 45;
        t.PanPWMRange = 1000; t.TiltPWMRange = 1000; t.PanPWMCenter = 1500; t.TiltPWMCenter = 1500;
        t.PanSpeed = 20; t.TiltSpeed = 20; t.PanAccel = 5; t.TiltAccel = 5;
        if (cfg != null) cfg(t);
        return t;
    }

    static void Step(string d, string cs, string step, string call, FaultSerial fs, Func<object> f)
    {
        fs.Written.Clear();
        lock (Boxes) Boxes.Clear();
        string ret = "", exc = "";
        try { var r = f(); ret = r == null ? "" : Convert.ToString(r, IC); }
        catch (Exception ex) { exc = Inner(ex); }
        string boxes; lock (Boxes) boxes = string.Join(" | ", Boxes.ToArray());
        string hex = Hex(fs.Written), dec = Decode(d, fs.Written);
        Csv.AppendFormat("{0},{1},{2},{3},{4},{5},{6},{7},{8}\n", d, cs, step, Q(call), ret, Q(exc), hex, Q(dec), Q(boxes));
        Console.WriteLine("{0} {1} {2} {3} -> ret={4} exc={5} bytes={6} [{7}] box={8}", d, cs, step, call, ret, exc, hex, dec, boxes);
        Rows++;
    }

    static void PT(string d, string cs, ITrackerOutput t, FaultSerial fs, double pan, double tilt, string step = "pt")
    {
        Step(d, cs, step, "PanAndTilt(" + F(pan) + "," + F(tilt) + ")", fs, () => t.PanAndTilt(pan, tilt));
    }

    // connect sequence as in TrackerGeneric.BUT_connect_Click: Init, Setup, PanAndTilt(0,0)
    static void Connect(string d, string cs, ITrackerOutput t, FaultSerial fs)
    {
        Step(d, cs, "init", "Init()", fs, () => t.Init());
        Step(d, cs, "setup", "Setup()", fs, () => t.Setup());
        PT(d, cs, t, fs, 0, 0);
    }

    static void Driver(string d, CustomMessageBox.ShowDelegate rec)
    {
        FaultSerial fs; ITrackerOutput t;

        // 1. normal session
        fs = new FaultSerial(); t = New(d, fs); Connect(d, "normal", t, fs);
        foreach (var a in new[] { new[] { 90.0, 10 }, new[] { 270.0, -20 }, new[] { 180.0, 45 }, new[] { 359.9, 0 } }) PT(d, "normal", t, fs, a[0], a[1]);
        Step(d, "normal", "close", "Close()", fs, () => t.Close());

        // 2. open throws (port in use / missing); message box hook registered as MainV2 does
        fs = new FaultSerial { OpenThrows = new UnauthorizedAccessException("Access to the port 'COM99' is denied.") };
        t = New(d, fs); Step(d, "open-throws", "init", "Init()", fs, () => t.Init());
        Step(d, "open-throws", "pt-without-open", "PanAndTilt(0,0)", fs, () => t.PanAndTilt(0, 0));
        // 2b. same with no message-box hook (a host that never set CustomMessageBox.ShowEvent)
        CustomMessageBox.ShowEvent -= rec;
        fs = new FaultSerial { OpenThrows = new IOException("The port 'COM99' does not exist.") };
        t = New(d, fs); Step(d, "open-throws-no-msgbox-hook", "init", "Init()", fs, () => t.Init());
        CustomMessageBox.ShowEvent += rec;

        // 3. every write throws from the start
        fs = new FaultSerial { WriteFailAfter = 0 }; t = New(d, fs); Connect(d, "write-throws", t, fs);

        // 4. write fails part-way: Maestro Setup does 4 writes, each PanAndTilt 2; text drivers 1 per PanAndTilt
        int okWrites = d == "Maestro" ? 5 : 1;   // Maestro: Setup(4) + tilt of first PanAndTilt, then pan write fails
        fs = new FaultSerial { WriteFailAfter = okWrites }; t = New(d, fs); Connect(d, "write-fails-after-" + okWrites, t, fs);
        PT(d, "write-fails-after-" + okWrites, t, fs, 90, 10, "pt-after-failure");

        // 5. port closed mid-session (Close() then keep commanding, as mainloop would)
        fs = new FaultSerial(); t = New(d, fs); Connect(d, "closed-mid-session", t, fs);
        Step(d, "closed-mid-session", "close", "Close()", fs, () => t.Close());
        PT(d, "closed-mid-session", t, fs, 90, 10, "pt-after-close");
        // 5b. port vanished underneath without Close(): underlying port reports closed
        fs = new FaultSerial(); t = New(d, fs); Connect(d, "port-dropped", t, fs);
        fs.Close();
        PT(d, "port-dropped", t, fs, 90, 10, "pt-after-drop");
        // 5c. Close() on a port whose Close throws
        var thrower = new SerialPort();
        Step(d, "close-null-baseport", "close", "Close() with _baseport=null", fs, () => { var t2 = Make(d); thrower._baseport = null; t2.ComPort = thrower; return t2.Close(); });

        // 6. bad angles on an open, correctly configured port
        fs = new FaultSerial(); t = New(d, fs); Connect(d, "angles", t, fs);
        double[] bad = { double.NaN, double.PositiveInfinity, double.NegativeInfinity, 540, 720, -540, -720, 1e9, -1e9, double.MaxValue, 3276.8, 3276.7 };
        foreach (var p in bad) PT(d, "angles-pan", t, fs, p, 10);
        foreach (var p in new[] { double.NaN, double.PositiveInfinity, double.NegativeInfinity, 91, 180, -180, 1000, -1000, 3276.8 }) PT(d, "angles-tilt", t, fs, 90, p);
        // Maestro flip branch (tilt range > 120) with bad input
        fs = new FaultSerial(); t = New(d, fs, x => { x.TiltStartRange = -90; x.TiltEndRange = 90; }); Connect(d, "angles-tilt180", t, fs);
        foreach (var a in new[] { new[] { double.NaN, 10 }, new[] { 135.0, double.NaN }, new[] { 135, double.PositiveInfinity }, new[] { 540.0, 10 } }) PT(d, "angles-tilt180", t, fs, a[0], a[1]);
        // trim NaN
        fs = new FaultSerial(); t = New(d, fs, x => { x.TrimPan = double.NaN; x.TrimTilt = double.NaN; }); Connect(d, "trim-nan", t, fs);
        PT(d, "trim-nan", t, fs, 90, 10);

        // 7. settings faults
        Action<string, Action<ITrackerOutput>> cfgCase = (name, cfg) =>
        {
            var f2 = new FaultSerial(); var t2 = New(d, f2, cfg); Connect(d, name, t2, f2);
            foreach (var a in new[] { new[] { 90.0, 10 }, new[] { 270.0, -20 }, new[] { 45.0, 30 } }) PT(d, name, t2, f2, a[0], a[1]);
        };
        cfgCase("pan-range-zero", x => { x.PanStartRange = 0; x.PanEndRange = 0; });
        cfgCase("tilt-range-zero", x => { x.TiltStartRange = 0; x.TiltEndRange = 0; });
        cfgCase("pan-range-inverted", x => { x.PanStartRange = 180; x.PanEndRange = -180; });
        cfgCase("tilt-range-inverted", x => { x.TiltStartRange = 45; x.TiltEndRange = -45; });
        cfgCase("pwm-range-zero", x => { x.PanPWMRange = 0; x.TiltPWMRange = 0; });
        cfgCase("pwm-range-negative", x => { x.PanPWMRange = -1000; x.TiltPWMRange = -1000; });
        cfgCase("pwm-center-zero", x => { x.PanPWMCenter = 0; x.TiltPWMCenter = 0; });
        cfgCase("pwm-center-10000", x => { x.PanPWMCenter = 10000; x.TiltPWMCenter = 10000; });
        cfgCase("pwm-range-70000", x => { x.PanPWMRange = 70000; x.TiltPWMRange = 70000; });
        cfgCase("speed-accel-out-of-range", x => { x.PanSpeed = 70000; x.TiltSpeed = -1; x.PanAccel = 256; x.TiltAccel = int.MinValue; });
        // range valid at Init, zeroed afterwards (Init's check bypassed)
        fs = new FaultSerial(); t = New(d, fs); Connect(d, "range-zeroed-after-init", t, fs);
        t.PanStartRange = 0; t.PanEndRange = 0; t.TiltStartRange = 0; t.TiltEndRange = 0;
        PT(d, "range-zeroed-after-init", t, fs, 90, 10);
        PT(d, "range-zeroed-after-init", t, fs, 0, 0);
    }

    // Maestro.getCenterPWs is the only read path in the three drivers (private; its call in Setup is commented out
    // in 1.3.83). Run it by reflection against: no device (never answers), garbage bytes, a read that throws.
    static void NoDeviceReads()
    {
        var mi = typeof(Maestro).GetMethod("getCenterPWs", BindingFlags.NonPublic | BindingFlags.Instance);
        Action<string, FaultSerial> run = (name, fs) =>
        {
            var t = (Maestro)New("Maestro", fs);
            Step("Maestro", name, "init", "Init()", fs, () => t.Init());
            fs.Written.Clear();
            Exception err = null; bool done = false;
            var th = new Thread(() => { try { mi.Invoke(t, null); done = true; } catch (Exception ex) { err = ex; } }) { IsBackground = true };
            th.Start();
            bool finished = th.Join(2000);
            string res = finished ? (done ? "returned" : "threw") : "still running after 2 s (abandoned)";
            string line = string.Format("getCenterPWs: {0}; exception={1}; PanPWMCenter={2} TiltPWMCenter={3}; BytesToRead polls={4}; Read calls={5}",
                res, err == null ? "" : Inner(err), t.PanPWMCenter, t.TiltPWMCenter, fs.BytesToReadPolls, fs.Reads);
            List<byte> snap; lock (fs.Written) snap = new List<byte>(fs.Written);
            Csv.AppendFormat("Maestro,{0},getCenterPWs,{1},{2},{3},{4},{5},\"\"\n", name, Q("getCenterPWs() [reflection]"), res, Q(err == null ? "" : Inner(err)), Hex(snap), Q(line));
            Console.WriteLine("Maestro " + name + " " + line + " bytes=" + Hex(snap));
            Rows++;
        };
        run("read-no-device", new FaultSerial());
        // GetState reply 0x00 (not moving), pan position FF FF, tilt position 34 12 (low byte first in source)
        var g = new FaultSerial(); foreach (var b in new byte[] { 0x00, 0xFF, 0xFF, 0x34, 0x12 }) g.Rx.Enqueue(b); run("read-reply-preloaded-before-write", g);
        // the driver calls DiscardInBuffer before each write, so a reply must arrive after the write: feed it from a thread
        var g2 = new FaultSerial();
        var feeder = new Thread(() => { foreach (var b in new byte[] { 0x00, 0xFF, 0xFF, 0x34, 0x12 }) { Thread.Sleep(150); lock (g2.Rx) g2.Rx.Enqueue(b); } }) { IsBackground = true };
        feeder.Start(); run("read-garbage-streamed", g2);
        var g3 = new FaultSerial();
        var feeder3 = new Thread(() => { Thread.Sleep(100); lock (g3.Rx) for (int i = 0; i < 64; i++) g3.Rx.Enqueue(0x01); }) { IsBackground = true };
        feeder3.Start(); run("read-always-moving", g3);
        var g4 = new FaultSerial { ReadThrows = new TimeoutException("injected: read timed out") };
        var feeder4 = new Thread(() => { Thread.Sleep(100); lock (g4.Rx) g4.Rx.Enqueue(0x00); }) { IsBackground = true };
        feeder4.Start(); run("read-throws-timeout", g4);
    }

    static string Hex(List<byte> b) { var sb = new StringBuilder(); foreach (var x in b) sb.Append(x.ToString("X2")); return sb.ToString(); }

    // Maestro compact protocol: cmd, channel, 14-bit value low 7 bits first; 0x84 target in quarter-microseconds.
    static string Decode(string driver, List<byte> b)
    {
        if (driver != "Maestro") return Encoding.ASCII.GetString(b.ToArray());
        var sb = new StringBuilder();
        int i = 0;
        while (i < b.Count)
        {
            byte c = b[i];
            bool cmd = c == 0x84 || c == 0x87 || c == 0x89;
            // SendCompactMaestroCommand drops the two data bytes when data < 0 (2-byte command, channel only)
            if (cmd && i + 1 < b.Count && (i + 3 >= b.Count || b[i + 2] >= 0x80 || b[i + 3] >= 0x80))
            {
                sb.AppendFormat("{0}:ch{1}=<no data bytes> ", c == 0x84 ? "target" : c == 0x87 ? "speed" : "accel", b[i + 1]);
                i += 2;
            }
            else if (cmd && i + 3 < b.Count)
            {
                int v = b[i + 2] | (b[i + 3] << 7);
                sb.AppendFormat("{0}:ch{1}={2} ", c == 0x84 ? "target" : c == 0x87 ? "speed" : "accel", b[i + 1], c == 0x84 ? (v / 4.0).ToString("0.##", IC) + "us" : v.ToString(IC));
                i += 4;
            }
            else if (c == 0x90 && i + 1 < b.Count) { sb.AppendFormat("getpos:ch{0} ", b[i + 1]); i += 2; }
            else { sb.AppendFormat("cmd{0:X2} ", c); i++; }
        }
        return sb.ToString().Trim();
    }
}
