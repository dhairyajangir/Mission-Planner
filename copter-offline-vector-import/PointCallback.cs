using System;
using System.Globalization;
using System.Reflection;
using System.Runtime.Serialization;
using GDAL;
using GMap.NET.WindowsForms;
using MissionPlanner.GCSViews;
using MissionPlanner.Utilities;

class PointCallback
{
    [STAThread]
    static void Main(string[] files)
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var planner = (FlightPlanner)FormatterServices.GetUninitializedObject(typeof(FlightPlanner));
        planner.kmlpolygonsoverlay = new GMapOverlay("PLAN fixture");
        FlightData.kmlpolygons = new GMapOverlay("DATA fixture");

        var callback = typeof(FlightPlanner).Module.ResolveMethod(0x06000c54) as MethodInfo;
        if (callback == null || callback.DeclaringType != typeof(FlightPlanner))
            throw new InvalidOperationException("The pinned PLAN callback is missing.");
        var onPoint = (OGR.singlepoint)Delegate.CreateDelegate(typeof(OGR.singlepoint), planner, callback);

        new GDAL.GDAL();
        using (var reader = OGR.Open(files[0]))
        {
            reader.NewPoint += onPoint;
            Console.WriteLine("before\t{0}\t{1}", planner.kmlpolygonsoverlay.Markers.Count,
                              FlightData.kmlpolygons.Markers.Count);
            reader.Process();
        }
        var plan = planner.kmlpolygonsoverlay.Markers;
        var data = FlightData.kmlpolygons.Markers;
        Console.WriteLine("after\t{0}\t{1}", plan.Count, data.Count);
        Console.WriteLine("marker\t{0}\t{1:R}\t{2:R}\t{3}", plan[0].GetType().Name,
                          plan[0].Position.Lat, plan[0].Position.Lng, Object.ReferenceEquals(plan[0], data[0]));
        var xy = new double[] { 12.5, -7.25, 0 };
        var constructed = new PointLatLngAlt(xy);
        PointLatLngAlt converted = xy;
        Console.WriteLine("constructor\t{0:R}\t{1:R}", constructed.Lat, constructed.Lng);
        Console.WriteLine("implicit_array\t{0:R}\t{1:R}", converted.Lat, converted.Lng);
    }
}
