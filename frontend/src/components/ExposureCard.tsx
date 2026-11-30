import * as React from "react";
import { Activity, Info, PencilLine } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Input, Select } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import { useToast } from "@/components/ui/toast";
import { Skeleton } from "@/components/ui/skeleton";
import { api, ApiError } from "@/services/api";
import type { Exposure } from "@/types";
import { MODE_LABELS } from "@/utils/format";

const LEVEL = {
  low: { label: "Low", color: "bg-forest-500", text: "text-forest-700" },
  moderate: { label: "Moderate", color: "bg-amber-500", text: "text-amber-700" },
  high: { label: "High", color: "bg-orange-500", text: "text-orange-700" },
  very_high: { label: "Very high", color: "bg-red-600", text: "text-red-700" },
} as Record<string, { label: string; color: string; text: string }>;

export function ExposureCard({ data, loading, onUpdated }: { data: Exposure | null; loading: boolean; onUpdated: (e: Exposure) => void }) {
  const toast = useToast();
  const [open, setOpen] = React.useState(false);
  const [saving, setSaving] = React.useState(false);
  const [form, setForm] = React.useState({ outdoor_minutes: 60, outdoor_exercise_minutes: 0, commute_minutes: 60, commute_mode: "bus", wore_respirator: false, purifier_hours: 0 });
  React.useEffect(() => { if (data?.inputs) setForm({ ...data.inputs }); }, [data]);

  const save = async (e: React.FormEvent) => {
    e.preventDefault(); setSaving(true);
    try { onUpdated(await api<Exposure>("/api/air-quality/exposure/log", { method: "POST", body: form })); setOpen(false); toast({ kind: "success", title: "Activities logged", description: "Your exposure estimate was updated." }); }
    catch (err) { toast({ kind: "error", title: "Couldn't save", description: (err as ApiError).message }); }
    finally { setSaving(false); }
  };
  const lv = data ? LEVEL[data.level] ?? LEVEL.moderate : null;
  const num = (k: keyof typeof form) => ({ value: form[k] as number, onChange: (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: Math.max(0, Number(e.target.value) || 0) }) });

  return (
    <Card className="h-full">
      <CardHeader className="flex-row items-start justify-between space-y-0">
        <div><CardTitle className="flex items-center gap-2"><Activity className="h-4 w-4 text-teal-600" />Pollution Exposure Score</CardTitle>
          <CardDescription>Estimated indicator for today</CardDescription></div>
        <Dialog open={open} onOpenChange={setOpen}>
          <DialogTrigger asChild><Button size="sm" variant="outline"><PencilLine />Log today</Button></DialogTrigger>
          <DialogContent>
            <DialogHeader><DialogTitle>Log today's activities</DialogTitle><DialogDescription>Used only to estimate your exposure indicator.</DialogDescription></DialogHeader>
            <form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
              <div className="grid gap-1.5"><Label htmlFor="om">Time outdoors (min)</Label><Input id="om" type="number" min={0} max={1440} {...num("outdoor_minutes")} /></div>
              <div className="grid gap-1.5"><Label htmlFor="oe">…of which exercise (min)</Label><Input id="oe" type="number" min={0} max={1440} {...num("outdoor_exercise_minutes")} /></div>
              <div className="grid gap-1.5"><Label htmlFor="cm">Commute time (min)</Label><Input id="cm" type="number" min={0} max={1440} {...num("commute_minutes")} /></div>
              <div className="grid gap-1.5"><Label htmlFor="mode">Commute mode</Label>
                <Select id="mode" value={form.commute_mode} onChange={(e) => setForm({ ...form, commute_mode: e.target.value })}>
                  {Object.entries(MODE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </Select></div>
              <div className="grid gap-1.5"><Label htmlFor="ph">Purifier running (hours)</Label><Input id="ph" type="number" min={0} max={24} {...num("purifier_hours")} /></div>
              <div className="flex items-center gap-3 pt-6"><Switch id="resp" checked={form.wore_respirator} onCheckedChange={(v) => setForm({ ...form, wore_respirator: v })} /><Label htmlFor="resp">Wore N95/FFP2 outdoors</Label></div>
              <div className="sm:col-span-2"><Button type="submit" className="w-full" loading={saving}>Update estimate</Button></div>
            </form>
          </DialogContent>
        </Dialog>
      </CardHeader>
      <CardContent>
        {loading && !data ? <div className="space-y-3"><Skeleton className="h-10 w-24" /><Skeleton className="h-2 w-full" /><Skeleton className="h-3 w-3/4" /></div> :
          !data || !data.available ? <p className="text-sm text-muted-foreground">{data?.reason ?? "Exposure estimate unavailable."}</p> : (
            <div className="space-y-3">
              <div className="flex items-end gap-3">
                <span className={`text-4xl font-extrabold tabular-nums ${lv?.text}`}>{data.score}</span>
                <span className="pb-1 text-sm text-muted-foreground">/ 100</span>
                <Badge variant={data.level === "low" ? "live" : data.level === "moderate" ? "info" : "danger"} className="mb-1.5 ml-auto">{lv?.label}</Badge>
              </div>
              <Progress value={data.score} indicatorClassName={lv?.color} />
              <p className="text-sm text-muted-foreground">Exposure-weighted PM2.5 ≈ <b className="text-slate-800">{data.exposure_weighted_pm2_5} μg/m³</b> (outdoor average {data.ambient_pm2_5_avg}). WHO 24-h guideline: 15.</p>
              <div className="space-y-1.5">
                {data.breakdown.map((b) => (
                  <div key={b.label} className="flex items-center gap-2 text-xs">
                    <span className="w-40 truncate text-slate-600">{b.label}</span>
                    <div className="h-1.5 flex-1 rounded-full bg-slate-100"><div className="h-1.5 rounded-full bg-teal-500" style={{ width: `${b.share_pct}%` }} /></div>
                    <span className="w-10 text-right tabular-nums text-slate-500">{b.share_pct}%</span>
                  </div>
                ))}
              </div>
              {!data.based_on_reported_activities && <p className="text-xs text-amber-700">Based on your profile defaults - log today's activities for a better estimate.</p>}
              <p className="flex gap-1.5 rounded-lg bg-slate-50 p-2 text-[11px] leading-snug text-slate-500"><Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />{data.disclaimer}</p>
            </div>
          )}
      </CardContent>
    </Card>
  );
}
