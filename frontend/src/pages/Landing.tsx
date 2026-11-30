import * as React from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Activity, ArrowRight, Baby, Bell, Bot, CalendarCheck, CheckCircle2, Crosshair, Globe2, HeartPulse, Home, Leaf, LineChart,
  MapPin, ShieldCheck, Sparkles, User, Users, Wind,
} from "lucide-react";
import { Logo } from "@/components/Logo";
import { Button } from "@/components/ui/button";
import { AqiGauge } from "@/components/AqiGauge";
import { DataSourceBadge } from "@/components/DataSourceBadge";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/services/api";
import { useAuth } from "@/context/AuthContext";
import type { Current } from "@/types";
import { fmtTime } from "@/utils/format";

function CityIllustration() {
  return (
    <svg viewBox="0 0 520 300" className="h-auto w-full" role="img" aria-label="Illustration of a family and trees in a city under a lifting smog layer">
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#dbeefe" /><stop offset="1" stopColor="#effaf3" /></linearGradient>
        <linearGradient id="smog" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#94a3b8" stopOpacity=".0" /><stop offset=".5" stopColor="#94a3b8" stopOpacity=".35" /><stop offset="1" stopColor="#94a3b8" stopOpacity=".0" /></linearGradient>
      </defs>
      <rect width="520" height="300" rx="28" fill="url(#sky)" />
      <circle cx="420" cy="70" r="30" fill="#fde68a" opacity=".9" />
      {[[40, 120, 46, 140], [92, 90, 38, 170], [136, 140, 52, 120], [196, 70, 40, 190], [242, 110, 58, 150], [306, 95, 36, 165], [348, 130, 50, 130], [404, 105, 42, 155], [452, 140, 48, 120]].map(([x, y, w, h], i) => (
        <g key={i}><rect x={x} y={y} width={w} height={h} rx="4" fill={i % 2 ? "#cbd5e1" : "#e2e8f0"} />
          {Array.from({ length: Math.floor(h / 22) }).map((_, j) => <rect key={j} x={x + 8} y={y + 10 + j * 22} width={w - 16} height="8" rx="2" fill="#f8fafc" opacity=".8" />)}
        </g>
      ))}
      <g className="animate-drift"><rect x="-120" y="120" width="340" height="40" rx="20" fill="url(#smog)" /></g>
      <g className="animate-drift" style={{ animationDelay: "-12s" }}><rect x="-140" y="170" width="380" height="36" rx="18" fill="url(#smog)" /></g>
      <rect x="0" y="250" width="520" height="50" fill="#b3e6c8" />
      <path d="M0 252 Q130 236 260 250 T520 248 V300 H0z" fill="#80d2a7" />
      {[[60, 235], [470, 232], [300, 238]].map(([x, y], i) => (
        <g key={i} className="animate-float" style={{ animationDelay: `${i * 0.8}s` }}>
          <rect x={x - 3} y={y} width="6" height="22" fill="#7c5a3a" /><circle cx={x} cy={y - 8} r="20" fill="#289b66" /><circle cx={x + 10} cy={y - 2} r="12" fill="#4bb781" />
        </g>
      ))}
      <g transform="translate(160 196)">
        <circle cx="20" cy="8" r="9" fill="#0a6964" /><rect x="10" y="18" width="20" height="36" rx="10" fill="#0ca598" />
        <circle cx="52" cy="14" r="8" fill="#166444" /><rect x="43" y="23" width="18" height="31" rx="9" fill="#289b66" />
        <circle cx="80" cy="26" r="6" fill="#0a6964" /><rect x="73" y="33" width="14" height="21" rx="7" fill="#55dbcc" />
        <path d="M30 34 L43 36 M61 38 L73 41" stroke="#0f172a" strokeWidth="2" strokeLinecap="round" />
      </g>
      <g transform="translate(330 60)">
        <rect width="150" height="58" rx="14" fill="#fff" opacity=".95" />
        <circle cx="26" cy="29" r="14" fill="#16a34a" opacity=".15" /><path d="M20 30l5 5 9-11" stroke="#16a34a" strokeWidth="3" fill="none" strokeLinecap="round" />
        <text x="48" y="25" fontSize="11" fontWeight="700" fill="#0f172a">Best window</text>
        <text x="48" y="42" fontSize="10" fill="#64748b">Forecast-based timing</text>
      </g>
    </svg>
  );
}

