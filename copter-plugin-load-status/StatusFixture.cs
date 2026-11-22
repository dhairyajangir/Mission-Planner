using System;
using MissionPlanner.Plugin;

// A plain data type in the same assembly requires the optional fixture library.
public sealed class LocalLabel : StatusLabel { }

public sealed class StatusFixture : Plugin
{
    public override string Name { get { return "Status fixture"; } }
    public override string Author { get { return "Local test"; } }
    public override string Version { get { return "1"; } }
    public override bool Init() { Console.WriteLine("CALL Init"); return true; }
    public override bool Loaded() { Console.WriteLine("CALL Loaded"); return true; }
    public override bool Exit() { return true; }
}
