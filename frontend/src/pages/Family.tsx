import * as React from "react";
import { Baby, Bot, CheckCircle2, Info, Pencil, ShieldAlert, Trash2, User, UserPlus, Users } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, Select } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Progress } from "@/components/ui/progress";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";
import { DataSourceBadge } from "@/components/DataSourceBadge";
import { EmptyState, ErrorState, LoadingCards, PageHeader } from "@/components/States";
import { askBreatheAI } from "@/components/ChatWidget";
import { useApi } from "@/hooks/useApi";
import { api, type ApiError } from "@/services/api";
import type { Category, FamilyMember, MemberGuidance } from "@/types";
import { AGE_LABELS } from "@/utils/format";
import { cn } from "@/lib/utils";

interface FamilyResp {
  members: FamilyMember[]; date: string; checklist_checked: string[];
  guidance: { aqi: number; category: string; family_alert: boolean; members: MemberGuidance[]; checklist: { key: string; label: string }[]; basis: string; disclaimer: string };
  conditions: { aqi: number; category: Category; is_demo: boolean; observed_at: string; location: string };
}
const STATUS = {
  ok: { label: "OK outdoors", cls: "border-forest-200 bg-forest-50 text-forest-700" },
  caution: { label: "Take care", cls: "border-amber-200 bg-amber-50 text-amber-800" },
  avoid: { label: "Stay indoors", cls: "border-red-200 bg-red-50 text-red-700" },
};
const empty = { name: "", age_group: "child", age: "", respiratory_sensitive: false, notes: "" };

