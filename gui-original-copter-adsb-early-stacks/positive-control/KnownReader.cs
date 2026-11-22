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
        var limit = DateTime.UtcNow.AddSeconds(15);
        while (!File.Exists("/tmp/sample-ready") && DateTime.UtcNow < limit) Thread.Sleep(50);
        if (!File.Exists("/tmp/sample-ready")) { Mark("target not ready"); return 3; }
        var found = new List<string>();
        var frames = new List<KeyValuePair<MethodMirror,int>>();
        Mark("sample-ready");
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
            found.Add(name);
            Mark("frame\t" + frame.Value + "\t" + name);
        }
        Mark("detach begin");
        vm.Detach();
        Mark("detach returned");
        File.WriteAllText("/tmp/sampled", "done");
        return found.Contains("KnownUI::EnterKnownChain") && found.Contains("KnownUI::MiddleFrame") &&
               found.Contains("KnownUI::SpinOnUI") && found.Contains("System.Windows.Forms.Application::Run") ? 0 : 4;
    }
}
