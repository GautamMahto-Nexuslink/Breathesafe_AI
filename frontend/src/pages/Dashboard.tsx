import * as React from "react";
import { motion } from "framer-motion";
import {
  ArrowDownRight, ArrowUpRight, Bot, Clock, CloudFog, Droplets, Map as MapIcon, Minus, RefreshCw, Sparkles, Sun, Thermometer, TrendingDown,
  TrendingUp, Wind,
} from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { AqiGauge, AqiScaleLegend } from "@/components/AqiGauge";
import { DataSourceBadge } from "@/components/DataSourceBadge";
import { CriticalBanner } from "@/components/CriticalBanner";
import { RecommendationCard } from "@/components/RecommendationCard";
import { ExposureCard } from "@/components/ExposureCard";
import { ChartLegend, HistoryChart, HourlyChart } from "@/components/charts/AirCharts";
import { EmptyState, ErrorState, LoadingCards } from "@/components/States";
import { askBreatheAI } from "@/components/ChatWidget";
import { useApi } from "@/hooks/useApi";
import { useAuth } from "@/context/AuthContext";
import { api, type ApiError } from "@/services/api";
import type { Current, DailyRecs, Exposure, Forecast, History, Nearby, Recommendation } from "@/types";
import { fmtHour, fmtTime } from "@/utils/format";

const NearbyMap = React.lazy(() => import("@/components/NearbyMap"));

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

function Tile({ icon: Icon, label, value, unit, sub, tone = "sky" }: { icon: React.ComponentType<{ className?: string }>; label: string; value: React.ReactNode; unit?: string; sub?: React.ReactNode; tone?: "sky" | "teal" | "orange" | "slate" }) {
  const tones = { sky: "bg-sky-50 text-sky-700", teal: "bg-teal-50 text-teal-700", orange: "bg-orange-50 text-orange-700", slate: "bg-slate-100 text-slate-700" };
  return (
    <div className="rounded-2xl border bg-white p-4 shadow-soft">
      <div className="flex items-center gap-2 text-xs font-medium text-muted-foreground"><span className={`rounded-lg p-1.5 ${tones[tone]}`}><Icon className="h-3.5 w-3.5" /></span>{label}</div>
      <p className="mt-2 text-2xl font-bold tabular-nums">{value ?? "—"}{unit && <span className="ml-1 text-xs font-medium text-muted-foreground">{unit}</span>}</p>
      {sub && <div className="mt-0.5 text-xs text-muted-foreground">{sub}</div>}
    </div>
  );
}

const TREND = {
  worsening: { icon: TrendingUp, label: "Worsening next 6h", variant: "danger" as const },
  improving: { icon: TrendingDown, label: "Improving next 6h", variant: "live" as const },
  stable: { icon: Minus, label: "Stable next 6h", variant: "secondary" as const },
  unknown: { icon: Minus, label: "Trend unknown", variant: "secondary" as const },
};

