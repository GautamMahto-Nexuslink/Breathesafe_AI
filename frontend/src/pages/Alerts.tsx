import * as React from "react";
import { AlertTriangle, Bell, BellRing, CheckCheck, Info, RefreshCw, ShieldAlert, SlidersHorizontal } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/toast";
import { EmptyState, ErrorState, LoadingCards, PageHeader } from "@/components/States";
import { useApi } from "@/hooks/useApi";
import { api, type ApiError } from "@/services/api";
import type { Alert, AlertSettings } from "@/types";
import { relTime } from "@/utils/format";
import { cn } from "@/lib/utils";

const SEV = {
  critical: { icon: ShieldAlert, cls: "border-red-200 bg-red-50", ic: "text-red-600" },
  warning: { icon: AlertTriangle, cls: "border-orange-200 bg-orange-50/60", ic: "text-orange-600" },
  info: { icon: Info, cls: "border-sky-100 bg-sky-50/60", ic: "text-sky-600" },
};

export default function Alerts() {
  const toast = useToast();
  const { data, setData, error, loading, refetch } = useApi<{ alerts: Alert[]; unread_count: number; new_count: number; settings: AlertSettings }>("/api/alerts");
  const [s, setS] = React.useState<AlertSettings | null>(null);
  const [saving, setSaving] = React.useState(false);
  React.useEffect(() => { if (data && !s) setS(data.settings); }, [data, s]);

  const markRead = async (a: Alert) => {
    try { await api(`/api/alerts/${a.id}/read`, { method: "POST" }); setData((d) => d && { ...d, unread_count: Math.max(0, d.unread_count - 1), alerts: d.alerts.map((x) => x.id === a.id ? { ...x, read: true } : x) }); }
    catch (e) { toast({ kind: "error", title: "Couldn't update", description: (e as ApiError).message }); }
  };
  const readAll = async () => {
    try { await api("/api/alerts/read-all", { method: "POST" }); setData((d) => d && { ...d, unread_count: 0, alerts: d.alerts.map((x) => ({ ...x, read: true })) }); }
    catch (e) { toast({ kind: "error", title: "Couldn't update", description: (e as ApiError).message }); }
  };
  const save = async (e: React.FormEvent) => {
    e.preventDefault(); if (!s) return; setSaving(true);
    try { setS(await api<AlertSettings>("/api/alerts/settings", { method: "PUT", body: s })); toast({ kind: "success", title: "Alert settings saved" }); refetch(); }
    catch (err) { toast({ kind: "error", title: "Couldn't save", description: (err as ApiError).message }); }
    finally { setSaving(false); }
  };
  const tog = (label: string, k: keyof AlertSettings, hint: string) => (
    <label className="flex items-center justify-between gap-3 rounded-xl border bg-white p-3">
      <span><span className="block text-sm font-medium">{label}</span><span className="text-xs text-muted-foreground">{hint}</span></span>
      <Switch checked={!!s?.[k]} onCheckedChange={(v) => setS((x) => x && { ...x, [k]: v })} aria-label={label} />
    </label>
  );

  return (
    <div>
      <PageHeader icon={Bell} title="Alert Center" description="In-app alerts based on live conditions, forecasts, your routine and purifier maintenance."
        actions={<><Button variant="outline" onClick={readAll} disabled={!data?.unread_count}><CheckCheck />Mark all read</Button><Button variant="outline" onClick={refetch}><RefreshCw />Check now</Button></>} />
      {error ? <ErrorState message={error} onRetry={refetch} /> : loading && !data ? <LoadingCards count={2} /> : data && (
        <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
          <div className="space-y-3">
            {data.new_count > 0 && <p className="flex items-center gap-2 text-sm font-medium text-teal-700"><BellRing className="h-4 w-4" />{data.new_count} new alert{data.new_count > 1 ? "s" : ""} from the latest check</p>}
            {data.alerts.length === 0 ? <EmptyState icon={Bell} title="No alerts" description="You'll see alerts here when conditions cross your thresholds." /> :
              data.alerts.map((a) => {
                const sv = SEV[a.severity] ?? SEV.info;
                return (
                  <div key={a.id} className={cn("flex gap-3 rounded-2xl border p-4 transition", sv.cls, a.read && "border-slate-200 bg-white opacity-75")}>
                    <sv.icon className={cn("mt-0.5 h-5 w-5 shrink-0", sv.ic)} />
                    <div className="min-w-0 flex-1 text-sm">
                      <div className="flex flex-wrap items-center gap-2"><p className="font-semibold">{a.title}</p>{!a.read && <span className="h-2 w-2 rounded-full bg-red-500" aria-label="unread" />}{a.is_demo_data && <Badge variant="demo">Demo Data</Badge>}</div>
                      <p className="mt-0.5 text-slate-600">{a.message}</p>
                      <p className="mt-1 text-xs text-muted-foreground">{relTime(a.created_at)}</p>
                    </div>
                    {!a.read && <Button size="sm" variant="ghost" onClick={() => markRead(a)}>Mark read</Button>}
                  </div>
                );
              })}
          </div>
          {s && (
            <Card className="h-fit">
              <CardHeader><CardTitle className="flex items-center gap-2"><SlidersHorizontal className="h-4 w-4 text-teal-600" />Alert thresholds</CardTitle><CardDescription>Choose when you want to be notified.</CardDescription></CardHeader>
              <CardContent>
                <form onSubmit={save} className="space-y-3">
                  <div className="grid grid-cols-2 gap-3">
                    <div className="space-y-1.5"><Label htmlFor="aqi">AQI threshold</Label><Input id="aqi" type="number" min={0} max={500} value={s.aqi_threshold} onChange={(e) => setS({ ...s, aqi_threshold: Number(e.target.value) })} /></div>
                    <div className="space-y-1.5"><Label htmlFor="pm">PM2.5 (μg/m³)</Label><Input id="pm" type="number" min={0} step="0.5" value={s.pm25_threshold} onChange={(e) => setS({ ...s, pm25_threshold: Number(e.target.value) })} /></div>
                  </div>
                  <p className="text-xs text-muted-foreground">US EPA: 101 = Unhealthy for Sensitive Groups, 151 = Unhealthy, 201 = Very Unhealthy.</p>
                  {tog("PM2.5 rising", "pm25_rise_alerts", "Sharp increase over 3 hours")}
                  {tog("Forecast worsening", "forecast_alerts", "Big rise expected in next 24h")}
                  {tog("Family alerts", "family_alerts", "Lower threshold (101) if sensitive members")}
                  {tog("Purifier filter reminders", "filter_reminders", "From your Indoor Air assessment")}
                  {tog("Routine reminders", "routine_reminders", "Evening nudge if plan incomplete")}
                  <label className="flex items-center justify-between gap-3 rounded-xl border border-dashed bg-slate-50 p-3 opacity-70">
                    <span><span className="block text-sm font-medium">Email notifications</span><span className="text-xs text-muted-foreground">Optional extension - not enabled in this build</span></span>
                    <Switch checked={false} disabled aria-label="Email notifications (unavailable)" />
                  </label>
                  <Button type="submit" className="w-full" loading={saving}>Save settings</Button>
                </form>
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
