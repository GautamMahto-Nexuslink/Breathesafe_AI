import { CircleMarker, MapContainer, TileLayer, Tooltip } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import type { NearbyPoint } from "@/types";
import { catColor } from "@/components/charts/AirCharts";

/** OpenStreetMap view of modelled AQI around the user's area (approximate area only). */
export default function NearbyMap({ points, height = 300 }: { points: NearbyPoint[]; height?: number }) {
  const centre = points.find((p) => p.label === "Centre") ?? points[0];
  if (!centre) return null;
  return (
    <div style={{ height }} className="overflow-hidden rounded-xl border">
      <MapContainer center={[centre.latitude, centre.longitude]} zoom={10} scrollWheelZoom={false} style={{ height: "100%", width: "100%" }}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        {points.map((p) => (
          <CircleMarker key={p.label} center={[p.latitude, p.longitude]} radius={p.label === "Centre" ? 16 : 12}
            pathOptions={{ color: "#fff", weight: 2, fillColor: catColor(p.aqi), fillOpacity: 0.85 }}>
            <Tooltip direction="top" offset={[0, -8]}>
              <div className="text-xs"><b>{p.label}</b>{p.distance_km ? ` · ${p.distance_km} km` : ""}<br />AQI {p.aqi != null ? Math.round(p.aqi) : "—"} · PM2.5 {p.pm2_5 ?? "—"} μg/m³</div>
            </Tooltip>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}
