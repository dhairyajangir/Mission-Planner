using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using GMap.NET.WindowsForms;
using MissionPlanner.ArduPilot;
using MissionPlanner.Maps;
using MissionPlanner.Utilities;
using Newtonsoft.Json;

class OverlayReplay
{
    static void Main()
    {
        var items = new List<Locationwp>();
        foreach (string file in new[] { "point0.bin", "point1.bin" })
        {
            var packet = new MAVLink.MAVLinkMessage(File.ReadAllBytes(file));
            var item = (MAVLink.mavlink_mission_item_int_t)packet.data;
            items.Add((Locationwp)item);
        }

        var overlay = new WPOverlay();
        overlay.CreateOverlay(PointLatLngAlt.Zero, items, 0, 0, 1);
        var markers = Enumerable.Select(overlay.overlay.Markers, marker =>
        {
            var rally = marker as GMapMarkerRallyPt;
            var border = marker as GMapMarkerRect;
            return new {
                type = marker.GetType().Name, tag = marker.Tag, lat = marker.Position.Lat,
                lng = marker.Position.Lng, tooltip = marker.ToolTipText,
                alt = rally == null ? (int?)null : rally.Alt,
                inner = border == null ? (int?)null : overlay.overlay.Markers.IndexOf(border.InnerMarker)
            };
        });
        Console.WriteLine("RESULT " + JsonConvert.SerializeObject(new {
            inputs = Enumerable.Select(items, x => new { x.lat, x.lng, x.alt, x.id, x.frame }),
            points = Enumerable.Select(overlay.pointlist, p => new { p.Lat, p.Lng, p.Alt, p.Tag }),
            markers = markers.ToArray()
        }));
    }
}
