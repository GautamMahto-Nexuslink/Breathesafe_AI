import * as React from "react";
import { Crosshair, Loader2, MapPin, Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { api } from "@/services/api";

export interface PickedLocation { city: string; latitude: number; longitude: number; timezone?: string | null }
interface GeoResult { label: string; name: string; latitude: number; longitude: number; timezone: string | null }

export function LocationSearch({ value, onPick }: { value?: string; onPick: (l: PickedLocation) => void }) {
  const [q, setQ] = React.useState(value ?? "");
  const [results, setResults] = React.useState<GeoResult[]>([]);
  const [loading, setLoading] = React.useState(false);
  const [geoBusy, setGeoBusy] = React.useState(false);
  const [msg, setMsg] = React.useState<string | null>(null);
  const [open, setOpen] = React.useState(false);

  React.useEffect(() => {
    if (q.trim().length < 2 || q === value) { setResults([]); return; }
    const t = setTimeout(async () => {
      setLoading(true);
      try { setResults((await api<{ results: GeoResult[] }>(`/api/users/locations/search?q=${encodeURIComponent(q.trim())}`)).results); setOpen(true); }
      catch { setResults([]); } finally { setLoading(false); }
    }, 350);
    return () => clearTimeout(t);
  }, [q, value]);

  const useMyLocation = () => {
    if (!navigator.geolocation) { setMsg("Geolocation isn't available in this browser."); return; }
    setGeoBusy(true); setMsg(null);
    navigator.geolocation.getCurrentPosition(async (pos) => {
      const { latitude, longitude } = pos.coords;
      try {
        const r = await api<{ name: string }>(`/api/users/locations/reverse?lat=${latitude}&lon=${longitude}`);
        setQ(r.name); onPick({ city: r.name, latitude, longitude });
      } catch { onPick({ city: `${latitude.toFixed(3)}, ${longitude.toFixed(3)}`, latitude, longitude }); }
      setGeoBusy(false);
    }, () => { setMsg("Location permission denied - search for your city instead."); setGeoBusy(false); }, { timeout: 10000 });
  };

  return (
    <div className="relative">
      <div className="flex gap-2">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} onFocus={() => results.length && setOpen(true)} placeholder="Search your city…" className="pl-9" aria-label="Search city" />
          {loading && <Loader2 className="absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 animate-spin text-muted-foreground" />}
        </div>
        <Button type="button" variant="outline" onClick={useMyLocation} loading={geoBusy} title="Use my current location"><Crosshair /><span className="hidden sm:inline">Use my location</span></Button>
      </div>
      {msg && <p className="mt-1 text-xs text-amber-700">{msg}</p>}
      {open && results.length > 0 && (
        <ul className="absolute z-30 mt-1 max-h-64 w-full overflow-auto rounded-xl border bg-white p-1 shadow-lift">
          {results.map((r) => (
            <li key={`${r.latitude},${r.longitude}`}>
              <button type="button" className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm hover:bg-secondary"
                onClick={() => { setQ(r.label); setOpen(false); onPick({ city: r.name, latitude: r.latitude, longitude: r.longitude, timezone: r.timezone }); }}>
                <MapPin className="h-4 w-4 text-teal-600" />{r.label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
