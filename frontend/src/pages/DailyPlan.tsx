import * as React from "react";
import { motion } from "framer-motion";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Bike, Bookmark, Bus, CalendarCheck, Check, Dumbbell, Eye, Home, Pencil, Plus, RefreshCw, Sparkles, Trash2, Users } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Input, Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";
import { ErrorState, LoadingCards, PageHeader } from "@/components/States";
import { useApi } from "@/hooks/useApi";
import { api, type ApiError } from "@/services/api";
import type { Plan, PlanItem } from "@/types";
import { fmt12, fmtDay, fmtHour } from "@/utils/format";
import { cn } from "@/lib/utils";

const CAT_ICON: Record<string, React.ComponentType<{ className?: string }>> = {
  check: Eye, exercise: Dumbbell, transport: Bus, indoor: Home, outdoor: Bike, family: Users, custom: Bookmark,
};

function ItemDialog({ item, open, onOpenChange, onSave }: { item: Partial<PlanItem> | null; open: boolean; onOpenChange: (o: boolean) => void; onSave: (v: { time: string; title: string; description: string }) => Promise<void> }) {
  const [v, setV] = React.useState({ time: "", title: "", description: "" });
  const [busy, setBusy] = React.useState(false);
  React.useEffect(() => { setV({ time: item?.time ?? "18:00", title: item?.title ?? "", description: item?.description ?? "" }); }, [item, open]);
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>{item?.id ? "Edit activity" : "Add an activity"}</DialogTitle><DialogDescription>Your edits are kept when the plan regenerates.</DialogDescription></DialogHeader>
        <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); setBusy(true); try { await onSave(v); onOpenChange(false); } finally { setBusy(false); } }}>
          <div className="grid gap-3 sm:grid-cols-[120px_1fr]">
            <div className="space-y-1.5"><Label htmlFor="t">Time</Label><Input id="t" type="time" required value={v.time} onChange={(e) => setV({ ...v, time: e.target.value })} /></div>
            <div className="space-y-1.5"><Label htmlFor="ti">Title</Label><Input id="ti" required maxLength={200} value={v.title} onChange={(e) => setV({ ...v, title: e.target.value })} /></div>
          </div>
          <div className="space-y-1.5"><Label htmlFor="d">Details (optional)</Label><Textarea id="d" maxLength={1000} value={v.description} onChange={(e) => setV({ ...v, description: e.target.value })} /></div>
          <Button type="submit" className="w-full" loading={busy} disabled={!v.title.trim() || !v.time}>Save</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default function DailyPlan() {
  const toast = useToast();
  const { data, setData, error, loading, refetch } = useApi<{ plan: Plan; has_template?: boolean }>("/api/daily-plan");
  const progress = useApi<{ days: { date: string; completed: number; total: number; pct: number }[] }>("/api/daily-plan/progress?days=7");
  const [busy, setBusy] = React.useState<string | null>(null);
  const [editing, setEditing] = React.useState<Partial<PlanItem> | null>(null);
  const [dialog, setDialog] = React.useState(false);
  const plan = data?.plan;

  const run = async (key: string, fn: () => Promise<{ plan: Plan }>, ok?: string) => {
    setBusy(key);
    try { const r = await fn(); setData((d) => ({ ...(d ?? {}), plan: r.plan })); if (ok) toast({ kind: "success", title: ok }); progress.refetch(); }
    catch (e) { toast({ kind: "error", title: "Something went wrong", description: (e as ApiError).message }); }
    finally { setBusy(null); }
  };
  const toggle = (i: PlanItem) => run(`t${i.id}`, () => api(`/api/daily-plan/${i.id}`, { method: "PUT", body: { completed: !i.completed } }));
  const regenerate = () => run("regen", () => api("/api/daily-plan/generate", { method: "POST", timeoutMs: 60000 }), "Plan regenerated from the latest forecast");
  const remove = (i: PlanItem) => run(`d${i.id}`, () => api(`/api/daily-plan/items/${i.id}`, { method: "DELETE" }), "Activity removed");
  const saveItem = async (v: { time: string; title: string; description: string }) => {
    if (editing?.id) await run("save", () => api(`/api/daily-plan/${editing.id}`, { method: "PUT", body: { time: v.time, title: v.title, description: v.description || null } }), "Activity updated");
    else await run("save", () => api("/api/daily-plan/items", { method: "POST", body: { time: v.time, title: v.title, description: v.description || null } }), "Activity added");
  };
  const saveTemplate = async () => {
    setBusy("tpl");
    try { const r = await api<{ saved_items: number }>("/api/daily-plan/save-template", { method: "POST" }); toast({ kind: "success", title: "Routine saved", description: r.saved_items ? `${r.saved_items} of your own activities will be added to future plans.` : "Add or edit activities first - those are what get saved." }); }
    catch (e) { toast({ kind: "error", title: "Couldn't save routine", description: (e as ApiError).message }); }
    finally { setBusy(null); }
  };

  const nowHHMM = new Date().toTimeString().slice(0, 5);
  return (
    <div>
      <PageHeader icon={CalendarCheck} title="My Daily Air-Safe Plan" description="A schedule that adapts to today's real air quality and your routine."
        actions={<>
          <Button variant="outline" onClick={saveTemplate} loading={busy === "tpl"}><Bookmark />Save as my routine</Button>
          <Button variant="outline" onClick={() => { setEditing({}); setDialog(true); }}><Plus />Add activity</Button>
          <Button onClick={regenerate} loading={busy === "regen"}><RefreshCw />Regenerate</Button>
        </>} />
      {error ? <ErrorState message={error} onRetry={refetch} /> : loading && !plan ? <LoadingCards count={2} /> : plan && (
        <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
          <div className="space-y-4">
            <Card className="bg-gradient-to-br from-forest-700 to-teal-700 text-white">
              <CardContent className="p-5">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className="border-white/20 bg-white/15 text-white">{fmtDay(plan.date)}</Badge>
                  <Badge className="border-white/20 bg-white/15 text-white" style={{ background: plan.conditions.category?.color }}>AQI {plan.conditions.aqi} · {plan.conditions.category?.label}</Badge>
                  {plan.ai_enhanced && <Badge className="border-white/20 bg-white/15 text-white"><Sparkles />AI summary</Badge>}
                  {plan.is_demo_data && <Badge variant="demo">Demo Data</Badge>}
                </div>
                <p className="mt-3 text-lg font-semibold leading-snug">{plan.summary}</p>
                <p className="mt-2 text-xs text-teal-100">Generated from {plan.conditions.source} at {new Date(plan.generated_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}. {plan.conditions.best_window ? `Forecast cleanest window: ${fmtHour(plan.conditions.best_window.start)}–${fmtHour(plan.conditions.best_window.end)} (AQI ≈ ${plan.conditions.best_window.avg_aqi}).` : ""}</p>
              </CardContent>
            </Card>
            <ol className="relative space-y-3 border-l-2 border-dashed border-teal-200 pl-5 sm:pl-6">
              {plan.items.map((i, idx) => {
                const Icon = CAT_ICON[i.category] ?? Bookmark;
                const past = i.time < nowHHMM;
                return (
                  <motion.li key={i.id} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: idx * 0.03 }} className="relative">
                    <span className={cn("absolute -left-[31px] top-4 flex h-5 w-5 items-center justify-center rounded-full border-2 sm:-left-[35px]", i.completed ? "border-forest-600 bg-forest-600 text-white" : "border-teal-300 bg-white")}>{i.completed && <Check className="h-3 w-3" />}</span>
                    <div className={cn("rounded-2xl border bg-white p-4 shadow-soft transition", i.completed && "bg-forest-50/50")}>
                      <div className="flex items-start gap-3">
                        <div className="w-16 shrink-0 pt-0.5 text-sm font-bold tabular-nums text-teal-700">{fmt12(i.time)}</div>
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <Icon className="h-4 w-4 text-slate-500" />
                            <h3 className={cn("font-semibold", i.completed && "text-slate-500 line-through")}>{i.title}</h3>
                            {i.user_edited && <Badge variant="outline" className="text-[10px]">yours</Badge>}
                            {past && !i.completed && <Badge variant="secondary" className="text-[10px]">earlier today</Badge>}
                          </div>
                          {i.description && <p className="mt-1 text-sm text-muted-foreground">{i.description}</p>}
                          {i.reason && <p className="mt-1.5 text-xs text-teal-800"><span className="font-semibold">Why: </span>{i.reason}</p>}
                        </div>
                      </div>
                      <div className="mt-3 flex flex-wrap gap-2 sm:pl-[76px]">
                        <Button size="sm" variant={i.completed ? "secondary" : "default"} onClick={() => toggle(i)} loading={busy === `t${i.id}`} aria-pressed={i.completed}><Check />{i.completed ? "Completed" : "Mark complete"}</Button>
                        <Button size="sm" variant="ghost" onClick={() => { setEditing(i); setDialog(true); }}><Pencil />Edit</Button>
                        <Button size="sm" variant="ghost" className="text-red-600 hover:bg-red-50 hover:text-red-700" onClick={() => remove(i)} loading={busy === `d${i.id}`}><Trash2 />Remove</Button>
                      </div>
                    </div>
                  </motion.li>
                );
              })}
            </ol>
          </div>
          <div className="space-y-4">
            <Card>
              <CardHeader><CardTitle>Today's progress</CardTitle><CardDescription>{plan.progress.completed} of {plan.progress.total} actions completed</CardDescription></CardHeader>
              <CardContent><p className="mb-2 text-3xl font-extrabold text-forest-700">{plan.progress.pct}%</p><Progress value={plan.progress.pct} /></CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Routine completion</CardTitle><CardDescription>Last 7 days</CardDescription></CardHeader>
              <CardContent>
                {progress.data ? (
                  <ResponsiveContainer width="100%" height={170}>
                    <BarChart data={progress.data.days.map((d) => ({ ...d, label: fmtDay(d.date).split(",")[0] }))} margin={{ left: -24, right: 4, top: 4 }}>
                      <XAxis dataKey="label" tick={{ fontSize: 10, fill: "#64748b" }} tickLine={false} axisLine={false} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "#64748b" }} tickLine={false} axisLine={false} unit="%" />
                      <Tooltip formatter={(v: number) => [`${v}%`, "Completed"]} cursor={{ fill: "#f1f5f9" }} />
                      <Bar dataKey="pct" fill="#0ca598" radius={[6, 6, 0, 0]} maxBarSize={28} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : <p className="text-sm text-muted-foreground">Loading…</p>}
              </CardContent>
            </Card>
            <Card className="bg-slate-50">
              <CardContent className="space-y-2 p-5 text-sm text-muted-foreground">
                <p className="font-semibold text-slate-800">How this plan adapts</p>
                <p>Exercise moves indoors when AQI exceeds 150; ventilation is scheduled only for hours forecast at Moderate or better; outdoor windows come from the hourly forecast.</p>
                <p>Items you add or edit are kept on regeneration. "Save as my routine" adds them to future days.</p>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
      <ItemDialog item={editing} open={dialog} onOpenChange={setDialog} onSave={saveItem} />
    </div>
  );
}
