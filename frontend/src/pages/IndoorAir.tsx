import * as React from "react";
import { AlertTriangle, BadgeCheck, Calculator, ClipboardList, Filter, Home, Plus, Sprout, Trash2, Wind } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, Select } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { EmptyState, ErrorState, LoadingCards, PageHeader } from "@/components/States";
import { useApi } from "@/hooks/useApi";
import { api, type ApiError } from "@/services/api";
import { FUEL_LABELS } from "@/utils/format";
import { cn } from "@/lib/utils";

interface Room { name: string; type: string; area_m2: number | null; ceiling_height_m?: number | null; windows_face_road: boolean; has_purifier: boolean }
interface Answers {
  has_air_purifier: boolean; purifier_cadr_m3h: number | null; purifier_room: string | null; has_exhaust_fan: boolean; has_ac: boolean;
  has_mech_ventilation: boolean; has_indoor_plants: boolean; cooking_fuel: string | null; smoking_indoors: boolean; incense_candles_frequency: string;
  mosquito_coils: boolean; dampness_or_mold: boolean; visible_dust_level: string; filter_last_changed: string | null; filter_interval_months: number; rooms: Room[];
}
interface Sizing { room_volume_m3: number; recommended_cadr_m3h: number; cadr_cfm_equivalent: number; rule: string; current_cadr_m3h?: number; current_air_changes_per_hour?: number; adequate?: boolean }
interface RoomResult { name: string; type: string; score: number; risk: "low" | "moderate" | "high"; factors: string[]; actions: string[]; purifier_sizing: Sizing | null; has_purifier: boolean }
interface Measure { key: string; title: string; evidence: "strong" | "moderate" | "limited"; description: string; status: string }
interface Result {
  overall_score: number; overall_level: string; summary: string; rooms: RoomResult[]; measures: Measure[]; plants_note: string;
  filter_maintenance: { last_changed: string; next_due: string; days_until_due: number; overdue: boolean; note: string } | null;
  outdoor_aqi_used: number | null; outdoor_data_is_demo?: boolean; disclaimer: string;
}
interface Resp { assessment: { id: number; answers: Answers; result: Result; created_at: string } | null; prefill: Answers; measures: Measure[] }

const RISK = { low: "bg-forest-50 text-forest-700 border-forest-200", moderate: "bg-amber-50 text-amber-800 border-amber-200", high: "bg-red-50 text-red-700 border-red-200" };
const EVID = { strong: "live", moderate: "info", limited: "warning" } as const;
const STATUS: Record<string, string> = { in_place: "In place", recommended: "Recommended", optional: "Optional", check: "Check filters", not_applicable: "N/A", maintain: "Keep it up" };