export default function Family() {
  const toast = useToast();
  const { data, setData, error, loading, refetch } = useApi<FamilyResp>("/api/family");
  const [dialog, setDialog] = React.useState(false);
  const [editId, setEditId] = React.useState<number | null>(null);
  const [form, setForm] = React.useState(empty);
  const [busy, setBusy] = React.useState(false);

  const openAdd = () => { setEditId(null); setForm(empty); setDialog(true); };
  const openEdit = (m: FamilyMember) => { setEditId(m.id); setForm({ name: m.name, age_group: m.age_group, age: m.age?.toString() ?? "", respiratory_sensitive: m.respiratory_sensitive, notes: m.notes ?? "" }); setDialog(true); };
  const save = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true);
    const body = { name: form.name.trim(), age_group: form.age_group, age: form.age ? Number(form.age) : null, respiratory_sensitive: form.respiratory_sensitive, notes: form.notes || null };
    try {
      await api(editId ? `/api/family/members/${editId}` : "/api/family/members", { method: editId ? "PUT" : "POST", body });
      toast({ kind: "success", title: editId ? "Member updated" : "Member added" }); setDialog(false); refetch();
    } catch (err) { toast({ kind: "error", title: "Couldn't save", description: (err as ApiError).message }); }
    finally { setBusy(false); }
  };
  const remove = async (m: FamilyMember) => {
    if (!window.confirm(`Remove ${m.name} from your household?`)) return;
    try { await api(`/api/family/members/${m.id}`, { method: "DELETE" }); toast({ kind: "success", title: `${m.name} removed` }); refetch(); }
    catch (err) { toast({ kind: "error", title: "Couldn't remove", description: (err as ApiError).message }); }
  };
  const toggleCheck = async (key: string) => {
    if (!data) return;
    const checked = data.checklist_checked.includes(key) ? data.checklist_checked.filter((k) => k !== key) : [...data.checklist_checked, key];
    setData({ ...data, checklist_checked: checked });
    try { await api("/api/family/checklist", { method: "PUT", body: { checked } }); }
    catch (err) { toast({ kind: "error", title: "Couldn't save checklist", description: (err as ApiError).message }); refetch(); }
  };

  const guidanceFor = (id: number) => data?.guidance.members.find((g) => g.member_id === id);
  const done = data ? data.guidance.checklist.filter((c) => data.checklist_checked.includes(c.key)).length : 0;

  return (
    <div>
      <PageHeader icon={Users} title="Family Protection Mode" description="Precautionary guidance for each member of your household, based on official AQI activity guidance."
        actions={<><Button variant="outline" onClick={() => askBreatheAI("Can my children play outside today?")}><Bot />Ask about my family</Button><Button onClick={openAdd}><UserPlus />Add member</Button></>} />
      {error ? <ErrorState message={error} onRetry={refetch} /> : loading && !data ? <LoadingCards /> : data && (
        <div className="space-y-6">
          <div className={cn("flex flex-col gap-3 rounded-2xl border p-4 sm:flex-row sm:items-center", data.guidance.family_alert ? "border-orange-200 bg-orange-50" : "border-forest-200 bg-forest-50/60")}>
            {data.guidance.family_alert ? <ShieldAlert className="h-7 w-7 shrink-0 text-orange-600" /> : <CheckCircle2 className="h-7 w-7 shrink-0 text-forest-600" />}
            <div className="flex-1 text-sm">
              <p className="font-bold">{data.guidance.family_alert ? "Family AQI alert: sensitive members should limit outdoor activity" : "No family-level alert right now"}</p>
              <p className="text-muted-foreground">{data.conditions.location}: AQI <b style={{ color: data.conditions.category?.color }}>{data.conditions.aqi} ({data.conditions.category?.label})</b>. {data.guidance.basis}</p>
            </div>
            <DataSourceBadge source={{ is_demo: data.conditions.is_demo }} compact />
          </div>

          {data.members.length === 0 ? (
            <EmptyState icon={Users} title="No household members yet" description="Add children, adults or older adults to get tailored guidance and stricter alerts for sensitive members." action={<Button onClick={openAdd}><UserPlus />Add your first member</Button>} />
          ) : (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {data.members.map((m) => {
                const g = guidanceFor(m.id);
                const st = g ? STATUS[g.status] : null;
                const Icon = m.age_group === "child" ? Baby : User;
                return (
                  <Card key={m.id} className="flex flex-col">
                    <CardHeader className="flex-row items-start gap-3 space-y-0">
                      <div className="rounded-xl bg-teal-50 p-2.5 text-teal-700"><Icon className="h-5 w-5" /></div>
                      <div className="min-w-0 flex-1">
                        <CardTitle>{m.name}</CardTitle>
                        <CardDescription>{AGE_LABELS[m.age_group]}{m.age != null && `, ${m.age}`}{m.respiratory_sensitive && " · respiratory sensitivity (self-reported)"}</CardDescription>
                      </div>
                      {st && <span className={cn("shrink-0 rounded-full border px-2.5 py-0.5 text-xs font-semibold", st.cls)}>{st.label}</span>}
                    </CardHeader>
                    <CardContent className="flex flex-1 flex-col gap-3 text-sm">
                      {g && (<>
                        <p><span className="font-semibold">Outdoors: </span>{g.outdoor_guidance}</p>
                        {g.status !== "ok" && <div><p className="text-xs font-semibold uppercase text-muted-foreground">Indoor alternatives</p><ul className="mt-1 list-disc space-y-0.5 pl-4 text-muted-foreground">{g.indoor_alternatives.map((a) => <li key={a}>{a}</li>)}</ul></div>}
                        {g.tips.map((t) => <p key={t} className="rounded-lg bg-sky-50 p-2 text-xs text-sky-900">{t}</p>)}
                        {g.sensitive_group && <Badge variant="info" className="w-fit">Sensitive group (EPA definition)</Badge>}
                      </>)}
                      <div className="mt-auto flex gap-2 pt-2">
                        <Button size="sm" variant="ghost" onClick={() => openEdit(m)}><Pencil />Edit</Button>
                        <Button size="sm" variant="ghost" className="text-red-600 hover:bg-red-50" onClick={() => remove(m)}><Trash2 />Remove</Button>
                        {m.age_group === "child" && <Button size="sm" variant="ghost" className="ml-auto text-teal-700" onClick={() => askBreatheAI(`Can my ${m.age ?? ""}${m.age ? "-year-old" : ""} child ${m.name} play outside today?`)}><Bot />Ask</Button>}
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          )}

          <div className="grid gap-4 lg:grid-cols-[1.3fr_1fr]">
            <Card>
              <CardHeader><CardTitle>Family protection checklist</CardTitle><CardDescription>Today · {done}/{data.guidance.checklist.length} done</CardDescription></CardHeader>
              <CardContent className="space-y-3">
                <Progress value={(100 * done) / data.guidance.checklist.length} />
                <ul className="space-y-1.5">
                  {data.guidance.checklist.map((c) => {
                    const on = data.checklist_checked.includes(c.key);
                    return (
                      <li key={c.key}>
                        <button onClick={() => toggleCheck(c.key)} aria-pressed={on} className={cn("flex w-full items-center gap-3 rounded-xl border p-3 text-left text-sm transition", on ? "border-forest-200 bg-forest-50 text-forest-900" : "bg-white hover:bg-slate-50")}>
                          <span className={cn("flex h-5 w-5 shrink-0 items-center justify-center rounded-md border-2", on ? "border-forest-600 bg-forest-600 text-white" : "border-slate-300")}>{on && <CheckCircle2 className="h-3.5 w-3.5" />}</span>
                          <span className={on ? "line-through decoration-forest-400" : ""}>{c.label}</span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </CardContent>
            </Card>
            <Card className="bg-slate-50">
              <CardHeader><CardTitle className="flex items-center gap-2"><Info className="h-4 w-4 text-sky-600" />Important</CardTitle></CardHeader>
              <CardContent className="space-y-3 text-sm text-muted-foreground">
                <p>{data.guidance.disclaimer}</p>
                <p>Sensitive groups (per US EPA) include children, older adults, and people with heart or lung disease. Having a sensitive member lowers your family alert threshold to AQI 101 automatically.</p>
                <p>We never ask for or infer diagnoses. The optional sensitivity flag is self-reported and only makes guidance more cautious.</p>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      <Dialog open={dialog} onOpenChange={setDialog}>
        <DialogContent>
          <DialogHeader><DialogTitle>{editId ? "Edit member" : "Add household member"}</DialogTitle><DialogDescription>A nickname is fine. Only age group is required.</DialogDescription></DialogHeader>
          <form onSubmit={save} className="space-y-3">
            <div className="space-y-1.5"><Label htmlFor="n">Name or nickname</Label><Input id="n" required maxLength={80} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5"><Label htmlFor="ag">Age group</Label><Select id="ag" value={form.age_group} onChange={(e) => setForm({ ...form, age_group: e.target.value })}>{Object.entries(AGE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></div>
              <div className="space-y-1.5"><Label htmlFor="a">Age (optional)</Label><Input id="a" type="number" min={0} max={120} value={form.age} onChange={(e) => setForm({ ...form, age: e.target.value })} /></div>
            </div>
            <label className="flex items-center gap-3 rounded-xl border p-3 text-sm"><Switch checked={form.respiratory_sensitive} onCheckedChange={(v) => setForm({ ...form, respiratory_sensitive: v })} />Respiratory sensitivity (optional, self-reported)</label>
            <div className="space-y-1.5"><Label htmlFor="no">Notes (optional)</Label><Input id="no" maxLength={300} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} placeholder="e.g. likes morning walks" /></div>
            <Button type="submit" className="w-full" loading={busy} disabled={!form.name.trim()}>{editId ? "Save changes" : "Add member"}</Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
