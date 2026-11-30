import * as React from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, ArrowRight, Bus, Check, Home, MapPin, Sun, Trash2, UserPlus, Users } from "lucide-react";
import { Logo } from "@/components/Logo";
import { LocationSearch } from "@/components/LocationSearch";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Progress } from "@/components/ui/progress";
import { useToast } from "@/components/ui/toast";
import { useAuth } from "@/context/AuthContext";
import { api, type ApiError } from "@/services/api";
import type { User } from "@/types";
import { ACTIVITY_LABELS, AGE_LABELS, FUEL_LABELS, MODE_LABELS } from "@/utils/format";
import { cn } from "@/lib/utils";

type Form = Record<string, unknown> & {
  name: string; city: string | null; latitude: number | null; longitude: number | null; timezone: string | null;
  household_size: string; cooking_fuel: string; has_air_purifier: boolean; purifier_cadr_m3h: string; has_exhaust_fan: boolean;
  has_ac: boolean; has_mech_ventilation: boolean; has_indoor_plants: boolean; commute_mode: string; commute_distance_km: string;
  commute_days_per_week: string; vehicle_efficiency_km_per_l: string; routine_type: string; wake_time: string; work_start: string;
  work_end: string; outdoor_activities: string[]; outdoor_minutes_per_day: string; notes: string;
};
const STEPS = [
  { key: "location", title: "Where do you live?", desc: "We use this to fetch live air quality for your area.", icon: MapPin },
  { key: "home", title: "About your home", desc: "Helps us tailor indoor-air advice.", icon: Home },
  { key: "routine", title: "Commute & routine", desc: "So we can time your day around the smog.", icon: Bus },
  { key: "outdoor", title: "Outdoor life", desc: "What you like to do outside.", icon: Sun },
  { key: "family", title: "Your household", desc: "Add family members for tailored guidance (optional).", icon: Users },
];

const num = (v: string) => (v === "" ? undefined : Number(v));

