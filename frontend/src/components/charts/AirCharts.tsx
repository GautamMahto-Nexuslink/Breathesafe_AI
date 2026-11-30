import { Area, Bar, CartesianGrid, Cell, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { DailyRow, HourPoint } from "@/types";
import { fmtDay, fmtHour } from "@/utils/format";

const catColor = (aqi: number | null) =>
  aqi == null ? "#94a3b8" : aqi <= 50 ? "#16a34a" : aqi <= 100 ? "#ca8a04" : aqi <= 150 ? "#ea580c" : aqi <= 200 ? "#dc2626" : aqi <= 300 ? "#9333ea" : "#7f1d1d";

interface TipProps { active?: boolean; payload?: { payload: Record<string, unknown> }[] }
function HourTip({ active, payload }: TipProps) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload as unknown as HourPoint & { label: string };
  return (
    <div className="rounded-xl border bg-white p-2.5 text-xs shadow-lift">
      <p className="font-semibold">{new Date(d.time + ":00").toLocaleString([], { weekday: "short", hour: "numeric" })}</p>
      <p><span className="inline-block h-2 w-2 rounded-full" style={{ background: catColor(d.aqi) }} /> AQI <b>{d.aqi != null ? Math.round(d.aqi) : "—"}</b></p>
      <p className="text-sky-700">PM2.5 <b>{d.pm2_5 ?? "—"}</b> μg/m³</p>
      {d.pm10 != null && <p className="text-slate-500">PM10 {d.pm10} μg/m³</p>}
    </div>
  );
}

/** Hourly AQI (area) + PM2.5 (line) with thresholds. */
export function HourlyChart({ data, height = 240, nowTime }: { data: HourPoint[]; height?: number; nowTime?: string }) {
  const rows = data.map((d) => ({ ...d, label: fmtHour(d.time), aqi: d.aqi != null ? Math.round(d.aqi) : null }));
  const max = Math.max(160, ...rows.map((r) => r.aqi ?? 0)) + 20;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={rows} margin={{ top: 8, right: 4, left: -18, bottom: 0 }}>
        <defs>
          <linearGradient id="aqiFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#0ca598" stopOpacity={0.35} /><stop offset="100%" stopColor="#0ca598" stopOpacity={0.02} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke="#eef2f6" vertical={false} />
        <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} interval="preserveStartEnd" minTickGap={18} tickLine={false} axisLine={false} />
        <YAxis yAxisId="aqi" domain={[0, max]} tick={{ fontSize: 11, fill: "#64748b" }} tickLine={false} axisLine={false} />
        <YAxis yAxisId="pm" orientation="right" hide />
        <ReferenceLine yAxisId="aqi" y={100} stroke="#ca8a04" strokeDasharray="4 4" label={{ value: "100", fontSize: 10, fill: "#ca8a04", position: "insideTopLeft" }} />
        <ReferenceLine yAxisId="aqi" y={150} stroke="#ea580c" strokeDasharray="4 4" label={{ value: "150", fontSize: 10, fill: "#ea580c", position: "insideTopLeft" }} />
        {max > 200 && <ReferenceLine yAxisId="aqi" y={200} stroke="#dc2626" strokeDasharray="4 4" label={{ value: "200", fontSize: 10, fill: "#dc2626", position: "insideTopLeft" }} />}
        {nowTime && <ReferenceLine yAxisId="aqi" x={fmtHour(nowTime)} stroke="#0f172a" strokeDasharray="2 3" label={{ value: "now", fontSize: 10, position: "top" }} />}
        <Tooltip content={<HourTip />} />
        <Area yAxisId="aqi" type="monotone" dataKey="aqi" stroke="#0a6964" strokeWidth={2.5} fill="url(#aqiFill)" name="AQI" dot={false} activeDot={{ r: 4 }} />
        <Line yAxisId="pm" type="monotone" dataKey="pm2_5" stroke="#2563eb" strokeWidth={1.5} dot={false} strokeDasharray="5 3" name="PM2.5" />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

function DayTip({ active, payload }: TipProps) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload as unknown as DailyRow;
  return (
    <div className="rounded-xl border bg-white p-2.5 text-xs shadow-lift">
      <p className="font-semibold">{fmtDay(d.date)}</p>
      <p>Avg AQI <b>{d.avg_aqi}</b> ({d.category.label})</p>
      <p>Range {d.min_aqi}–{d.max_aqi}</p>
      <p className="text-sky-700">Avg PM2.5 <b>{d.avg_pm2_5}</b> μg/m³</p>
      {d.hours < 24 && <p className="text-muted-foreground">{d.hours} hours of data</p>}
    </div>
  );
}

/** 7-day average AQI bars (category-coloured) + avg PM2.5 line. */
export function HistoryChart({ data, height = 240 }: { data: DailyRow[]; height?: number }) {
  const rows = data.map((d) => ({ ...d, label: fmtDay(d.date) }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={rows} margin={{ top: 8, right: 4, left: -18, bottom: 0 }}>
        <CartesianGrid stroke="#eef2f6" vertical={false} />
        <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} tickLine={false} axisLine={false} />
        <YAxis tick={{ fontSize: 11, fill: "#64748b" }} tickLine={false} axisLine={false} />
        <Tooltip content={<DayTip />} cursor={{ fill: "#f1f5f9" }} />
        <Bar dataKey="avg_aqi" radius={[8, 8, 0, 0]} maxBarSize={42} name="Avg AQI">
          {rows.map((r) => <Cell key={r.date} fill={catColor(r.avg_aqi)} fillOpacity={0.85} />)}
        </Bar>
        <Line type="monotone" dataKey="avg_pm2_5" stroke="#2563eb" strokeWidth={2} dot={{ r: 3 }} name="Avg PM2.5" />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function ChartLegend({ items }: { items: { label: string; color: string; dashed?: boolean }[] }) {
  return (
    <div className="flex flex-wrap gap-3 text-xs text-muted-foreground">
      {items.map((i) => (
        <span key={i.label} className="flex items-center gap-1.5">
          <span className="h-0.5 w-4" style={{ background: i.dashed ? `repeating-linear-gradient(90deg, ${i.color} 0 4px, transparent 4px 7px)` : i.color }} />
          {i.label}
        </span>
      ))}
    </div>
  );
}

export { catColor };
