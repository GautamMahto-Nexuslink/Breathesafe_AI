import * as React from "react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Calculator, Check, ChevronDown, Home, Info, Leaf, Plus, Users, User, X } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, Select } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { ErrorState, LoadingCards, PageHeader } from "@/components/States";
import { useApi } from "@/hooks/useApi";
import { api, type ApiError } from "@/services/api";
import type { CalcResult, GreenerChoice } from "@/types";
import { MODE_LABELS, money } from "@/utils/format";
import { cn } from "@/lib/utils";

interface ImpactResp {
  choices: GreenerChoice[];
  commitments: { id: number; key: string; title: string; monthly_co2_kg: number; monthly_savings: number; monthly_vehicle_km_avoided: number }[];
  household_totals: { monthly_co2_kg: number; annual_co2_kg: number; monthly_money_saved: number; monthly_vehicle_km_avoided: number; currency: string };
  explainer: Record<string, string>;
}

function Assumptions({ c }: { c: CalcResult }) {
  const [open, setOpen] = React.useState(false);
  return (
    <div>
      <button onClick={() => setOpen((o) => !o)} className="flex items-center gap-1 text-xs font-semibold text-teal-700 hover:underline" aria-expanded={open}>
        <ChevronDown className={cn("h-3.5 w-3.5 transition-transform", open && "rotate-180")} />Assumptions & methodology
      </button>
      {open && (
        <div className="mt-2 space-y-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
          <p><b className="text-slate-800">Method: </b>{c.methodology}</p>
          <ul className="list-disc space-y-0.5 pl-4">{c.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
          <p><b className="text-slate-800">Confidence: </b>{c.confidence}</p>
        </div>
      )}
    </div>
  );
}

function Metrics({ c }: { c: CalcResult }) {
  const neg = c.monthly_co2_kg < 0;
  return (
    <div className="grid grid-cols-2 gap-2">
      <div className={cn("rounded-xl p-2.5", neg ? "bg-red-50" : "bg-forest-50")}>
        <p className="text-[11px] font-medium text-muted-foreground">CO₂ {neg ? "added" : "avoided"}</p>
        <p className={cn("font-bold", neg ? "text-red-700" : "text-forest-800")}>{Math.abs(c.monthly_co2_kg)} <span className="text-xs font-medium">kg/month</span></p>
      </div>
      <div className="rounded-xl bg-sky-50 p-2.5">
        <p className="text-[11px] font-medium text-muted-foreground">Money {c.monthly_money_saved < 0 ? "extra" : "saved"}</p>
        <p className="font-bold text-sky-800">{money(Math.abs(c.monthly_money_saved), c.currency)}<span className="text-xs font-medium">/mo</span></p>
      </div>
      {c.monthly_vehicle_km_avoided > 0 && <div className="rounded-xl bg-teal-50 p-2.5"><p className="text-[11px] font-medium text-muted-foreground">Vehicle-km avoided</p><p className="font-bold text-teal-800">{c.monthly_vehicle_km_avoided} <span className="text-xs font-medium">km/mo</span></p></div>}
      {c.emissions_avoided.pm2_5_g ? <div className="rounded-xl bg-orange-50 p-2.5"><p className="text-[11px] font-medium text-muted-foreground">PM2.5 emitted (avoided)</p><p className="font-bold text-orange-800">{c.emissions_avoided.pm2_5_g} <span className="text-xs font-medium">g/mo</span></p></div> : null}
      {c.emissions_avoided.nox_g ? <div className="rounded-xl bg-slate-100 p-2.5"><p className="text-[11px] font-medium text-muted-foreground">NOx avoided</p><p className="font-bold text-slate-800">{c.emissions_avoided.nox_g} <span className="text-xs font-medium">g/mo</span></p></div> : null}
    </div>
  );
}

const CALC_MODES = ["car_petrol", "car_diesel", "car_cng", "car_ev", "motorcycle", "scooter_ev", "auto_rickshaw", "bus", "metro", "train", "carpool", "bicycle", "walk", "work_from_home"];

export default function GreenerChoices() {
  const toast = useToast();
  const { data, error, loading, refetch } = useApi<ImpactResp>("/api/sustainability/impact");
  const [cat, setCat] = React.useState("all");
  const [busy, setBusy] = React.useState<string | null>(null);
  const [form, setForm] = React.useState({ distance_km_one_way: 15, days_per_week: 5, from_mode: "car_petrol", to_mode: "metro", km_per_l: "" });
  const [calcRes, setCalcRes] = React.useState<CalcResult | null>(null);
  const [calcBusy, setCalcBusy] = React.useState(false);

  const commit = async (c: GreenerChoice) => {
    setBusy(c.key);
    try {
      if (c.committed) {
        const m = data?.commitments.find((x) => x.key === c.key);
        if (m) await api(`/api/sustainability/commit/${m.id}`, { method: "DELETE" });
        toast({ kind: "info", title: "Commitment removed" });
      } else {
        await api("/api/sustainability/commit", { method: "POST", body: { key: c.key } });
        toast({ kind: "success", title: "Committed!", description: `${c.title} - added to your household and community totals.` });
      }
      refetch();
    } catch (e) { toast({ kind: "error", title: "Couldn't update", description: (e as ApiError).message }); }
    finally { setBusy(null); }
  };
  const runCalc = async (e: React.FormEvent) => {
    e.preventDefault(); setCalcBusy(true);
    try {
      const params: Record<string, unknown> = { distance_km_one_way: form.distance_km_one_way, days_per_week: form.days_per_week, from_mode: form.from_mode, to_mode: form.to_mode };
      if (form.km_per_l) params.km_per_l = Number(form.km_per_l);
      setCalcRes((await api<{ result: CalcResult }>("/api/sustainability/calculate", { method: "POST", body: { calculator: "commute_switch", params } })).result);
    } catch (err) { toast({ kind: "error", title: "Calculation failed", description: (err as ApiError).message }); }
    finally { setCalcBusy(false); }
  };

  const choices = (data?.choices ?? []).filter((c) => cat === "all" || c.category === cat);
  const chart = (data?.choices ?? []).filter((c) => c.applies_to_you).slice(0, 8).map((c) => ({ name: c.title.length > 22 ? c.title.slice(0, 21) + "…" : c.title, co2: c.calculation.monthly_co2_kg }));
  const t = data?.household_totals;

  return (
    <div>
      <PageHeader icon={Leaf} title="Greener Choices" description="Practical alternatives for your lifestyle with transparent, estimated savings. Every number shows its assumptions." />
      {error ? <ErrorState message={error} onRetry={refetch} /> : loading && !data ? <LoadingCards /> : data && (
        <div className="space-y-6">
          <div className="grid gap-4 lg:grid-cols-[1.2fr_1fr]">
            <Card className="bg-gradient-to-br from-forest-700 to-teal-700 text-white">
              <CardHeader><CardTitle className="flex items-center gap-2"><Home className="h-4 w-4" />Your household commitments</CardTitle><CardDescription className="text-teal-100">Estimated household emissions avoided</CardDescription></CardHeader>
              <CardContent>
                <div className="grid grid-cols-3 gap-3">
                  <div><p className="text-3xl font-extrabold">{t?.monthly_co2_kg ?? 0}</p><p className="text-xs text-teal-100">kg CO₂ / month</p></div>
                  <div><p className="text-3xl font-extrabold">{money(t?.monthly_money_saved ?? 0, t?.currency)}</p><p className="text-xs text-teal-100">saved / month</p></div>
                  <div><p className="text-3xl font-extrabold">{t?.monthly_vehicle_km_avoided ?? 0}</p><p className="text-xs text-teal-100">vehicle-km / month</p></div>
                </div>
                {data.commitments.length > 0 ? <p className="mt-4 text-sm text-teal-50">Committed: {data.commitments.map((c) => c.title).join(" · ")}</p> : <p className="mt-4 text-sm text-teal-50">Commit to a choice below to start tracking.</p>}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><Info className="h-4 w-4 text-sky-600" />Three different kinds of impact</CardTitle></CardHeader>
              <CardContent className="space-y-2.5 text-sm">
                <p className="flex gap-2"><User className="mt-0.5 h-4 w-4 shrink-0 text-sky-600" /><span><b>Personal exposure:</b> {data.explainer.personal_exposure}</span></p>
                <p className="flex gap-2"><Home className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" /><span><b>Household emissions:</b> {data.explainer.household_emissions}</span></p>
                <p className="flex gap-2"><Users className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" /><span><b>Community emissions:</b> {data.explainer.community_emissions}</span></p>
                <p className="rounded-lg bg-amber-50 p-2 text-xs font-medium text-amber-900">{data.explainer.important}</p>
              </CardContent>
            </Card>
          </div>

          {chart.length > 0 && (
            <Card>
              <CardHeader><CardTitle>Estimated monthly CO₂ impact of options that apply to you</CardTitle><CardDescription>kg CO₂ per month · negative means the option adds CO₂</CardDescription></CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={chart} layout="vertical" margin={{ left: 10, right: 16 }}>
                    <CartesianGrid stroke="#eef2f6" horizontal={false} />
                    <XAxis type="number" tick={{ fontSize: 11, fill: "#64748b" }} unit=" kg" />
                    <YAxis type="category" dataKey="name" width={150} tick={{ fontSize: 11, fill: "#334155" }} />
                    <Tooltip formatter={(v: number) => [`${v} kg CO₂/month`, "Estimated"]} cursor={{ fill: "#f1f5f9" }} />
                    <Bar dataKey="co2" radius={[0, 6, 6, 0]} maxBarSize={22}>{chart.map((c) => <Cell key={c.name} fill={c.co2 < 0 ? "#dc2626" : "#0ca598"} />)}</Bar>
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          )}

          <Tabs value={cat} onValueChange={setCat}>
            <TabsList><TabsTrigger value="all">All</TabsTrigger><TabsTrigger value="transport">Transportation</TabsTrigger><TabsTrigger value="household">Household</TabsTrigger><TabsTrigger value="lifestyle">Lifestyle</TabsTrigger></TabsList>
          </Tabs>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {choices.map((c) => (
              <Card key={c.key} className={cn("flex flex-col", c.committed && "ring-2 ring-forest-500")}>
                <CardHeader>
                  <div className="flex flex-wrap gap-1.5"><Badge variant="teal" className="capitalize">{c.category}</Badge>{c.applies_to_you ? <Badge variant="live">Fits your profile</Badge> : <Badge variant="outline">Example</Badge>}{c.calculation.indoor_air_benefit === "high" && <Badge variant="info">Big indoor-air benefit</Badge>}</div>
                  <CardTitle className="pt-1">{c.title}</CardTitle><CardDescription>{c.description}</CardDescription>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col gap-3">
                  <Metrics c={c.calculation} />
                  {c.caveat && <p className="text-xs text-amber-800">⚠ {c.caveat}</p>}
                  {c.calculation.notes?.map((n) => <p key={n} className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900">{n}</p>)}
                  <Assumptions c={c.calculation} />
                  <div className="mt-auto pt-1">
                    <Button size="sm" variant={c.committed ? "secondary" : "default"} onClick={() => commit(c)} loading={busy === c.key} className="w-full">
                      {c.committed ? <><Check />Committed · undo</> : <><Plus />Commit to this</>}
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>

          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><Calculator className="h-4 w-4 text-teal-600" />Compare commute options</CardTitle><CardDescription>Deterministic calculator - same formulas as above, with your own numbers.</CardDescription></CardHeader>
            <CardContent>
              <form onSubmit={runCalc} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6 lg:items-end">
                <div className="space-y-1.5"><Label htmlFor="d">Distance one way (km)</Label><Input id="d" type="number" min={0.5} step="0.5" value={form.distance_km_one_way} onChange={(e) => setForm({ ...form, distance_km_one_way: Number(e.target.value) })} /></div>
                <div className="space-y-1.5"><Label htmlFor="dw">Days / week</Label><Input id="dw" type="number" min={1} max={7} value={form.days_per_week} onChange={(e) => setForm({ ...form, days_per_week: Number(e.target.value) })} /></div>
                <div className="space-y-1.5"><Label htmlFor="fm">From</Label><Select id="fm" value={form.from_mode} onChange={(e) => setForm({ ...form, from_mode: e.target.value })}>{CALC_MODES.map((m) => <option key={m} value={m}>{MODE_LABELS[m]}</option>)}</Select></div>
                <div className="space-y-1.5"><Label htmlFor="tm">To</Label><Select id="tm" value={form.to_mode} onChange={(e) => setForm({ ...form, to_mode: e.target.value })}>{CALC_MODES.map((m) => <option key={m} value={m}>{MODE_LABELS[m]}</option>)}</Select></div>
                <div className="space-y-1.5"><Label htmlFor="kl">Mileage km/L (opt.)</Label><Input id="kl" type="number" min={1} value={form.km_per_l} onChange={(e) => setForm({ ...form, km_per_l: e.target.value })} placeholder="default" /></div>
                <Button type="submit" loading={calcBusy}>Calculate</Button>
              </form>
              {calcRes && (
                <div className="mt-5 grid gap-4 lg:grid-cols-[1fr_1.2fr]">
                  <div className="space-y-3">
                    <p className="text-sm font-semibold">{MODE_LABELS[form.from_mode]} → {MODE_LABELS[form.to_mode]} · {calcRes.monthly_distance_km} km/month</p>
                    <Metrics c={calcRes} />
                    <p className="text-xs text-muted-foreground">Annual: {calcRes.annual_co2_kg} kg CO₂</p>
                  </div>
                  <div className="space-y-2 rounded-xl bg-slate-50 p-4 text-xs text-slate-600">
                    <p><b className="text-slate-800">Method: </b>{calcRes.methodology}</p>
                    <ul className="list-disc space-y-0.5 pl-4">{calcRes.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
                    <p className="flex items-center gap-1 font-medium text-amber-800"><X className="h-3 w-3" />This is an emissions estimate, not a change in measured AQI.</p>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