export default function Onboarding() {
  const { user, setUser } = useAuth();
  const nav = useNavigate();
  const toast = useToast();
  const h = user?.household;
  const [step, setStep] = React.useState(0);
  const [saving, setSaving] = React.useState(false);
  const [form, setForm] = React.useState<Form>({
    name: user?.name ?? "", city: h?.city ?? null, latitude: h?.latitude ?? null, longitude: h?.longitude ?? null, timezone: h?.timezone ?? null,
    household_size: h?.household_size?.toString() ?? "", cooking_fuel: h?.cooking_fuel ?? "", has_air_purifier: !!h?.has_air_purifier,
    purifier_cadr_m3h: h?.purifier_cadr_m3h?.toString() ?? "", has_exhaust_fan: !!h?.has_exhaust_fan, has_ac: !!h?.has_ac,
    has_mech_ventilation: !!h?.has_mech_ventilation, has_indoor_plants: !!h?.has_indoor_plants, commute_mode: h?.commute_mode ?? "",
    commute_distance_km: h?.commute_distance_km?.toString() ?? "", commute_days_per_week: h?.commute_days_per_week?.toString() ?? "",
    vehicle_efficiency_km_per_l: h?.vehicle_efficiency_km_per_l?.toString() ?? "", routine_type: h?.routine_type ?? "", wake_time: h?.wake_time ?? "",
    work_start: h?.work_start ?? "", work_end: h?.work_end ?? "", outdoor_activities: h?.outdoor_activities ?? [],
    outdoor_minutes_per_day: h?.outdoor_minutes_per_day?.toString() ?? "", notes: h?.notes ?? "",
  });
  const [members, setMembers] = React.useState<{ name: string; age_group: string; age: string; respiratory_sensitive: boolean }[]>([]);
  const [draft, setDraft] = React.useState({ name: "", age_group: "child", age: "", respiratory_sensitive: false });
  const set = (k: keyof Form, v: unknown) => setForm((f) => ({ ...f, [k]: v }));

  const finish = async () => {
    setSaving(true);
    const body: Record<string, unknown> = {
      name: form.name || undefined, city: form.city || undefined, latitude: form.latitude ?? undefined, longitude: form.longitude ?? undefined,
      timezone: form.timezone || undefined, household_size: num(form.household_size), cooking_fuel: form.cooking_fuel || undefined,
      has_air_purifier: form.has_air_purifier, purifier_cadr_m3h: form.has_air_purifier ? num(form.purifier_cadr_m3h) : undefined,
      has_exhaust_fan: form.has_exhaust_fan, has_ac: form.has_ac, has_mech_ventilation: form.has_mech_ventilation, has_indoor_plants: form.has_indoor_plants,
      commute_mode: form.commute_mode || undefined, commute_distance_km: num(form.commute_distance_km), commute_days_per_week: num(form.commute_days_per_week),
      vehicle_efficiency_km_per_l: num(form.vehicle_efficiency_km_per_l), routine_type: form.routine_type || undefined, wake_time: form.wake_time || undefined,
      work_start: form.work_start || undefined, work_end: form.work_end || undefined, outdoor_activities: form.outdoor_activities,
      outdoor_minutes_per_day: num(form.outdoor_minutes_per_day), notes: form.notes || undefined, onboarding_completed: true,
    };
    Object.keys(body).forEach((k) => body[k] === undefined && delete body[k]);
    try {
      for (const m of members) await api("/api/family/members", { method: "POST", body: { ...m, age: m.age ? Number(m.age) : undefined } });
      const u = await api<User>("/api/users/me/profile", { method: "PUT", body });
      setUser(u);
      toast({ kind: "success", title: "You're all set!", description: "Your personalised dashboard is ready." });
      nav("/dashboard", { replace: true });
    } catch (e) { toast({ kind: "error", title: "Couldn't save your profile", description: (e as ApiError).message }); }
    finally { setSaving(false); }
  };

  const S = STEPS[step];
  const toggle = (label: string, k: keyof Form, hint?: string) => (
    <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border bg-white p-3">
      <span><span className="block text-sm font-medium">{label}</span>{hint && <span className="text-xs text-muted-foreground">{hint}</span>}</span>
      <Switch checked={form[k] as boolean} onCheckedChange={(v) => set(k, v)} aria-label={label} />
    </label>
  );

  return (
    <div className="hero-gradient min-h-screen">
      <div className="mx-auto max-w-2xl px-4 py-8">
        <div className="flex items-center justify-between"><Logo /><Button variant="ghost" size="sm" onClick={finish} disabled={saving}>Skip all</Button></div>
        <div className="mt-8">
          <div className="mb-2 flex justify-between text-xs font-medium text-muted-foreground"><span>Step {step + 1} of {STEPS.length}</span><span>{S.title}</span></div>
          <Progress value={((step + 1) / STEPS.length) * 100} />
        </div>
        <AnimatePresence mode="wait">
          <motion.div key={step} initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.2 }}
            className="mt-6 rounded-3xl border bg-white p-5 shadow-lift sm:p-8">
            <div className="flex items-start gap-3">
              <div className="rounded-xl bg-gradient-to-br from-forest-600 to-teal-500 p-2.5 text-white"><S.icon className="h-5 w-5" /></div>
              <div><h1 className="text-xl font-bold sm:text-2xl">{S.title}</h1><p className="text-sm text-muted-foreground">{S.desc}</p></div>
            </div>
            <div className="mt-6 space-y-4">
              {S.key === "location" && (<>
                <div className="space-y-1.5"><Label htmlFor="nm">Your name</Label><Input id="nm" value={form.name} onChange={(e) => set("name", e.target.value)} /></div>
                <div className="space-y-1.5"><Label>City or location</Label>
                  <LocationSearch value={form.city ?? ""} onPick={(l) => setForm((f) => ({ ...f, city: l.city, latitude: l.latitude, longitude: l.longitude, timezone: l.timezone ?? null }))} />
                  {form.latitude != null ? <p className="flex items-center gap-1 text-xs text-forest-700"><Check className="h-3.5 w-3.5" />{form.city} ({form.latitude.toFixed(2)}, {form.longitude?.toFixed(2)})</p>
                    : <p className="text-xs text-muted-foreground">If you skip this, we'll show New Delhi as a sample location.</p>}
                </div>
                <p className="rounded-lg bg-slate-50 p-3 text-xs text-muted-foreground">Your exact coordinates are only used to fetch air quality. They are never shown to other users.</p>
              </>)}
              {S.key === "home" && (<>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5"><Label htmlFor="hs">Household size</Label><Input id="hs" type="number" min={1} max={30} value={form.household_size} onChange={(e) => set("household_size", e.target.value)} placeholder="e.g. 4" /></div>
                  <div className="space-y-1.5"><Label htmlFor="cf">Main cooking fuel</Label>
                    <Select id="cf" value={form.cooking_fuel} onChange={(e) => set("cooking_fuel", e.target.value)}><option value="">Prefer not to say</option>{Object.entries(FUEL_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></div>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  {toggle("Air purifier", "has_air_purifier", "HEPA or similar")}
                  {toggle("Kitchen exhaust / chimney", "has_exhaust_fan")}
                  {toggle("Air conditioner", "has_ac")}
                  {toggle("Mechanical ventilation", "has_mech_ventilation", "e.g. ERV/HRV, ducted fresh air")}
                  {toggle("Indoor plants", "has_indoor_plants")}
                </div>
                {form.has_air_purifier && (
                  <div className="space-y-1.5"><Label htmlFor="cadr">Purifier CADR (m³/h) - optional</Label><Input id="cadr" type="number" min={0} value={form.purifier_cadr_m3h} onChange={(e) => set("purifier_cadr_m3h", e.target.value)} placeholder="Check the label, e.g. 250" />
                    <p className="text-xs text-muted-foreground">Clean Air Delivery Rate tells us whether it's sized for your room.</p></div>
                )}
              </>)}
              {S.key === "routine" && (<>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5"><Label htmlFor="cm">Daily commute</Label>
                    <Select id="cm" value={form.commute_mode} onChange={(e) => set("commute_mode", e.target.value)}><option value="">Skip</option>{Object.entries(MODE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></div>
                  <div className="space-y-1.5"><Label htmlFor="cd">Distance one way (km)</Label><Input id="cd" type="number" min={0} value={form.commute_distance_km} onChange={(e) => set("commute_distance_km", e.target.value)} placeholder="e.g. 15" /></div>
                  <div className="space-y-1.5"><Label htmlFor="cdw">Commute days / week</Label><Input id="cdw" type="number" min={0} max={7} value={form.commute_days_per_week} onChange={(e) => set("commute_days_per_week", e.target.value)} placeholder="e.g. 5" /></div>
                  {["car_petrol", "car_diesel", "motorcycle"].includes(form.commute_mode) && (
                    <div className="space-y-1.5"><Label htmlFor="eff">Vehicle mileage (km/L)</Label><Input id="eff" type="number" min={1} value={form.vehicle_efficiency_km_per_l} onChange={(e) => set("vehicle_efficiency_km_per_l", e.target.value)} placeholder={form.commute_mode === "motorcycle" ? "e.g. 45" : "e.g. 15"} /></div>
                  )}
                  <div className="space-y-1.5"><Label htmlFor="rt">Work / school routine</Label>
                    <Select id="rt" value={form.routine_type} onChange={(e) => set("routine_type", e.target.value)}>
                      <option value="">Skip</option><option value="office">Office</option><option value="school">School</option><option value="home">Mostly at home</option><option value="shift">Shift work</option><option value="mixed">Mixed / hybrid</option>
                    </Select></div>
                  <div className="space-y-1.5"><Label htmlFor="wk">Wake-up time</Label><Input id="wk" type="time" value={form.wake_time} onChange={(e) => set("wake_time", e.target.value)} /></div>
                  <div className="space-y-1.5"><Label htmlFor="ws">Work/school starts</Label><Input id="ws" type="time" value={form.work_start} onChange={(e) => set("work_start", e.target.value)} /></div>
                  <div className="space-y-1.5"><Label htmlFor="we">Work/school ends</Label><Input id="we" type="time" value={form.work_end} onChange={(e) => set("work_end", e.target.value)} /></div>
                </div>
              </>)}
              {S.key === "outdoor" && (<>
                <Label>Outdoor activities you enjoy</Label>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(ACTIVITY_LABELS).filter(([k]) => k !== "none").map(([k, v]) => {
                    const on = form.outdoor_activities.includes(k);
                    return <button type="button" key={k} onClick={() => set("outdoor_activities", on ? form.outdoor_activities.filter((a) => a !== k) : [...form.outdoor_activities, k])}
                      className={cn("rounded-full border px-3.5 py-1.5 text-sm font-medium transition", on ? "border-forest-600 bg-forest-700 text-white" : "bg-white hover:border-teal-300")} aria-pressed={on}>{v}</button>;
                  })}
                </div>
                <div className="space-y-1.5"><Label htmlFor="om">Typical time outdoors per day (minutes)</Label><Input id="om" type="number" min={0} max={1440} value={form.outdoor_minutes_per_day} onChange={(e) => set("outdoor_minutes_per_day", e.target.value)} placeholder="e.g. 60" /></div>
                <div className="space-y-1.5"><Label htmlFor="nt">Anything else about your household? (optional)</Label><Textarea id="nt" maxLength={2000} value={form.notes} onChange={(e) => set("notes", e.target.value)} placeholder="e.g. We live near a busy road; we prefer budget-friendly options." /></div>
              </>)}
              {S.key === "family" && (<>
                <div className="grid gap-3 rounded-xl border bg-slate-50 p-3 sm:grid-cols-[1fr_140px_90px]">
                  <Input placeholder="Name or nickname" value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} aria-label="Member name" />
                  <Select value={draft.age_group} onChange={(e) => setDraft({ ...draft, age_group: e.target.value })} aria-label="Age group">{Object.entries(AGE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
                  <Input type="number" min={0} max={120} placeholder="Age" value={draft.age} onChange={(e) => setDraft({ ...draft, age: e.target.value })} aria-label="Age (optional)" />
                  <label className="flex items-center gap-2 text-sm sm:col-span-2"><Switch checked={draft.respiratory_sensitive} onCheckedChange={(v) => setDraft({ ...draft, respiratory_sensitive: v })} />Has respiratory sensitivity (optional, self-reported)</label>
                  <Button type="button" variant="secondary" disabled={!draft.name.trim()} onClick={() => { setMembers([...members, { ...draft, name: draft.name.trim() }]); setDraft({ name: "", age_group: "child", age: "", respiratory_sensitive: false }); }}><UserPlus />Add</Button>
                </div>
                {members.length === 0 ? <p className="text-sm text-muted-foreground">No members added yet - you can do this later on the Family page.</p> : (
                  <ul className="space-y-2">{members.map((m, i) => (
                    <li key={i} className="flex items-center justify-between rounded-xl border bg-white p-3 text-sm">
                      <span><b>{m.name}</b> · {AGE_LABELS[m.age_group]}{m.age ? `, ${m.age}` : ""}{m.respiratory_sensitive ? " · sensitive" : ""}</span>
                      <Button variant="ghost" size="icon" onClick={() => setMembers(members.filter((_, j) => j !== i))} aria-label={`Remove ${m.name}`}><Trash2 /></Button>
                    </li>))}</ul>
                )}
                <p className="text-xs text-muted-foreground">We never diagnose or infer medical conditions. Sensitivity is only used to apply more cautious, general guidance.</p>
              </>)}
            </div>
            <div className="mt-8 flex items-center justify-between gap-2">
              <Button variant="ghost" onClick={() => setStep((s) => s - 1)} disabled={step === 0}><ArrowLeft />Back</Button>
              <div className="flex gap-2">
                {step < STEPS.length - 1 && <Button variant="outline" onClick={() => setStep((s) => s + 1)}>Skip</Button>}
                {step < STEPS.length - 1 ? <Button onClick={() => setStep((s) => s + 1)}>Continue<ArrowRight /></Button>
                  : <Button onClick={finish} loading={saving}><Check />Finish</Button>}
              </div>
            </div>
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}