export default function IndoorAir() {
  const toast = useToast();
  const { data, setData, error, loading, refetch } = useApi<Resp>("/api/indoor-air/assessment");
  const [a, setA] = React.useState<Answers | null>(null);
  const [saving, setSaving] = React.useState(false);
  const [tab, setTab] = React.useState("assess");
  const [calc, setCalc] = React.useState({ area: 14, height: 2.8 });

  React.useEffect(() => {
    if (data && !a) {
      const pre = data.prefill;
      setA({ ...pre, rooms: pre.rooms?.length ? pre.rooms : [
        { name: "Bedroom", type: "bedroom", area_m2: 12, windows_face_road: false, has_purifier: !!pre.has_air_purifier },
        { name: "Living room", type: "living", area_m2: 18, windows_face_road: false, has_purifier: false },
        { name: "Kitchen", type: "kitchen", area_m2: 8, windows_face_road: false, has_purifier: false },
      ] });
      if (data.assessment) setTab("results");
    }
  }, [data, a]);

  const set = <K extends keyof Answers>(k: K, v: Answers[K]) => setA((s) => s && { ...s, [k]: v });
  const setRoom = (i: number, patch: Partial<Room>) => setA((s) => s && { ...s, rooms: s.rooms.map((r, j) => (j === i ? { ...r, ...patch } : r)) });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); if (!a) return;
    setSaving(true);
    try {
      const body = { ...a, cooking_fuel: a.cooking_fuel || null, purifier_cadr_m3h: a.has_air_purifier ? a.purifier_cadr_m3h : null, filter_last_changed: a.filter_last_changed || null,
        rooms: a.rooms.filter((r) => r.name.trim()).map((r) => ({ ...r, area_m2: r.area_m2 || null })) };
      const r = await api<{ assessment: Resp["assessment"] }>("/api/indoor-air/assessment", { method: "POST", body });
      setData((d) => d && { ...d, assessment: r.assessment });
      setTab("results");
      toast({ kind: "success", title: "Assessment updated", description: "Your household equipment profile was synced too." });
    } catch (err) { toast({ kind: "error", title: "Couldn't assess", description: (err as ApiError).message }); }
    finally { setSaving(false); }
  };

  const res = data?.assessment?.result;
  const tog = (label: string, k: keyof Answers) => (
    <label className="flex items-center justify-between gap-3 rounded-xl border bg-white p-3 text-sm font-medium">
      {label}<Switch checked={!!a?.[k]} onCheckedChange={(v) => set(k, v as never)} aria-label={label} />
    </label>
  );

  return (
    <div>
      <PageHeader icon={Home} title="Indoor Air Quality Optimizer" description="Find the biggest indoor pollution risks room by room, size your purifier properly, and see which measures actually work." />
      {error ? <ErrorState message={error} onRetry={refetch} /> : loading || !a ? <LoadingCards count={3} /> : (
        <Tabs value={tab} onValueChange={setTab}>
          <TabsList>
            <TabsTrigger value="assess"><ClipboardList />Questionnaire</TabsTrigger>
            <TabsTrigger value="results"><Home />Room risks</TabsTrigger>
            <TabsTrigger value="evidence"><BadgeCheck />What works</TabsTrigger>
            <TabsTrigger value="sizing"><Calculator />Purifier sizing</TabsTrigger>
          </TabsList>

          <TabsContent value="assess">
            <form onSubmit={submit} className="space-y-5">
              <Card>
                <CardHeader><CardTitle>Equipment in your home</CardTitle><CardDescription>Does your household have…</CardDescription></CardHeader>
                <CardContent className="space-y-3">
                  <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                    {tog("Air purifier", "has_air_purifier")}{tog("Exhaust fan / chimney", "has_exhaust_fan")}{tog("Air conditioner", "has_ac")}
                    {tog("Mechanical ventilation", "has_mech_ventilation")}{tog("Indoor plants", "has_indoor_plants")}
                  </div>
                  {a.has_air_purifier && (
                    <div className="grid gap-3 sm:grid-cols-4">
                      <div className="space-y-1.5"><Label htmlFor="cadr">Purifier CADR (m³/h)</Label><Input id="cadr" type="number" min={0} value={a.purifier_cadr_m3h ?? ""} onChange={(e) => set("purifier_cadr_m3h", e.target.value ? Number(e.target.value) : null)} /></div>
                      <div className="space-y-1.5"><Label htmlFor="proom">Which room is it in?</Label><Input id="proom" value={a.purifier_room ?? ""} onChange={(e) => set("purifier_room", e.target.value)} placeholder="e.g. Bedroom" /></div>
                      <div className="space-y-1.5"><Label htmlFor="flc">Filter last changed</Label><Input id="flc" type="date" value={a.filter_last_changed ?? ""} max={new Date().toISOString().slice(0, 10)} onChange={(e) => set("filter_last_changed", e.target.value || null)} /></div>
                      <div className="space-y-1.5"><Label htmlFor="fi">Replace every (months)</Label><Input id="fi" type="number" min={1} max={24} value={a.filter_interval_months} onChange={(e) => set("filter_interval_months", Number(e.target.value) || 6)} /></div>
                    </div>
                  )}
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle>Indoor sources & habits</CardTitle></CardHeader>
                <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  <div className="space-y-1.5"><Label htmlFor="fuel">Cooking fuel</Label><Select id="fuel" value={a.cooking_fuel ?? ""} onChange={(e) => set("cooking_fuel", e.target.value || null)}><option value="">Not sure</option>{Object.entries(FUEL_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></div>
                  <div className="space-y-1.5"><Label htmlFor="inc">Incense / candles</Label><Select id="inc" value={a.incense_candles_frequency} onChange={(e) => set("incense_candles_frequency", e.target.value)}><option value="never">Never</option><option value="monthly">Monthly</option><option value="weekly">Weekly</option><option value="daily">Daily</option></Select></div>
                  <div className="space-y-1.5"><Label htmlFor="dust">Visible dust</Label><Select id="dust" value={a.visible_dust_level} onChange={(e) => set("visible_dust_level", e.target.value)}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></Select></div>
                  {tog("Someone smokes indoors", "smoking_indoors")}{tog("Mosquito coils used", "mosquito_coils")}{tog("Dampness or mold", "dampness_or_mold")}
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="flex-row items-center justify-between space-y-0"><div><CardTitle>Rooms</CardTitle><CardDescription>Area helps us size purifiers.</CardDescription></div>
                  <Button type="button" size="sm" variant="outline" disabled={a.rooms.length >= 12} onClick={() => set("rooms", [...a.rooms, { name: "", type: "bedroom", area_m2: 12, windows_face_road: false, has_purifier: false }])}><Plus />Add room</Button></CardHeader>
                <CardContent className="space-y-2">
                  {a.rooms.map((r, i) => (
                    <div key={i} className="grid items-center gap-2 rounded-xl border bg-slate-50/60 p-3 sm:grid-cols-[1fr_130px_110px_auto_auto_auto]">
                      <Input aria-label="Room name" placeholder="Room name" value={r.name} onChange={(e) => setRoom(i, { name: e.target.value })} />
                      <Select aria-label="Room type" value={r.type} onChange={(e) => setRoom(i, { type: e.target.value })}>{["bedroom", "living", "kitchen", "bathroom", "study", "other"].map((t) => <option key={t} value={t}>{t[0].toUpperCase() + t.slice(1)}</option>)}</Select>
                      <Input aria-label="Area m²" type="number" min={1} placeholder="m²" value={r.area_m2 ?? ""} onChange={(e) => setRoom(i, { area_m2: e.target.value ? Number(e.target.value) : null })} />
                      <label className="flex items-center gap-2 text-xs"><Switch checked={r.windows_face_road} onCheckedChange={(v) => setRoom(i, { windows_face_road: v })} />Faces road</label>
                      <label className="flex items-center gap-2 text-xs"><Switch checked={r.has_purifier} onCheckedChange={(v) => setRoom(i, { has_purifier: v })} />Purifier</label>
                      <Button type="button" size="icon" variant="ghost" onClick={() => set("rooms", a.rooms.filter((_, j) => j !== i))} aria-label="Remove room"><Trash2 /></Button>
                    </div>
                  ))}
                </CardContent>
              </Card>
              <Button type="submit" size="lg" loading={saving}>Assess my indoor air</Button>
            </form>
          </TabsContent>

          <TabsContent value="results">
            {!res ? <EmptyState title="No assessment yet" description="Answer the questionnaire to see room-by-room risks." action={<Button onClick={() => setTab("assess")}>Start questionnaire</Button>} /> : (
              <div className="space-y-4">
                <Card>
                  <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center">
                    <div className="sm:w-48">
                      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">Indoor risk score</p>
                      <p className="text-4xl font-extrabold">{res.overall_score}<span className="text-base text-muted-foreground">/100</span></p>
                      <Progress value={res.overall_score} className="mt-2" indicatorClassName={res.overall_level === "high" ? "bg-red-500" : res.overall_level === "moderate" ? "bg-amber-500" : "bg-forest-500"} />
                    </div>
                    <div className="flex-1 text-sm">
                      <p className="font-medium">{res.summary}</p>
                      <p className="mt-1 text-xs text-muted-foreground">Outdoor AQI used: {res.outdoor_aqi_used ?? "n/a"}{res.outdoor_data_is_demo && " (demo data)"} · {res.disclaimer}</p>
                    </div>
                  </CardContent>
                </Card>
                {res.filter_maintenance && (
                  <div className={cn("flex items-start gap-3 rounded-2xl border p-4 text-sm", res.filter_maintenance.overdue ? "border-red-200 bg-red-50" : "border-sky-100 bg-sky-50")}>
                    <Filter className={cn("mt-0.5 h-5 w-5", res.filter_maintenance.overdue ? "text-red-600" : "text-sky-700")} />
                    <div><p className="font-semibold">{res.filter_maintenance.overdue ? `Filter replacement overdue (was due ${res.filter_maintenance.next_due})` : `Next filter change: ${res.filter_maintenance.next_due} (${res.filter_maintenance.days_until_due} days)`}</p><p className="text-muted-foreground">{res.filter_maintenance.note}</p></div>
                  </div>
                )}
                <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                  {res.rooms.map((r) => (
                    <Card key={r.name}>
                      <CardHeader className="flex-row items-start justify-between space-y-0">
                        <div><CardTitle>{r.name}</CardTitle><CardDescription className="capitalize">{r.type}{r.has_purifier && " · purifier"}</CardDescription></div>
                        <span className={cn("rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize", RISK[r.risk])}>{r.risk} risk</span>
                      </CardHeader>
                      <CardContent className="space-y-3 text-sm">
                        <div><p className="text-xs font-semibold uppercase text-muted-foreground">Factors</p><ul className="mt-1 space-y-1">{r.factors.map((f) => <li key={f} className="flex gap-1.5"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-500" />{f}</li>)}</ul></div>
                        <div><p className="text-xs font-semibold uppercase text-muted-foreground">Actions</p><ul className="mt-1 space-y-1">{r.actions.map((f) => <li key={f} className="flex gap-1.5"><BadgeCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-forest-600" />{f}</li>)}</ul></div>
                        {r.purifier_sizing && (
                          <div className="rounded-lg bg-slate-50 p-2.5 text-xs">
                            <p><b>Purifier for this room:</b> CADR ≥ {r.purifier_sizing.recommended_cadr_m3h} m³/h (≈{r.purifier_sizing.cadr_cfm_equivalent} CFM)</p>
                            {r.purifier_sizing.current_cadr_m3h != null && <p className={r.purifier_sizing.adequate ? "text-forest-700" : "text-red-700"}>Yours: {r.purifier_sizing.current_cadr_m3h} m³/h → {r.purifier_sizing.current_air_changes_per_hour} air changes/h {r.purifier_sizing.adequate ? "✓ adequate" : "✗ undersized"}</p>}
                          </div>
                        )}
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </div>
            )}
          </TabsContent>

          <TabsContent value="evidence">
            <div className="mb-4 flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm">
              <Sprout className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
              <div><p className="font-semibold text-amber-900">About indoor plants</p><p className="text-amber-900/80">{data?.measures.find((m) => m.key === "plants")?.description}</p></div>
            </div>
            <div className="grid gap-3 md:grid-cols-2">
              {(res?.measures ?? data?.measures ?? []).map((m) => (
                <Card key={m.key}>
                  <CardContent className="space-y-2 p-4">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={EVID[m.evidence]}>{m.evidence} evidence</Badge>
                      {m.status && STATUS[m.status] && <Badge variant="outline">{STATUS[m.status]}</Badge>}
                    </div>
                    <p className="font-semibold">{m.title}</p>
                    <p className="text-sm text-muted-foreground">{m.description}</p>
                  </CardContent>
                </Card>
              ))}
            </div>
          </TabsContent>

          <TabsContent value="sizing">
            <Card className="max-w-xl">
              <CardHeader><CardTitle className="flex items-center gap-2"><Wind className="h-4 w-4 text-teal-600" />HEPA purifier sizing calculator</CardTitle><CardDescription>Aim for about 5 clean-air changes per hour during smog.</CardDescription></CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1.5"><Label htmlFor="ar">Room area (m²)</Label><Input id="ar" type="number" min={1} value={calc.area} onChange={(e) => setCalc({ ...calc, area: Number(e.target.value) || 0 })} /></div>
                  <div className="space-y-1.5"><Label htmlFor="ht">Ceiling height (m)</Label><Input id="ht" type="number" step="0.1" min={2} value={calc.height} onChange={(e) => setCalc({ ...calc, height: Number(e.target.value) || 0 })} /></div>
                </div>
                <div className="rounded-xl bg-gradient-to-br from-forest-50 to-teal-50 p-4">
                  <p className="text-sm text-muted-foreground">Recommended CADR</p>
                  <p className="text-3xl font-extrabold text-forest-800">{Math.round(calc.area * calc.height * 5)} m³/h</p>
                  <p className="text-sm text-muted-foreground">≈ {Math.round((calc.area * calc.height * 5) / 1.699)} CFM (US rating)</p>
                </div>
                <p className="text-xs text-muted-foreground">Method: room volume ({(calc.area * calc.height).toFixed(0)} m³) × 5 air changes per hour. Choose a purifier with a true HEPA filter and a tested smoke CADR at or above this value; run it continuously with doors and windows closed. Avoid ozone-generating "ionisers".</p>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      )}
    </div>
  );
}
