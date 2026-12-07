using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Reflection;
using GDAL;
using OSGeo.OGR;

class VectorProbe
{
    static string Coordinates(double x, double y, double z)
    {
        return String.Format(CultureInfo.InvariantCulture, "{0:R},{1:R},{2:R}", x, y, z);
    }

    static void RecordModules()
    {
        foreach (Assembly asm in AppDomain.CurrentDomain.GetAssemblies())
        {
            if (asm.IsDynamic) continue;
            string name = asm.GetName().Name;
            if (name == "GDAL.NET" || name.EndsWith("_csharp"))
                Console.WriteLine("OBS\tmanaged\t{0}", asm.Location);
        }
        foreach (ProcessModule module in Process.GetCurrentProcess().Modules)
        {
            string name = module.ModuleName.ToLowerInvariant();
            if (name.EndsWith("_wrap.dll") || name == "gdal203.dll" || name == "sqlite3.dll")
                Console.WriteLine("OBS\tnative\t{0}", module.FileName);
        }
    }

    public static int Main(string[] args)
    {
        Console.WriteLine("OBS\tbits\t{0}", IntPtr.Size * 8);
        string stage = "missing file";
        try
        {
            string absent = args[0] + ".missing";
            if (File.Exists(absent)) throw new Exception("Expected absent control file");
            using (var missing = OGR.Open(absent))
                Console.WriteLine("OBS\tmissing_returns_null\t{0}", missing == null);

            if (args.Length == 1)
            {
                stage = "stock startup GDAL constructor";
                Activator.CreateInstance(typeof(OGR).Assembly.GetType("GDAL.GDAL", true));
            }
            stage = "GeoPackage open";
            using (var datasource = OGR.Open(args[0]))
            {
                if (datasource == null) throw new Exception("One-point fixture did not open");
                int points = 0, lines = 0, polygons = 0;
                datasource.NewPoint += delegate(point p) {
                    points++;
                    Console.WriteLine("OBS\tpoint\t{0}", Coordinates(p.x, p.y, p.z));
                };
                datasource.NewLineString += delegate { lines++; };
                datasource.NewPolygon += delegate { polygons++; };
                stage = "GeoPackage processing";
                datasource.Process();
                Console.WriteLine("OBS\tevents\t{0},{1},{2}", points, lines, polygons);
            }
            stage = "GML parse";
            using (Geometry geometry = Ogr.CreateGeometryFromGML(
                "<gml:Point xmlns:gml='http://www.opengis.net/gml'><gml:coordinates>7.25,-3.5</gml:coordinates></gml:Point>"))
            {
                double[] values = new double[3];
                geometry.GetPoint(0, values);
                Console.WriteLine("OBS\tgml\t{0}\t{1}", geometry.GetGeometryName(), Coordinates(values[0], values[1], values[2]));
            }
            RecordModules();
            return 0;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine("Failed at {0}: {1}", stage, ex);
            RecordModules();
            return 1;
        }
    }
}
