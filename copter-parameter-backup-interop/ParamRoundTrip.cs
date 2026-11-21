using System;
using System.Collections;
using System.Globalization;
using System.Linq;
using System.Threading;
using MissionPlanner.Utilities;

public static class ParamRoundTrip
{
    public static void Main(string[] args)
    {
        Thread.CurrentThread.CurrentCulture = CultureInfo.GetCultureInfo(args[0]);
        var first = ParamFile.loadParamFile(args[1]);
        ParamFile.SaveParamFile(args[2], new Hashtable(first));
        var second = ParamFile.loadParamFile(args[2]);
        if (first.Count != second.Count || first.Any(p => !second.ContainsKey(p.Key) || second[p.Key] != p.Value))
            throw new InvalidOperationException("Released import/export changed a retained value");
        Console.WriteLine("roundtrip={0},led={1}", second.Count, second["NTF_LED_BRIGHT"]);
    }
}
