using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using MissionPlanner;

public static class StatusHistory
{
    public static void Main(string[] args)
    {
        var settings = Assembly.LoadFrom("MissionPlanner.Utilities.dll").GetType("MissionPlanner.Utilities.Settings", true);
        var profile = Path.GetFullPath("profile");
        Directory.CreateDirectory(Path.Combine(profile, "Mission Planner"));
        settings.GetField("CustomUserDataDirectory").SetValue(null, profile);
        var port = new MAVLinkInterface();
        using (var stream = File.OpenRead(args[0]))
        using (var reader = new BinaryReader(stream))
        using (var writer = new StreamWriter(args[1], false, new UTF8Encoding(false)))
        {
            port.logplaybackfile = reader;
            port.logreadmode = true;
            port.sysidcurrent = 1;
            port.compidcurrent = 1;
            int packets = 0;
            while (stream.Position < stream.Length)
            {
                var pos = stream.Position;
                var packet = port.readPacket();
                if (packet.Length == 0 || stream.Position <= pos)
                    throw new InvalidDataException("No valid frame at " + pos);
                packets++;
            }
            writer.WriteLine("packets\t" + packets);
            writer.WriteLine("selected\t" + port.sysidcurrent + ":" + port.compidcurrent);
            foreach (var state in port.MAVlist.OrderBy(s => s.sysid).ThenBy(s => s.compid))
                foreach (var message in state.cs.messages)
                    writer.WriteLine(state.sysid + ":" + state.compid + "\t" + message.Item2);
        }
    }
}
