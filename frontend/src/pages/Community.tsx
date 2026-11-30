import * as React from "react";
import { CalendarDays, Car, Globe2, Heart, Leaf, MapPin, MessageSquare, Plus, Shield, Sprout, Trash2, Trophy, Users } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, Select, Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";
import { HistoryChart } from "@/components/charts/AirCharts";
import { DataSourceBadge } from "@/components/DataSourceBadge";
import { EmptyState, ErrorState, LoadingCards, PageHeader } from "@/components/States";
import { useApi } from "@/hooks/useApi";
import { api, type ApiError } from "@/services/api";
import type { DailyRow, Source } from "@/types";
import { fmt12, fmtDay, relTime } from "@/utils/format";
import { cn } from "@/lib/utils";

interface Challenge { id: number; title: string; description: string; category: string; action_label: string; points_per_action: number; co2_kg_per_action: number; methodology: string; start_date: string; end_date: string; status: string; participants: number; total_actions: number; estimated_co2_kg: number; joined: boolean; my_actions: number; my_points: number }
interface Resp {
  city: string; air_quality_trend: { daily: DailyRow[]; source: Source };
  stats: { members: number; challenge_participants: number; committed_households: number; monthly_co2_kg_from_commitments: number; monthly_vehicle_km_avoided: number; co2_kg_from_challenge_actions: number; note: string };
  leaderboard: { rank: number; name: string; points: number; actions: number; is_you: boolean }[]; leaderboard_note: string;
  challenges: Challenge[];
  posts: { id: number; author: string; category: string; content: string; likes: number; liked: boolean; is_mine: boolean; created_at: string }[];
  carpools: { id: number; from_area: string; to_area: string; departure_time: string; seats: number; members: number; joined: boolean; is_mine: boolean }[];
  events: { id: number; title: string; type: string; description: string; date: string; time: string; area: string; attendees: number; going: boolean }[];
  privacy: string;
}

