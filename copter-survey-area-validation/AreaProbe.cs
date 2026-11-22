using System;
using System.Collections.Generic;
using System.Globalization;
using System.Threading;
using System.Reflection;
using System.Runtime.Serialization;
using MissionPlanner.Utilities;

public static class AreaProbe
{
    static PointLatLngAlt Point(double east, double north)
    {
        // Synthetic offsets in metres about a nominal WGS84 origin. No site or external map input.
        return new PointLatLngAlt(1.0 + north / 111320.0, 3.0 + east / 111320.0, 0, "");
    }

    static int GridCount(List<PointLatLngAlt> input)
    {
        var copy = new List<PointLatLngAlt>(input);
        return Grid.CreateGrid(copy, 100, 40, 40, 0, 0, 0,
            Grid.StartPosition.BottomLeft, false, 0, 0, 0, input[0], true).Count;
    }

    public static void Main()
    {
        Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        var type = Assembly.LoadFrom("MissionPlanner.exe").GetType("MissionPlanner.Grid.GridUI", true);
        var calc = type.GetMethod("calcpolygonarea", BindingFlags.Instance | BindingFlags.NonPublic);
        // The nonempty path only accesses its List argument. Do not initialize a GUI or map host.
        var instance = FormatterServices.GetUninitializedObject(type);
        GC.SuppressFinalize(instance);
        foreach (bool rectangle in new [] { false, true })
        foreach (bool closed in new [] { false, true })
        {
            var points = new List<PointLatLngAlt> { Point(0,0), Point(200,0) };
            if (rectangle)
                points.AddRange(new [] { Point(200,160), Point(0,160) });
            if (closed)
                points.Add(points[0]);
            var original = points.ToArray();
            int gridBefore = GridCount(points);
            var iterator = points.GetEnumerator();
            double area = (double)calc.Invoke(instance, new object[] { points });
            bool invalidated = false;
            try { iterator.MoveNext(); } catch (InvalidOperationException) { invalidated = true; }
            bool prefix = points.Count <= original.Length;
            for (int i = 0; prefix && i < points.Count; i++)
                prefix = Object.ReferenceEquals(points[i], original[i]);
            int after = points.Count;
            int gridAfter = GridCount(points);
            double second = (double)calc.Invoke(instance, new object[] { points });
            Console.WriteLine("CASE\t{0}\t{1}\t{2}\t{3}\t{4:R}\t{5:R}\t{6}\t{7}\t{8}\t{9}\t{10}",
                rectangle ? "rectangle" : "line", closed ? "closed" : "open", original.Length,
                after, area, second, invalidated, prefix, gridBefore, gridAfter, points.Count);
        }
    }
}