export default function Dashboard() {
  const { user } = useAuth();
  const toast = useToast();
  const cur = useApi<Current>("/api/air-quality/current");
  const fc = useApi<Forecast>("/api/air-quality/forecast?hours=48");
  const hist = useApi<History>("/api/air-quality/history?days=7");
  const recs = useApi<DailyRecs>("/api/recommendations/daily");
  const exp = useApi<Exposure>("/api/air-quality/exposure");
  const near = useApi<Nearby>("/api/air-quality/nearby");
  const [busyRec, setBusyRec] = React.useState<number | null>(null);
  const [regen, setRegen] = React.useState(false);

  const refreshAll = () => { cur.refetch(); fc.refetch(); hist.refetch(); recs.refetch(); exp.refetch(); near.refetch(); };

  const toggleRec = async (r: Recommendation) => {
    setBusyRec(r.id);
    try {
      await api("/api/recommendations/complete", { method: "POST", body: { id: r.id, completed: !r.completed } });
      recs.setData((d) => d && { ...d, completed_count: d.completed_count + (r.completed ? -1 : 1), recommendations: d.recommendations.map((x) => x.id === r.id ? { ...x, completed: !r.completed } : x) });
      if (!r.completed) toast({ kind: "success", title: "Nice work!", description: r.title });
    } catch (e) { toast({ kind: "error", title: "Couldn't update", description: (e as ApiError).message }); }
    finally { setBusyRec(null); }
  };
  const regenerate = async () => {
    setRegen(true);
    try { recs.setData(await api<DailyRecs>("/api/recommendations/regenerate", { method: "POST", timeoutMs: 60000 })); toast({ kind: "success", title: "Recommendations refreshed", description: "Based on the latest conditions." }); }
    catch (e) { toast({ kind: "error", title: "Couldn't regenerate", description: (e as ApiError).message }); }
    finally { setRegen(false); }
  };

  const c = cur.data;
  const trend = TREND[(c?.trend as keyof typeof TREND) ?? "unknown"] ?? TREND.unknown;
  const pastAndNext = React.useMemo(() => {
    if (!c || !fc.data) return [];
    return [...c.last_24h.slice(0, -1), ...fc.data.hourly.slice(0, 25)];
  }, [c, fc.data]);
  const tz = c?.source.timezone_abbreviation ?? c?.source.timezone;
  const recList = recs.data?.recommendations ?? [];
  const pct = recList.length ? Math.round((100 * (recs.data?.completed_count ?? 0)) / recList.length) : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-sm font-medium text-teal-700">{greeting()},</p>
          <h1 className="text-2xl font-bold sm:text-3xl">{user?.name?.split(" ")[0] ?? "there"} 👋</h1>
          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <span>{c?.location.name ?? "Loading location…"}{c?.location.is_default && " (sample location - set yours in Settings)"}</span>
            {c && <DataSourceBadge source={c.source} />}
            {c && <span className="flex items-center gap-1 text-xs"><Clock className="h-3 w-3" />Data for {fmtTime(c.observed_at)} {tz}</span>}
          </div>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={refreshAll}><RefreshCw />Refresh</Button>
          <Button variant="teal" onClick={() => askBreatheAI("Is it safe to go outside today?")}><Bot />Ask Breathe AI</Button>
        </div>
      </div>

      {recs.data?.critical_warning && <CriticalBanner warning={recs.data.critical_warning} />}

      {cur.error ? <ErrorState message={cur.error} onRetry={cur.refetch} /> : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,380px)_1fr]">
          <Card className="overflow-hidden">
            <div className="h-1.5" style={{ background: c?.category?.color ?? "#e2e8f0" }} />
            <CardHeader className="pb-1"><CardTitle>Current Air Quality</CardTitle><CardDescription>{c?.aqi_standard ?? "US EPA AQI"} · higher is worse</CardDescription></CardHeader>
            <CardContent>
              {!c ? <div className="space-y-3 py-4"><Skeleton className="mx-auto h-32 w-56" /><Skeleton className="h-16 w-full" /></div> : (
                <>
                  <AqiGauge aqi={c.aqi} category={c.category} standard={c.aqi_standard} />
                  <div className="mt-2 flex justify-center"><Badge variant={trend.variant}><trend.icon />{trend.label}</Badge></div>
                  <div className="mt-4 space-y-2 rounded-xl bg-slate-50 p-3 text-sm">
                    <p><span className="font-semibold">Health advisory: </span>{c.health_advisory.general}</p>
                    <p className="text-muted-foreground"><span className="font-semibold text-slate-700">Sensitive groups: </span>{c.health_advisory.sensitive}</p>
                  </div>
                  <details className="mt-3 text-xs text-muted-foreground"><summary className="cursor-pointer font-semibold text-slate-600">AQI categories</summary><div className="mt-2"><AqiScaleLegend /></div></details>
                </>
              )}
            </CardContent>
          </Card>
          <div className="grid content-start gap-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <Tile icon={CloudFog} label="PM2.5" value={c?.pollutants.pm2_5} unit="μg/m³" tone="orange"
                sub={c?.pm2_5_change_3h != null && <span className={c.pm2_5_change_3h > 0 ? "text-red-600" : "text-forest-700"}>{c.pm2_5_change_3h > 0 ? <ArrowUpRight className="inline h-3 w-3" /> : <ArrowDownRight className="inline h-3 w-3" />}{Math.abs(c.pm2_5_change_3h)} vs 3h ago</span>} />
              <Tile icon={CloudFog} label="PM10" value={c?.pollutants.pm10} unit="μg/m³" tone="orange" sub="Coarse dust & particles" />
              <Tile icon={Thermometer} label="Temperature" value={c?.weather?.temperature_c} unit="°C" tone="sky" sub={c?.weather?.apparent_temperature_c != null ? `Feels like ${c.weather.apparent_temperature_c}°C` : undefined} />
              <Tile icon={Droplets} label="Humidity" value={c?.weather?.humidity_pct} unit="%" tone="sky" sub={c?.weather && c.weather.humidity_pct != null && c.weather.humidity_pct > 75 ? "High - fog can trap pollution" : undefined} />
              <Tile icon={Wind} label="Wind speed" value={c?.weather?.wind_speed_kmh} unit="km/h" tone="teal" sub={c?.weather?.wind_speed_kmh != null ? (c.weather.wind_speed_kmh < 8 ? "Calm - pollution lingers" : "Helps disperse pollution") : undefined} />
              <Tile icon={Sun} label="Conditions" value={<span className="text-lg">{c?.weather?.description ?? "—"}</span>} tone="slate"
                sub={c ? `NO₂ ${c.pollutants.no2 ?? "—"} · O₃ ${c.pollutants.o3 ?? "—"} μg/m³` : undefined} />
            </div>
            {!c?.weather && c && <p className="text-xs text-amber-700">Weather data is temporarily unavailable.</p>}
            <Card>
              <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 space-y-0">
                <div><CardTitle>Today's Air Quality</CardTitle><CardDescription>Hourly AQI & PM2.5 · times in {tz ?? "local time"}</CardDescription></div>
                {fc.data && <DataSourceBadge source={fc.data.source} compact />}
              </CardHeader>
              <CardContent>
                {fc.error ? <ErrorState message={fc.error} onRetry={fc.refetch} /> : !fc.data || !c ? <Skeleton className="h-60 w-full" /> : (
                  <Tabs defaultValue="around">
                    <TabsList><TabsTrigger value="around">Past 24h + next 24h</TabsTrigger><TabsTrigger value="next">Next 48h forecast</TabsTrigger></TabsList>
                    <TabsContent value="around"><HourlyChart data={pastAndNext} nowTime={c.observed_at} /></TabsContent>
                    <TabsContent value="next"><HourlyChart data={fc.data.hourly} /></TabsContent>
                    <div className="mt-2"><ChartLegend items={[{ label: "AQI (US EPA)", color: "#0a6964" }, { label: "PM2.5 μg/m³", color: "#2563eb", dashed: true }]} /></div>
                  </Tabs>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {fc.data && (
        <div className="grid gap-4 md:grid-cols-2">
          <Card className={fc.data.best_window?.suitable_for_exercise ? "border-forest-200 bg-forest-50/40" : ""}>
            <CardHeader><CardTitle className="flex items-center gap-2"><Sparkles className="h-4 w-4 text-teal-600" />Best outdoor activity window</CardTitle></CardHeader>
            <CardContent>
              {fc.data.best_window ? (
                <div className="space-y-2">
                  <p className="text-2xl font-bold">{fmtHour(fc.data.best_window.start)} – {fmtHour(fc.data.best_window.end)}</p>
                  <div className="flex flex-wrap gap-2">
                    <Badge style={{ background: fc.data.best_window.category.color, color: "#fff", borderColor: "transparent" }}>Avg AQI ≈ {fc.data.best_window.avg_aqi} · {fc.data.best_window.category.label}</Badge>
                    {fc.data.best_window.is_demo && <Badge variant="demo">Demo forecast</Badge>}
                    {!fc.data.best_window.suitable_for_exercise && <Badge variant="warning">Not a safe window</Badge>}
                  </div>
                  <p className="text-sm text-muted-foreground">{fc.data.best_window.note}</p>
                </div>
              ) : <p className="text-sm text-muted-foreground">{fc.data.best_window_unavailable_reason ?? "No reliable forecast window available right now."}</p>}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><TrendingUp className="h-4 w-4 text-orange-600" />Peak pollution expected</CardTitle></CardHeader>
            <CardContent>
              {fc.data.peak_hours.length ? (
                <div className="space-y-2">
                  <div className="flex flex-wrap gap-2">{fc.data.peak_hours.map((p) => <Badge key={p.time} variant="danger">{fmtHour(p.time)} · AQI {Math.round(p.aqi)}</Badge>)}</div>
                  <p className="text-sm text-muted-foreground">Keep windows closed and avoid outdoor exertion around these hours. Max forecast in the next 24h: <b>{fc.data.max_aqi_next_24h != null ? Math.round(fc.data.max_aqi_next_24h) : "—"}</b>.</p>
                </div>
              ) : <p className="text-sm text-muted-foreground">No forecast peaks available.</p>}
            </CardContent>
          </Card>
        </div>
      )}

      <section aria-labelledby="recs-h">
        <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 id="recs-h" className="text-xl font-bold">Today's Recommendations</h2>
            <p className="text-sm text-muted-foreground">Rule-based safety thresholds{recs.data?.ai_personalised ? " + AI-personalised explanations" : ""} · every card explains its impact.</p>
          </div>
          <div className="flex items-center gap-3">
            {recList.length > 0 && <div className="w-36"><p className="mb-1 text-right text-xs text-muted-foreground">{recs.data?.completed_count}/{recList.length} done</p><Progress value={pct} /></div>}
            <Button variant="outline" onClick={regenerate} loading={regen}><RefreshCw />Regenerate</Button>
          </div>
        </div>
        {recs.error ? <ErrorState message={recs.error} onRetry={recs.refetch} /> : recs.loading && !recs.data ? <LoadingCards count={3} /> :
          recList.length === 0 ? <EmptyState title="No recommendations right now" description="Air looks fine and nothing needs your attention." /> : (
            <motion.div layout className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {recList.map((r) => <RecommendationCard key={r.id} rec={r} onToggle={toggleRec} busy={busyRec === r.id} />)}
            </motion.div>
          )}
      </section>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,400px)_1fr]">
        <ExposureCard data={exp.data} loading={exp.loading} onUpdated={(e) => exp.setData(e)} />
        <Card>
          <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 space-y-0">
            <div><CardTitle>Weekly Air Quality Trend</CardTitle><CardDescription>Daily average AQI (bars) and PM2.5 (line), last 7 days</CardDescription></div>
            {hist.data && <DataSourceBadge source={hist.data.source} compact />}
          </CardHeader>
          <CardContent>
            {hist.error ? <ErrorState message={hist.error} onRetry={hist.refetch} /> : !hist.data ? <Skeleton className="h-60 w-full" /> :
              hist.data.daily.length === 0 ? <EmptyState title="No history yet" /> : (
                <>
                  <HistoryChart data={hist.data.daily} />
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                    <ChartLegend items={[{ label: "Avg AQI (colour = category)", color: "#9333ea" }, { label: "Avg PM2.5 μg/m³", color: "#2563eb" }]} />
                    <span className="text-xs text-muted-foreground">7-day avg AQI: <b>{Math.round(hist.data.daily.reduce((s, d) => s + d.avg_aqi, 0) / hist.data.daily.length)}</b></span>
                  </div>
                </>
              )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 space-y-0">
          <div><CardTitle className="flex items-center gap-2"><MapIcon className="h-4 w-4 text-teal-600" />Air quality around you</CardTitle>
            <CardDescription>Modelled AQI at points {near.data?.radius_km ?? 12} km around your area · approximate only</CardDescription></div>
          {near.data && <DataSourceBadge source={near.data.source} compact />}
        </CardHeader>
        <CardContent>
          {near.error ? <ErrorState message={near.error} onRetry={near.refetch} /> : !near.data ? <Skeleton className="h-72 w-full" /> : (
            <div className="grid gap-4 lg:grid-cols-[1fr_260px]">
              <React.Suspense fallback={<Skeleton className="h-72 w-full" />}><NearbyMap points={near.data.points} /></React.Suspense>
              <ul className="grid grid-cols-2 gap-2 text-sm lg:grid-cols-1">
                {near.data.points.map((p) => (
                  <li key={p.label} className="flex items-center justify-between rounded-lg border bg-white px-3 py-1.5">
                    <span className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: p.category?.color }} />{p.label}</span>
                    <b className="tabular-nums">{p.aqi != null ? Math.round(p.aqi) : "—"}</b>
                  </li>
                ))}
              </ul>
              {near.data.source.note && <p className="text-xs text-muted-foreground lg:col-span-2">{near.data.source.note}</p>}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
