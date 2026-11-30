using System;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;

internal static class Probe
{
    private static string Hash(string path)
    {
        using (var sha = SHA256.Create())
        using (var stream = File.OpenRead(path))
            return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
    }

    private static void Main(string[] args)
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var release = Path.GetFullPath(args[0]);
        var file = Path.GetFullPath(args[1]);
        AppDomain.CurrentDomain.AssemblyResolve += (sender, e) =>
        {
            string path = Path.Combine(release, new AssemblyName(e.Name).Name + ".dll");
            return File.Exists(path) ? Assembly.LoadFrom(path) : null;
        };
        var dll = Path.Combine(release, "MissionPlanner.Utilities.dll");
        var type = Assembly.LoadFrom(dll).GetType("MissionPlanner.Utilities.DFLogBuffer", true);
        var formatted = type.GetProperty("Item", new[] { typeof(int) });
        var decoded = type.GetProperty("Item", new[] { typeof(long) });
        Console.WriteLine("UTILITIES " + Hash(dll));
        Console.WriteLine("INPUT " + Hash(file) + " length=" + new FileInfo(file).Length);
        Console.WriteLine("TOKENS formatted=0x{0:X8} decoded=0x{1:X8}",
            formatted.GetGetMethod().MetadataToken, decoded.GetGetMethod().MetadataToken);
        using (var buffer = (IDisposable)Activator.CreateInstance(type, file))
        {
            int count = (int)type.GetProperty("Count").GetValue(buffer, null);
            Console.WriteLine("COUNT " + count);
            for (int index = count - 2; index < count; index++)
            {
                Read("formatted", formatted, buffer, index, index);
                Read("decoded", decoded, buffer, index, (long)index);
            }
        }
    }

    private static void Read(string label, PropertyInfo property, object buffer, int index, object key)
    {
        try
        {
            object value = property.GetValue(buffer, new[] { key });
            var item = value as string;
            if (property.PropertyType != typeof(string))
            {
                var raw = property.PropertyType.GetField("raw", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
                var fields = (object[])raw.GetValue(value);
                item = fields == null ? null : string.Join("|", fields);
            }
            Console.WriteLine("{0} {1} {2}", label, index,
                item == null ? "<null>" : Convert.ToBase64String(Encoding.UTF8.GetBytes(item)));
        }
        catch (TargetInvocationException exception)
        {
            Console.WriteLine("{0} {1} ERROR {2}", label, index, exception.InnerException.GetType().FullName);
        }
    }
}