function LiveAirCard() {
  const [data, setData] = React.useState<Current | null>(null);
  const [err, setErr] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  const load = React.useCallback(async (q = "") => {
    setErr(null);
    try { setData(await api<Current>(`/api/air-quality/current${q}`)); } catch (e) { setErr((e as Error).message); }
  }, []);
  React.useEffect(() => { load(); }, [load]);
  const locate = () => {
    if (!navigator.geolocation) return;
    setBusy(true);
    navigator.geolocation.getCurrentPosition(async (p) => {
      let name = "Your location";
      try { name = (await api<{ name: string }>(`/api/users/locations/reverse?lat=${p.coords.latitude}&lon=${p.coords.longitude}`)).name; } catch { /* keep default */ }
      await load(`?lat=${p.coords.latitude}&lon=${p.coords.longitude}&name=${encodeURIComponent(name)}`);
      setBusy(false);
    }, () => setBusy(false), { timeout: 10000 });
  };
  return (
    <div className="relative rounded-3xl border bg-white/90 p-5 shadow-lift backdrop-blur">
      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-1.5 text-sm font-semibold"><MapPin className="h-4 w-4 shrink-0 text-teal-600" /><span className="truncate">{data?.location.name ?? "Loading…"}</span></div>
        {data && <DataSourceBadge source={data.source} compact />}
      </div>
      {err ? <p className="py-10 text-center text-sm text-red-600">{err}</p> : !data ? (
        <div className="space-y-3 py-6"><Skeleton className="mx-auto h-28 w-48" /><Skeleton className="mx-auto h-4 w-32" /></div>
      ) : (
        <>
          <AqiGauge aqi={data.aqi} category={data.category} size={230} standard={data.aqi_standard} />
          <div className="mt-3 grid grid-cols-3 gap-2 text-center">
            <div className="rounded-xl bg-sky-50 p-2"><p className="text-[11px] text-sky-700">PM2.5</p><p className="font-bold">{data.pollutants.pm2_5 ?? "—"}</p></div>
            <div className="rounded-xl bg-sky-50 p-2"><p className="text-[11px] text-sky-700">PM10</p><p className="font-bold">{data.pollutants.pm10 ?? "—"}</p></div>
            <div className="rounded-xl bg-teal-50 p-2"><p className="text-[11px] text-teal-700">Wind</p><p className="font-bold">{data.weather?.wind_speed_kmh ?? "—"}<span className="text-[10px]"> km/h</span></p></div>
          </div>
          <p className="mt-3 text-xs text-muted-foreground">{data.health_advisory.general}</p>
          <div className="mt-3 flex items-center justify-between text-[11px] text-muted-foreground">
            <span>Updated {fmtTime(data.observed_at)} local · μg/m³</span>
            <button onClick={locate} className="flex items-center gap-1 font-semibold text-teal-700 hover:underline" disabled={busy}><Crosshair className="h-3 w-3" />{busy ? "Locating…" : "My location"}</button>
          </div>
        </>
      )}
    </div>
  );
}

const FEATURES = [
  { icon: Activity, title: "Live air dashboard", text: "AQI, PM2.5, PM10, weather and hourly forecasts on the US EPA scale - clearly labelled with source and timestamp." },
  { icon: Bot, title: "Breathe AI chatbot", text: "Ask anything. It checks live data for your location first, then answers for your family - never inventing numbers." },
  { icon: CalendarCheck, title: "Daily air-safe plan", text: "A schedule that adapts to today's forecast and your routine: when to ventilate, exercise, commute." },
  { icon: Home, title: "Indoor air optimizer", text: "Room-by-room risk, purifier sizing by CADR, filter reminders - with honest evidence ratings." },
  { icon: Leaf, title: "Greener choices", text: "Compare transport, cooking and energy alternatives with transparent CO2 and money estimates." },
  { icon: Users, title: "Family protection", text: "Guidance for children, older adults and sensitive members, plus a daily protection checklist." },
  { icon: Globe2, title: "Community impact", text: "Clean-air challenges, carpools and tree-planting drives - with privacy-safe participation boards." },
  { icon: Bell, title: "Smart alerts", text: "Know when AQI crosses your threshold, PM2.5 spikes, or the forecast worsens." },
];

