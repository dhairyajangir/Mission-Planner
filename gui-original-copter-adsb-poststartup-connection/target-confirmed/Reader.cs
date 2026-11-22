using System;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using Mono.Debugger.Soft;

class KnownReader
{
    static void Mark(string name)
    {
        Console.WriteLine(DateTime.UtcNow.ToString("o") + "\t" + name);
        Console.Out.Flush();
    }

    static int Main()
    {
        try { return Read(); }
        catch (Exception error) { Mark("exception\t" + error); return 1; }
    }

    static int Read()
    {
        VirtualMachine vm = null;
        Mark("connect begin");
        for (int i = 0; i < 50; ++i)
            try { vm = VirtualMachineManager.Connect(new IPEndPoint(IPAddress.Loopback, 55873)); break; }
            catch (SocketException) { Thread.Sleep(100); }
        if (vm == null) return 2;
        Mark("connect returned");
        Mark("vmstart get event begin");
        var startup = vm.GetNextEventSet();
        Mark("event " + startup.Events[0].EventType);
        Mark("vmstart resume begin");
        vm.Resume();
        Mark("vmstart resume returned");

        foreach (var phase in new[] {"mandatory", "adsb-15", "adsb-45", "adsb-90"}) {
            while (!File.Exists("/evidence/request-" + phase)) {
                if (File.Exists("/evidence/stop-reader")) {
                    Mark("stop before " + phase);
                    vm.Detach();
                    Mark("detach returned");
                    return 0;
                }
                Thread.Sleep(50);
            }
        var frames = new List<KeyValuePair<MethodMirror,int>>();
        Mark("sample-ready " + phase);
        Mark("suspend begin");
        vm.Suspend();
        Mark("suspend returned");
        try
        {
            Mark("getthreads begin");
            var threads = vm.GetThreads();
            Mark("getthreads returned " + threads.Count);
            foreach (var thread in threads)
            {
                Mark("thread name begin");
                var name = thread.Name;
                Mark("thread name " + name);
                if (name != "Base Thread") continue;
                Mark("thread id " + thread.ThreadId);
                Mark("getframes begin");
                var stack = thread.GetFrames();
                Mark("getframes returned " + stack.Length);
                foreach (var frame in stack)
                    frames.Add(new KeyValuePair<MethodMirror,int>(frame.Method,frame.ILOffset));
            }
        }
        finally
        {
            Mark("resume begin");
            vm.Resume();
            Mark("resume returned");
        }
        foreach (var frame in frames)
        {
            var method = frame.Key;
            var name = method == null ? "<native>" : method.DeclaringType.FullName + "::" + method.Name;
            Mark("frame\t" + frame.Value + "\t" + name);
        }

            Mark("complete " + phase + " frames " + frames.Count);
            File.WriteAllText("/evidence/done-" + phase, NowForFile());
        }
        Mark("detach begin");
        vm.Detach();
        Mark("detach returned");
        return 0;
    }

    static string NowForFile() { return DateTime.UtcNow.ToString("o"); }
}
