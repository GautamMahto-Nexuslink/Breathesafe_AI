import { motion } from "framer-motion";
import type { Category } from "@/types";

const SEGMENTS = [
  { max: 50, color: "#16a34a" }, { max: 100, color: "#ca8a04" }, { max: 150, color: "#ea580c" },
  { max: 200, color: "#dc2626" }, { max: 300, color: "#9333ea" }, { max: 500, color: "#7f1d1d" },
];
// Map AQI to a 0..1 position with equal visual width per category (more readable than linear 0-500).
function pos(aqi: number) {
  let prev = 0;
  for (let i = 0; i < SEGMENTS.length; i++) {
    const s = SEGMENTS[i];
    if (aqi <= s.max) return (i + (aqi - prev) / (s.max - prev)) / SEGMENTS.length;
    prev = s.max;
  }
  return 1;
}
function arc(cx: number, cy: number, r: number, a0: number, a1: number) {
  const p = (a: number) => [cx + r * Math.cos(Math.PI * (1 - a)), cy - r * Math.sin(Math.PI * (1 - a))];
  const [x0, y0] = p(a0);
  const [x1, y1] = p(a1);
  return `M ${x0} ${y0} A ${r} ${r} 0 0 1 ${x1} ${y1}`;
}

export function AqiGauge({ aqi, category, size = 260, standard = "US EPA AQI" }: { aqi: number | null; category: Category | null; size?: number; standard?: string }) {
  const p = aqi == null ? 0 : pos(aqi);
  const angle = -90 + p * 180;
  return (
    <div className="relative mx-auto" style={{ width: size, maxWidth: "100%" }}>
      <svg viewBox="0 0 200 118" className="w-full" role="img" aria-label={`AQI ${aqi ?? "unavailable"} ${category?.label ?? ""}`}>
        {SEGMENTS.map((s, i) => (
          <path key={s.max} d={arc(100, 100, 80, i / 6 + 0.004, (i + 1) / 6 - 0.004)} stroke={s.color} strokeWidth="14" fill="none" strokeLinecap="butt" opacity={aqi != null && pos(aqi) >= i / 6 ? 1 : 0.25} />
        ))}
        <motion.g initial={{ rotate: -90 }} animate={{ rotate: angle }} transition={{ type: "spring", stiffness: 60, damping: 14 }} style={{ originX: "100px", originY: "100px" }}>
          <line x1="100" y1="100" x2="100" y2="34" stroke="#0f172a" strokeWidth="3" strokeLinecap="round" />
        </motion.g>
        <circle cx="100" cy="100" r="7" fill="#0f172a" />
        <circle cx="100" cy="100" r="3" fill="#fff" />
      </svg>
      <div className="-mt-3 text-center">
        <div className="text-5xl font-extrabold tabular-nums" style={{ color: category?.color ?? "#64748b" }}>{aqi ?? "—"}</div>
        <div className="mt-1 text-sm font-semibold" style={{ color: category?.color }}>{category?.label ?? "Unavailable"}</div>
        <div className="mt-0.5 text-[11px] uppercase tracking-wider text-muted-foreground">{standard}</div>
      </div>
    </div>
  );
}

export function AqiScaleLegend() {
  const items = [["Good", "0–50", "#16a34a"], ["Moderate", "51–100", "#ca8a04"], ["Unhealthy for Sensitive Groups", "101–150", "#ea580c"],
    ["Unhealthy", "151–200", "#dc2626"], ["Very Unhealthy", "201–300", "#9333ea"], ["Hazardous", "301+", "#7f1d1d"]];
  return (
    <ul className="grid grid-cols-2 gap-x-3 gap-y-1.5 text-xs sm:grid-cols-3">
      {items.map(([l, r, c]) => (
        <li key={l} className="flex items-center gap-2"><span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: c }} /><span className="truncate">{l}</span><span className="ml-auto text-muted-foreground tabular-nums">{r}</span></li>
      ))}
    </ul>
  );
}