export default function Landing() {
  const { user } = useAuth();
  const cta = user ? (user.household?.onboarding_completed ? "/dashboard" : "/onboarding") : "/register";
  return (
    <div className="min-h-screen bg-white">
      <header className="glass sticky top-0 z-30 border-b">
        <div className="container flex h-16 items-center justify-between gap-4">
          <Logo />
          <nav className="hidden items-center gap-6 text-sm font-medium text-slate-600 md:flex">
            <a href="#how" className="hover:text-forest-700">How it works</a>
            <a href="#features" className="hover:text-forest-700">Features</a>
            <a href="#families" className="hover:text-forest-700">For families</a>
            <a href="#impact" className="hover:text-forest-700">Impact</a>
          </nav>
          <div className="flex items-center gap-2">
            {!user && <Button variant="ghost" asChild className="hidden sm:inline-flex"><Link to="/login">Sign in</Link></Button>}
            <Button asChild><Link to={cta}>{user ? "Open app" : "Get Started"}</Link></Button>
          </div>
        </div>
      </header>

      <section className="hero-gradient">
        <div className="container grid items-center gap-10 py-12 lg:grid-cols-[1.1fr_.9fr] lg:py-20">
          <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-white px-3 py-1 text-xs font-semibold text-teal-700 shadow-sm">
              <Sparkles className="h-3.5 w-3.5" />GenAI assistant for winter smog season
            </span>
            <h1 className="mt-5 text-4xl font-extrabold leading-[1.05] sm:text-5xl lg:text-6xl">
              Breathe Better.<br /><span className="text-gradient">Live Smarter.</span>
            </h1>
            <p className="mt-5 max-w-xl text-lg text-slate-600">
              BreatheSafe AI turns live air-quality data into a personal plan for your family - when to go out, how to clean
              the air at home, and greener daily choices - with the impact of every step explained.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button size="lg" asChild><Link to={cta}>Get Started<ArrowRight /></Link></Button>
              <Button size="lg" variant="outline" asChild><a href="#features">Explore Features</a></Button>
            </div>
            <div className="mt-6 flex flex-wrap gap-x-5 gap-y-2 text-sm text-slate-600">
              {["Free live data (Open-Meteo)", "No invented numbers", "Demo account included"].map((t) => (
                <span key={t} className="flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4 text-forest-600" />{t}</span>
              ))}
            </div>
          </motion.div>
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, delay: 0.15 }} className="relative">
            <div className="relative overflow-hidden rounded-[28px]"><CityIllustration /></div>
            <div className="relative -mt-24 ml-auto w-[88%] sm:-mt-32 sm:w-[70%]"><LiveAirCard /></div>
          </motion.div>
        </div>
      </section>

      <section id="how" className="container py-16 lg:py-24">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-sm font-semibold uppercase tracking-wider text-teal-600">How it works</p>
          <h2 className="mt-2 text-3xl font-bold sm:text-4xl">From live data to a plan you can follow</h2>
        </div>
        <div className="mt-12 grid gap-6 md:grid-cols-4">
          {[
            { icon: MapPin, t: "Tell us about your home", d: "City, commute, cooking fuel, purifier - skip anything you like." },
            { icon: Wind, t: "We read the air", d: "Live AQI, PM2.5, PM10, weather and a 72-hour forecast for your location." },
            { icon: ShieldCheck, t: "Rules flag the risks", d: "Official AQI thresholds decide warnings - never the AI alone." },
            { icon: Sparkles, t: "AI personalises", d: "Breathe AI explains each step for your family and its real impact." },
          ].map((s, i) => (
            <motion.div key={s.t} initial={{ opacity: 0, y: 12 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.08 }}
              className="relative rounded-2xl border bg-white p-6 shadow-soft">
              <span className="absolute right-5 top-5 text-4xl font-extrabold text-slate-100">{i + 1}</span>
              <div className="w-fit rounded-xl bg-forest-50 p-2.5 text-forest-700"><s.icon className="h-5 w-5" /></div>
              <h3 className="mt-4 font-semibold">{s.t}</h3>
              <p className="mt-1 text-sm text-muted-foreground">{s.d}</p>
            </motion.div>
          ))}
        </div>
      </section>

      <section id="features" className="bg-slate-50/70 py-16 lg:py-24">
        <div className="container">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-sm font-semibold uppercase tracking-wider text-teal-600">Key features</p>
            <h2 className="mt-2 text-3xl font-bold sm:text-4xl">Everything your household needs this smog season</h2>
          </div>
          <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {FEATURES.map((f, i) => (
              <motion.div key={f.title} initial={{ opacity: 0, y: 12 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.05 }}
                className="rounded-2xl border bg-white p-5 shadow-soft transition-shadow hover:shadow-lift">
                <div className="w-fit rounded-xl bg-gradient-to-br from-forest-600 to-teal-500 p-2.5 text-white"><f.icon className="h-5 w-5" /></div>
                <h3 className="mt-4 font-semibold">{f.title}</h3>
                <p className="mt-1.5 text-sm text-muted-foreground">{f.text}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      <section id="families" className="container grid items-center gap-10 py-16 lg:grid-cols-2 lg:py-24">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wider text-teal-600">Benefits for families</p>
          <h2 className="mt-2 text-3xl font-bold sm:text-4xl">Protect the people who breathe the most</h2>
          <p className="mt-4 text-slate-600">Children breathe more air for their size; older adults and people with heart or lung conditions are more sensitive. BreatheSafe AI adapts guidance to each member - without diagnosing anyone.</p>
          <ul className="mt-6 space-y-3">
            {[
              [Baby, "Know when kids can play outside, and get indoor play ideas when they can't"],
              [HeartPulse, "Stricter alerts automatically when sensitive members are in your household"],
              [Home, "A clean-air room plan: correctly sized purifier, closed windows at peak hours"],
              [LineChart, "Track your estimated exposure and see what lowers it most"],
            ].map(([Icon, t]) => {
              const I = Icon as React.ComponentType<{ className?: string }>;
              return <li key={t as string} className="flex gap-3"><div className="rounded-lg bg-teal-50 p-2 text-teal-700"><I className="h-4 w-4" /></div><span className="pt-1 text-slate-700">{t as string}</span></li>;
            })}
          </ul>
        </div>
        <div className="grid grid-cols-2 gap-4">
          {[["Ages", "Children, adults & older adults"], ["Guidance", "Based on US EPA activity advice"], ["Checklist", "Daily family protection steps"], ["Privacy", "No exact addresses ever shared"]].map(([a, b], i) => (
            <div key={a} className={`rounded-2xl p-5 ${i % 3 === 0 ? "bg-forest-700 text-white" : "border bg-white shadow-soft"}`}>
              <p className={`text-sm font-semibold ${i % 3 === 0 ? "text-teal-200" : "text-teal-600"}`}>{a}</p>
              <p className="mt-2 text-lg font-bold leading-snug">{b}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="impact" className="bg-gradient-to-br from-forest-900 via-forest-800 to-teal-800 py-16 text-white lg:py-24">
        <div className="container">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-sm font-semibold uppercase tracking-wider text-teal-200">Sustainability impact</p>
            <h2 className="mt-2 text-3xl font-bold sm:text-4xl">Honest about what each action changes</h2>
            <p className="mt-4 text-teal-50/80">We never blur these three. Cutting your household's CO2 is real and worthwhile - but it is not a measured drop in today's AQI.</p>
          </div>
          <div className="mt-12 grid gap-5 md:grid-cols-3">
            {[
              { icon: User, t: "Personal exposure", d: "How much pollution you breathe. Lowered by timing, filtration, well-fitted respirators and staying indoors at peaks.", ex: "e.g. HEPA purifier: ~30-70% lower PM2.5 in the treated room" },
              { icon: Home, t: "Household emissions", d: "What your home and travel release. Lowered by transport, cooking fuel, energy use and never burning waste.", ex: "e.g. metro 3 days/week: kg CO2 & money saved per month" },
              { icon: Users, t: "Community emissions", d: "Many households' reductions added up. Only at this scale do choices start to matter for city air.", ex: "e.g. vehicle-km avoided by all challenge participants" },
            ].map((c) => (
              <div key={c.t} className="rounded-2xl border border-white/10 bg-white/5 p-6 backdrop-blur">
                <c.icon className="h-6 w-6 text-teal-200" />
                <h3 className="mt-3 text-lg font-semibold">{c.t}</h3>
                <p className="mt-2 text-sm text-teal-50/80">{c.d}</p>
                <p className="mt-4 rounded-lg bg-white/10 p-2.5 text-xs text-teal-100">{c.ex}</p>
              </div>
            ))}
          </div>
          <div className="mt-10 text-center"><Button size="lg" variant="secondary" asChild><Link to={cta}>Start your family's plan<ArrowRight /></Link></Button></div>
        </div>
      </section>

      <footer className="border-t bg-white">
        <div className="container flex flex-col gap-6 py-10 md:flex-row md:items-start md:justify-between">
          <div className="max-w-sm">
            <Logo />
            <p className="mt-3 text-sm text-muted-foreground">General guidance only, not medical advice. AQI values use the US EPA scale from modelled (CAMS) data via Open-Meteo; they may differ from local monitoring stations.</p>
          </div>
          <div className="grid grid-cols-2 gap-8 text-sm">
            <div className="space-y-2"><p className="font-semibold">Product</p><a href="#features" className="block text-muted-foreground hover:text-foreground">Features</a><Link to="/register" className="block text-muted-foreground hover:text-foreground">Create account</Link><Link to="/login" className="block text-muted-foreground hover:text-foreground">Sign in</Link></div>
            <div className="space-y-2"><p className="font-semibold">Data</p><a href="https://open-meteo.com/" target="_blank" rel="noreferrer" className="block text-muted-foreground hover:text-foreground">Open-Meteo</a><a href="https://www.airnow.gov/aqi/aqi-basics/" target="_blank" rel="noreferrer" className="block text-muted-foreground hover:text-foreground">AQI basics (EPA)</a><a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer" className="block text-muted-foreground hover:text-foreground">OpenStreetMap</a></div>
          </div>
        </div>
        <p className="border-t py-4 text-center text-xs text-muted-foreground">© {new Date().getFullYear()} BreatheSafe AI · Built for cleaner air</p>
      </footer>
    </div>
  );
}
