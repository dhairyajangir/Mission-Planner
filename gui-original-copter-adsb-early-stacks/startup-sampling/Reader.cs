using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Threading;
using Mono.Debugger.Soft;

class StackReader
{
    static string Now() { return DateTime.UtcNow.ToString("o"); }

    static int Main()
    {
        VirtualMachine vm = null;
        for (int attempt = 0; attempt < 50; ++attempt) {
            try {
                vm = VirtualMachineManager.Connect(new IPEndPoint(IPAddress.Loopback, 55873));
                break;
            } catch (System.Net.Sockets.SocketException) { Thread.Sleep(200); }
        }
        if (vm == null) return 3;
        var startup = vm.GetNextEventSet();
        Console.WriteLine("startup\t" + startup.Events[0].EventType + "\t" + Now());
        Console.Out.Flush();
        vm.Resume();
        Console.WriteLine("connected\t" + Now());
        try {
            foreach (var stage in new[] { "startup-early", "startup-later", "mandatory", "adsb-15", "adsb-45", "adsb-90" }) {
                string signal = "/evidence/request-" + stage;
                var deadline = DateTime.UtcNow.AddSeconds(400);
                while (!File.Exists(signal)) {
                    if (DateTime.UtcNow > deadline) return 2;
                    Thread.Sleep(50);
                }
                for (int index = 0; index < 3; ++index) {
                    var stack = new List<KeyValuePair<MethodMirror,int>>();
                    string started = Now();
                    long threadId = -1;
                    var elapsed = Stopwatch.StartNew();
                    vm.Suspend();
                    try {
                        foreach (var thread in vm.GetThreads()) {
                            if (thread.Name != "Base Thread") continue;
                            if (threadId != -1) throw new Exception("Ambiguous named UI thread");
                            threadId = thread.ThreadId;
                            foreach (var frame in thread.GetFrames()) {
                                stack.Add(new KeyValuePair<MethodMirror,int>(frame.Method, frame.ILOffset));
                            }
                        }
                    } finally { vm.Resume(); }
                    elapsed.Stop();
                    Console.WriteLine("sample\t{0}\t{1}\t{2}\t{3}\t{4}\t{5}\t{6}", stage, index, started, Now(), threadId, elapsed.ElapsedMilliseconds, stack.Count);
                    for (int depth = 0; depth < stack.Count; ++depth) {
                        var frame = stack[depth];
                        Console.WriteLine("frame\t{0}\t{1}\t{2}\t{3}\t{4}",stage,index,depth,frame.Value,
                            frame.Key == null ? "<native>" : frame.Key.DeclaringType.FullName + "::" + frame.Key.Name);
                    }
                    Console.Out.Flush();
                    Thread.Sleep(350);
                }
                File.WriteAllText("/evidence/done-" + stage, Now());
            }
        } finally { vm.Detach(); }
        return 0;
    }
}
