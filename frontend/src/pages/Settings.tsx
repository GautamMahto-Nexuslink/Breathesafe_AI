import * as React from "react";
import { useNavigate } from "react-router-dom";
import { Bot, Check, LogOut, Settings as SettingsIcon, Trash2, UserCog } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, Select } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/toast";
import { LocationSearch } from "@/components/LocationSearch";
import { PageHeader } from "@/components/States";
import { useAuth } from "@/context/AuthContext";
import { useApi } from "@/hooks/useApi";
import { api, type ApiError } from "@/services/api";
import type { User } from "@/types";
import { FUEL_LABELS, MODE_LABELS } from "@/utils/format";

interface Health { status: string; database: boolean; ai: { available: boolean; provider: string | null; mode: string; message: string | null }; demo_mode: boolean; air_quality_provider: string; aqi_standard: string }

export default function Settings() {
  const { user, setUser, logout } = useAuth();
  const toast = useToast();
  const nav = useNavigate();
  const health = useApi<Health>("/api/health");
  const h = user?.household;
  const [f, setF] = React.useState({
    name: user?.name ?? "", public_alias: user?.public_alias ?? "", household_size: h?.household_size?.toString() ?? "", commute_mode: h?.commute_mode ?? "",
    commute_distance_km: h?.commute_distance_km?.toString() ?? "", commute_days_per_week: h?.commute_days_per_week?.toString() ?? "",
    vehicle_efficiency_km_per_l: h?.vehicle_efficiency_km_per_l?.toString() ?? "", cooking_fuel: h?.cooking_fuel ?? "",
    wake_time: h?.wake_time ?? "", work_start: h?.work_start ?? "", work_end: h?.work_end ?? "",
    has_air_purifier: !!h?.has_air_purifier, purifier_cadr_m3h: h?.purifier_cadr_m3h?.toString() ?? "",
  });
  const [loc, setLoc] = React.useState<{ city: string; latitude: number; longitude: number; timezone?: string | null } | null>(null);
  const [saving, setSaving] = React.useState(false);
  const n = (v: string) => (v === "" ? null : Number(v));

  const save = async (e: React.FormEvent) => {
    e.preventDefault(); setSaving(true);
    const body: Record<string, unknown> = {
      name: f.name, public_alias: f.public_alias, household_size: n(f.household_size), commute_mode: f.commute_mode || null,
      commute_distance_km: n(f.commute_distance_km), commute_days_per_week: n(f.commute_days_per_week), vehicle_efficiency_km_per_l: n(f.vehicle_efficiency_km_per_l),
      cooking_fuel: f.cooking_fuel || null, wake_time: f.wake_time || null, work_start: f.work_start || null, work_end: f.work_end || null,
      has_air_purifier: f.has_air_purifier, purifier_cadr_m3h: f.has_air_purifier ? n(f.purifier_cadr_m3h) : null,
    };
    if (loc) Object.assign(body, { city: loc.city, latitude: loc.latitude, longitude: loc.longitude, timezone: loc.timezone ?? null });
    try { setUser(await api<User>("/api/users/me/profile", { method: "PUT", body })); toast({ kind: "success", title: "Profile saved", description: "Regenerate your plan and recommendations to apply changes." }); }
    catch (err) { toast({ kind: "error", title: "Couldn't save", description: (err as ApiError).message }); }
    finally { setSaving(false); }
  };
  const del = async () => {
    if (!window.confirm("Permanently delete your account and all your data? This cannot be undone.")) return;
    try { await api("/api/users/me", { method: "DELETE" }); logout(); nav("/"); toast({ kind: "info", title: "Account deleted" }); }
    catch (err) { toast({ kind: "error", title: "Couldn't delete", description: (err as ApiError).message }); }
  };
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });

  return (
    <div>
      <PageHeader icon={SettingsIcon} title="Settings" description="Update your profile, location and household details." />
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <form onSubmit={save} className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><UserCog className="h-4 w-4 text-teal-600" />Profile & location</CardTitle></CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5"><Label htmlFor="nm">Name</Label><Input id="nm" value={f.name} onChange={set("name")} /></div>
                <div className="space-y-1.5"><Label htmlFor="al">Public alias (community)</Label><Input id="al" maxLength={60} value={f.public_alias} onChange={set("public_alias")} /></div>
              </div>
              <div className="space-y-1.5"><Label>Location</Label><LocationSearch value={h?.city ?? ""} onPick={setLoc} />
                <p className="text-xs text-muted-foreground">{loc ? <span className="text-forest-700"><Check className="inline h-3 w-3" /> Will change to {loc.city}</span> : `Current: ${h?.city ?? "not set (sample location)"}`}</p></div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Household & routine</CardTitle></CardHeader>
            <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <div className="space-y-1.5"><Label htmlFor="hs">Household size</Label><Input id="hs" type="number" min={1} value={f.household_size} onChange={set("household_size")} /></div>
              <div className="space-y-1.5"><Label htmlFor="cm">Commute</Label><Select id="cm" value={f.commute_mode} onChange={set("commute_mode")}><option value="">Not set</option>{Object.entries(MODE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></div>
              <div className="space-y-1.5"><Label htmlFor="cd">Distance one way (km)</Label><Input id="cd" type="number" min={0} value={f.commute_distance_km} onChange={set("commute_distance_km")} /></div>
              <div className="space-y-1.5"><Label htmlFor="cdw">Commute days/week</Label><Input id="cdw" type="number" min={0} max={7} value={f.commute_days_per_week} onChange={set("commute_days_per_week")} /></div>
              <div className="space-y-1.5"><Label htmlFor="ef">Mileage (km/L)</Label><Input id="ef" type="number" min={1} value={f.vehicle_efficiency_km_per_l} onChange={set("vehicle_efficiency_km_per_l")} /></div>
              <div className="space-y-1.5"><Label htmlFor="cf">Cooking fuel</Label><Select id="cf" value={f.cooking_fuel} onChange={set("cooking_fuel")}><option value="">Not set</option>{Object.entries(FUEL_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></div>
              <div className="space-y-1.5"><Label htmlFor="wk">Wake time</Label><Input id="wk" type="time" value={f.wake_time} onChange={set("wake_time")} /></div>
              <div className="space-y-1.5"><Label htmlFor="ws">Work/school start</Label><Input id="ws" type="time" value={f.work_start} onChange={set("work_start")} /></div>
              <div className="space-y-1.5"><Label htmlFor="we">Work/school end</Label><Input id="we" type="time" value={f.work_end} onChange={set("work_end")} /></div>
              <label className="flex items-center gap-3 rounded-xl border p-3 text-sm sm:col-span-2"><Switch checked={f.has_air_purifier} onCheckedChange={(v) => setF({ ...f, has_air_purifier: v })} />Air purifier at home</label>
              {f.has_air_purifier && <div className="space-y-1.5"><Label htmlFor="cadr">CADR (m³/h)</Label><Input id="cadr" type="number" min={0} value={f.purifier_cadr_m3h} onChange={set("purifier_cadr_m3h")} /></div>}
            </CardContent>
          </Card>
          <Button type="submit" size="lg" loading={saving}>Save changes</Button>
        </form>
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><Bot className="h-4 w-4 text-teal-600" />System status</CardTitle><CardDescription>How BreatheSafe AI is running right now</CardDescription></CardHeader>
            <CardContent className="space-y-2 text-sm">
              {health.data ? (<>
                <p className="flex justify-between"><span>AI engine</span>{health.data.ai.available ? <Badge variant="live">{health.data.ai.provider}</Badge> : <Badge variant="warning">Offline rule-based</Badge>}</p>
                {health.data.ai.message && <p className="text-xs text-muted-foreground">{health.data.ai.message}</p>}
                <p className="flex justify-between"><span>Air data</span>{health.data.demo_mode ? <Badge variant="demo">Demo mode</Badge> : <Badge variant="live">{health.data.air_quality_provider}</Badge>}</p>
                <p className="flex justify-between"><span>AQI scale</span><span className="font-medium">{health.data.aqi_standard}</span></p>
                <p className="flex justify-between"><span>Database</span><Badge variant={health.data.database ? "live" : "danger"}>{health.data.database ? "Connected" : "Unavailable"}</Badge></p>
              </>) : <p className="text-muted-foreground">Checking…</p>}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Account</CardTitle><CardDescription>{user?.email}{user?.is_demo && " · demo account"}</CardDescription></CardHeader>
            <CardContent className="flex flex-col gap-2">
              <Button variant="outline" onClick={() => { logout(); nav("/"); }}><LogOut />Sign out</Button>
              <Button variant="ghost" className="text-red-600 hover:bg-red-50 hover:text-red-700" onClick={del}><Trash2 />Delete account & data</Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