export default function Community() {
  const toast = useToast();
  const { data, error, loading, refetch } = useApi<Resp>("/api/community");
  const [busy, setBusy] = React.useState<string | null>(null);
  const [post, setPost] = React.useState({ content: "", category: "tip" });
  const [cp, setCp] = React.useState({ from_area: "", to_area: "", departure_time: "08:30", seats: 3 });
  const [ev, setEv] = React.useState({ title: "", type: "tree_planting", description: "", date: "", time: "10:00", area: "" });
  const [dlg, setDlg] = React.useState<"carpool" | "event" | null>(null);

  const act = async (key: string, fn: () => Promise<unknown>, ok?: string) => {
    setBusy(key);
    try { await fn(); if (ok) toast({ kind: "success", title: ok }); refetch(); return true; }
    catch (e) { toast({ kind: "error", title: "Couldn't complete that", description: (e as ApiError).message }); return false; }
    finally { setBusy(null); }
  };

  const s = data?.stats;
  return (
    <div>
      <PageHeader icon={Globe2} title="Community Impact" description={`Join neighbours${data ? ` in ${data.city}` : ""} in clean-air challenges, carpools and tree-planting drives.`} />
      {error ? <ErrorState message={error} onRetry={refetch} /> : loading && !data ? <LoadingCards /> : data && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {[
              { icon: Users, label: "Members", value: s!.members, sub: `${s!.challenge_participants} in challenges` },
              { icon: Leaf, label: "Est. CO₂ avoided / month", value: `${s!.monthly_co2_kg_from_commitments} kg`, sub: `${s!.committed_households} committed households` },
              { icon: Car, label: "Vehicle-km avoided / month", value: s!.monthly_vehicle_km_avoided, sub: "from transport commitments" },
              { icon: Trophy, label: "CO₂ from challenge actions", value: `${s!.co2_kg_from_challenge_actions} kg`, sub: "estimated, cumulative" },
            ].map((t) => (
              <Card key={t.label}><CardContent className="p-4">
                <div className="flex items-center gap-2 text-xs font-medium text-muted-foreground"><t.icon className="h-4 w-4 text-teal-600" />{t.label}</div>
                <p className="mt-2 text-2xl font-bold">{t.value}</p><p className="text-xs text-muted-foreground">{t.sub}</p>
              </CardContent></Card>
            ))}
          </div>
          <p className="-mt-3 text-xs text-muted-foreground">{s!.note}</p>

          <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
            <Card>
              <CardHeader className="flex-row items-center justify-between space-y-0"><div><CardTitle>Local air quality trend</CardTitle><CardDescription>{data.city} · daily average AQI, last 7 days</CardDescription></div><DataSourceBadge source={data.air_quality_trend.source} compact /></CardHeader>
              <CardContent><HistoryChart data={data.air_quality_trend.daily} height={220} /></CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><Trophy className="h-4 w-4 text-amber-500" />Participation leaderboard</CardTitle><CardDescription>{data.leaderboard_note}</CardDescription></CardHeader>
              <CardContent>
                {data.leaderboard.length === 0 ? <p className="text-sm text-muted-foreground">No participants yet - be the first!</p> : (
                  <ol className="space-y-1.5">{data.leaderboard.map((r) => (
                    <li key={r.rank} className={cn("flex items-center gap-3 rounded-xl px-3 py-2 text-sm", r.is_you ? "bg-forest-50 ring-1 ring-forest-200" : "bg-slate-50")}>
                      <span className={cn("flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold", r.rank === 1 ? "bg-amber-400 text-white" : r.rank === 2 ? "bg-slate-300" : r.rank === 3 ? "bg-orange-300" : "bg-white")}>{r.rank}</span>
                      <span className="flex-1 font-medium">{r.name}{r.is_you && " (you)"}</span>
                      <span className="text-xs text-muted-foreground">{r.actions} actions</span><b className="tabular-nums">{r.points} pts</b>
                    </li>))}</ol>
                )}
                <p className="mt-3 flex gap-1.5 text-[11px] text-muted-foreground"><Shield className="h-3.5 w-3.5 shrink-0" />{data.privacy}</p>
              </CardContent>
            </Card>
          </div>

          <Tabs defaultValue="challenges">
            <TabsList>
              <TabsTrigger value="challenges"><Trophy />Challenges</TabsTrigger><TabsTrigger value="carpool"><Car />Carpooling</TabsTrigger>
              <TabsTrigger value="events"><Sprout />Events</TabsTrigger><TabsTrigger value="share"><MessageSquare />Share practices</TabsTrigger>
            </TabsList>
            <TabsContent value="challenges">
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {data.challenges.map((c) => (
                  <Card key={c.id} className={cn("flex flex-col", c.joined && "ring-2 ring-teal-400")}>
                    <CardHeader>
                      <div className="flex flex-wrap gap-1.5"><Badge variant="teal" className="capitalize">{c.category}</Badge><Badge variant={c.status === "active" ? "live" : "outline"} className="capitalize">{c.status}</Badge></div>
                      <CardTitle className="pt-1">{c.title}</CardTitle><CardDescription>{c.description}</CardDescription>
                    </CardHeader>
                    <CardContent className="flex flex-1 flex-col gap-3 text-sm">
                      <div className="grid grid-cols-3 gap-2 text-center text-xs">
                        <div className="rounded-lg bg-slate-50 p-2"><p className="font-bold">{c.participants}</p><p className="text-muted-foreground">joined</p></div>
                        <div className="rounded-lg bg-slate-50 p-2"><p className="font-bold">{c.total_actions}</p><p className="text-muted-foreground">actions</p></div>
                        <div className="rounded-lg bg-forest-50 p-2"><p className="font-bold text-forest-800">{c.estimated_co2_kg} kg</p><p className="text-muted-foreground">CO₂ est.</p></div>
                      </div>
                      <p className="text-xs text-muted-foreground">{fmtDay(c.start_date)} – {fmtDay(c.end_date)} · {c.points_per_action} pts per action</p>
                      <details className="text-xs text-muted-foreground"><summary className="cursor-pointer font-semibold text-teal-700">How CO₂ is estimated</summary><p className="mt-1">{c.methodology}</p></details>
                      {c.joined && <p className="rounded-lg bg-teal-50 p-2 text-xs text-teal-900">You: {c.my_actions} actions · {c.my_points} points</p>}
                      <div className="mt-auto flex gap-2">
                        {!c.joined ? <Button size="sm" className="flex-1" disabled={c.status === "ended"} loading={busy === `j${c.id}`} onClick={() => act(`j${c.id}`, () => api("/api/community/challenges/join", { method: "POST", body: { challenge_id: c.id } }), `Joined “${c.title}”`)}><Plus />Join challenge</Button> : (<>
                          <Button size="sm" className="flex-1" disabled={c.status !== "active"} loading={busy === `p${c.id}`} onClick={() => act(`p${c.id}`, () => api(`/api/community/challenges/${c.id}/progress`, { method: "POST", body: { actions: 1 } }), `+${c.points_per_action} points`)}>{c.action_label}</Button>
                          <Button size="sm" variant="ghost" loading={busy === `l${c.id}`} onClick={() => act(`l${c.id}`, () => api(`/api/community/challenges/${c.id}/leave`, { method: "POST" }), "Left challenge")}>Leave</Button>
                        </>)}
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </TabsContent>
            <TabsContent value="carpool">
              <div className="mb-4 flex justify-between gap-2"><p className="text-sm text-muted-foreground">Neighbourhood-level routes only - never exact addresses.</p><Button size="sm" onClick={() => setDlg("carpool")}><Plus />Offer a carpool</Button></div>
              {data.carpools.length === 0 ? <EmptyState icon={Car} title="No carpools yet" description="Start one for your route." /> : (
                <div className="grid gap-3 md:grid-cols-2">{data.carpools.map((g) => (
                  <Card key={g.id}><CardContent className="flex items-center gap-4 p-4">
                    <div className="rounded-xl bg-sky-50 p-3 text-sky-700"><Car className="h-5 w-5" /></div>
                    <div className="min-w-0 flex-1 text-sm"><p className="font-semibold">{g.from_area} → {g.to_area}</p><p className="text-muted-foreground">Leaves {fmt12(g.departure_time)} · {g.members}/{g.seats + 1} people</p></div>
                    {g.is_mine ? <Badge variant="live">Your group</Badge> : <Button size="sm" variant={g.joined ? "secondary" : "default"} loading={busy === `c${g.id}`} onClick={() => act(`c${g.id}`, () => api(`/api/community/carpools/${g.id}/join`, { method: "POST" }), g.joined ? "Left carpool" : "Joined carpool")}>{g.joined ? "Joined" : "Join"}</Button>}
                  </CardContent></Card>))}</div>
              )}
            </TabsContent>
            <TabsContent value="events">
              <div className="mb-4 flex justify-between gap-2"><p className="text-sm text-muted-foreground">Tree planting, clean-ups and awareness drives near you.</p><Button size="sm" onClick={() => setDlg("event")}><Plus />Create event</Button></div>
              {data.events.length === 0 ? <EmptyState icon={CalendarDays} title="No upcoming events" /> : (
                <div className="grid gap-3 md:grid-cols-2">{data.events.map((e) => (
                  <Card key={e.id}><CardContent className="flex gap-4 p-4">
                    <div className="flex w-14 shrink-0 flex-col items-center justify-center rounded-xl bg-forest-50 py-2 text-forest-800"><span className="text-xs font-semibold uppercase">{new Date(e.date + "T12:00").toLocaleDateString([], { month: "short" })}</span><span className="text-xl font-extrabold">{new Date(e.date + "T12:00").getDate()}</span></div>
                    <div className="min-w-0 flex-1 text-sm">
                      <p className="font-semibold">{e.title}</p><p className="mt-0.5 flex items-center gap-1 text-muted-foreground"><MapPin className="h-3.5 w-3.5" />{e.area} · {fmt12(e.time)}</p>
                      <p className="mt-1 text-muted-foreground">{e.description}</p>
                      <div className="mt-2 flex items-center gap-2"><Button size="sm" variant={e.going ? "secondary" : "default"} loading={busy === `e${e.id}`} onClick={() => act(`e${e.id}`, () => api(`/api/community/events/${e.id}/rsvp`, { method: "POST" }), e.going ? "RSVP removed" : "You're going!")}>{e.going ? "Going ✓" : "RSVP"}</Button><span className="text-xs text-muted-foreground">{e.attendees} going</span></div>
                    </div>
                  </CardContent></Card>))}</div>
              )}
            </TabsContent>
            <TabsContent value="share">
              <Card className="mb-4"><CardContent className="space-y-3 p-4">
                <Label htmlFor="post">Share a sustainable practice or tip</Label>
                <Textarea id="post" maxLength={600} value={post.content} onChange={(e) => setPost({ ...post, content: e.target.value })} placeholder="e.g. Our society composts dry leaves instead of burning them…" />
                <div className="flex flex-wrap items-center gap-2">
                  <Select value={post.category} onChange={(e) => setPost({ ...post, category: e.target.value })} className="w-40" aria-label="Category">{["tip", "transport", "indoor", "waste", "energy", "question"].map((c) => <option key={c} value={c}>{c[0].toUpperCase() + c.slice(1)}</option>)}</Select>
                  <span className="text-xs text-muted-foreground">{post.content.length}/600 · shown with your public alias only</span>
                  <Button className="ml-auto" size="sm" disabled={post.content.trim().length < 3} loading={busy === "post"} onClick={async () => { if (await act("post", () => api("/api/community/posts", { method: "POST", body: post }), "Shared with the community")) setPost({ content: "", category: "tip" }); }}>Share</Button>
                </div>
              </CardContent></Card>
              <div className="space-y-3">{data.posts.map((p) => (
                <Card key={p.id}><CardContent className="p-4 text-sm">
                  <div className="flex items-center gap-2"><span className="flex h-8 w-8 items-center justify-center rounded-full bg-teal-100 font-bold text-teal-800">{p.author[0]}</span><div><p className="font-semibold">{p.author}</p><p className="text-xs text-muted-foreground">{relTime(p.created_at)}</p></div><Badge variant="outline" className="ml-auto capitalize">{p.category}</Badge></div>
                  <p className="mt-2 whitespace-pre-line">{p.content}</p>
                  <div className="mt-2 flex gap-2">
                    <Button size="sm" variant="ghost" className={p.liked ? "text-red-600" : ""} onClick={() => act(`lk${p.id}`, () => api(`/api/community/posts/${p.id}/like`, { method: "POST" }))}><Heart className={p.liked ? "fill-current" : ""} />{p.likes}</Button>
                    {p.is_mine && <Button size="sm" variant="ghost" className="text-red-600" onClick={() => act(`dp${p.id}`, () => api(`/api/community/posts/${p.id}`, { method: "DELETE" }), "Post deleted")}><Trash2 />Delete</Button>}
                  </div>
                </CardContent></Card>))}</div>
            </TabsContent>
          </Tabs>
        </div>
      )}

      <Dialog open={dlg === "carpool"} onOpenChange={(o) => setDlg(o ? "carpool" : null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Offer a carpool</DialogTitle><DialogDescription>Use neighbourhood names only - don't enter your exact address.</DialogDescription></DialogHeader>
          <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); if (await act("newcp", () => api("/api/community/carpools", { method: "POST", body: cp }), "Carpool created")) setDlg(null); }}>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5"><Label htmlFor="fa">From area</Label><Input id="fa" required minLength={2} value={cp.from_area} onChange={(e) => setCp({ ...cp, from_area: e.target.value })} /></div>
              <div className="space-y-1.5"><Label htmlFor="ta">To area</Label><Input id="ta" required minLength={2} value={cp.to_area} onChange={(e) => setCp({ ...cp, to_area: e.target.value })} /></div>
              <div className="space-y-1.5"><Label htmlFor="dt">Departure</Label><Input id="dt" type="time" required value={cp.departure_time} onChange={(e) => setCp({ ...cp, departure_time: e.target.value })} /></div>
              <div className="space-y-1.5"><Label htmlFor="se">Seats offered</Label><Input id="se" type="number" min={1} max={8} value={cp.seats} onChange={(e) => setCp({ ...cp, seats: Number(e.target.value) })} /></div>
            </div>
            <Button type="submit" className="w-full" loading={busy === "newcp"}>Create carpool</Button>
          </form>
        </DialogContent>
      </Dialog>
      <Dialog open={dlg === "event"} onOpenChange={(o) => setDlg(o ? "event" : null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Create a community event</DialogTitle><DialogDescription>Public meeting points only (parks, community centres).</DialogDescription></DialogHeader>
          <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); if (await act("newev", () => api("/api/community/events", { method: "POST", body: ev }), "Event created")) setDlg(null); }}>
            <div className="space-y-1.5"><Label htmlFor="et">Title</Label><Input id="et" required minLength={3} value={ev.title} onChange={(e) => setEv({ ...ev, title: e.target.value })} /></div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5"><Label htmlFor="ety">Type</Label><Select id="ety" value={ev.type} onChange={(e) => setEv({ ...ev, type: e.target.value })}><option value="tree_planting">Tree planting</option><option value="cleanup">Clean-up</option><option value="awareness">Awareness</option><option value="carpool_day">Carpool day</option></Select></div>
              <div className="space-y-1.5"><Label htmlFor="ea">Meeting point</Label><Input id="ea" required minLength={2} value={ev.area} onChange={(e) => setEv({ ...ev, area: e.target.value })} /></div>
              <div className="space-y-1.5"><Label htmlFor="ed">Date</Label><Input id="ed" type="date" required min={new Date().toISOString().slice(0, 10)} value={ev.date} onChange={(e) => setEv({ ...ev, date: e.target.value })} /></div>
              <div className="space-y-1.5"><Label htmlFor="eti">Time</Label><Input id="eti" type="time" required value={ev.time} onChange={(e) => setEv({ ...ev, time: e.target.value })} /></div>
            </div>
            <div className="space-y-1.5"><Label htmlFor="ede">Description</Label><Textarea id="ede" required minLength={3} maxLength={1000} value={ev.description} onChange={(e) => setEv({ ...ev, description: e.target.value })} /></div>
            <Button type="submit" className="w-full" loading={busy === "newev"}>Create event</Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
