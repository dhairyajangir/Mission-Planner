using System;
using System.IO;
using System.Linq;
using System.Reflection;
using log4net.Appender;
using log4net.Config;
using MissionPlanner.Plugin;

class StatusProbe
{
    static void Main(string[] args)
    {
        var file = Path.GetFullPath("plugins/StatusFixture.dll");
        var events = new MemoryAppender();
        BasicConfigurator.Configure(events);
        if (args[0] == "disabled")
            PluginLoader.DisabledPluginNames.Add("statusfixture.dll");

        PluginLoader.Load(file);
        Console.WriteLine("STATE pending=" + PluginLoader.LoadingPlugins.Count);
        typeof(PluginLoader).GetMethod("PluginInit", BindingFlags.Static | BindingFlags.NonPublic).Invoke(null, null);
        Console.WriteLine("STATE active=" + string.Join(",", PluginLoader.Plugins.Select(p => p.Name)));
        Console.WriteLine("STATE loaded=" + AppDomain.CurrentDomain.GetAssemblies().Any(a => a.GetName().Name == "StatusFixture"));
        Console.WriteLine("STATE errorInfo=" + PluginLoader.ErrorInfo.Count);
        foreach (var entry in events.GetEvents())
        {
            if (entry.LoggerName != typeof(PluginLoader).FullName) continue;
            // Preserve the message text and exception identity. Normalize only the random path and elapsed time.
            string message = entry.RenderedMessage.Replace(file, "<fixture>");
            if (message.StartsWith("Plugin Load <fixture> time ")) message = "Plugin Load <fixture> time <elapsed>";
            var exception = entry.ExceptionObject;
            string detail = exception == null ? "" : " | " + exception.GetType().Name + ": " + exception.Message;
            Console.WriteLine("LOG " + entry.Level.Name + " " + message + detail);
        }
    }
}
