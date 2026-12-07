using System;
using System.IO;
using System.Runtime.CompilerServices;
using System.Threading;
using System.Windows.Forms;

class KnownUI
{
    static long total;

    [STAThread]
    static void Main()
    {
        Thread.CurrentThread.Name = "Base Thread";
        using (var form = new Form())
        {
            form.Text = "Offline managed stack control";
            form.Shown += delegate { form.BeginInvoke((Action)delegate { EnterKnownChain(); form.Close(); }); };
            Application.Run(form);
        }
        Console.WriteLine("target exited");
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    static void EnterKnownChain() { MiddleFrame(); }

    [MethodImpl(MethodImplOptions.NoInlining)]
    static void MiddleFrame() { SpinOnUI(); }

    [MethodImpl(MethodImplOptions.NoInlining)]
    static void SpinOnUI()
    {
        File.WriteAllText("/tmp/sample-ready", "UI chain entered");
        var stop = DateTime.UtcNow.AddSeconds(32);
        while (DateTime.UtcNow < stop && !File.Exists("/tmp/sampled"))
            for (int i = 0; i < 10000; i++) total = unchecked(total + i);
        Console.WriteLine("target left known chain at " + DateTime.UtcNow.ToString("o"));
    }
}
