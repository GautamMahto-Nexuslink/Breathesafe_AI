import * as React from "react";
import { FlaskConical, Radio, Info } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { Source } from "@/types";
import { fmtDateTime } from "@/utils/format";

/** Always-visible indicator distinguishing live modelled data from simulated demo data. */
export function DataSourceBadge({ source, compact }: { source: Pick<Source, "is_demo"> & Partial<Source>; compact?: boolean }) {
  const [open, setOpen] = React.useState(false);
  return (
    <span className="relative inline-flex">
      <button type="button" onClick={() => setOpen((o) => !o)} onBlur={() => setOpen(false)} aria-label="Data source details">
        {source.is_demo ? (
          <Badge variant="demo"><FlaskConical />Demo Data</Badge>
        ) : (
          <Badge variant="live"><Radio className="animate-pulse" />Live{!compact && " · modelled"}</Badge>
        )}
      </button>
      {open && (source.provider || source.kind) && (
        <span role="tooltip" className="absolute left-0 top-full z-30 mt-2 w-72 rounded-xl border bg-white p-3 text-left text-xs font-normal text-slate-600 shadow-lift">
          <span className="mb-1 flex items-center gap-1 font-semibold text-slate-900"><Info className="h-3.5 w-3.5" />Data source</span>
          {source.provider && <span className="block">{source.provider}</span>}
          {source.kind && <span className="mt-1 block">{source.kind}</span>}
          {source.aqi_standard && <span className="mt-1 block">Scale: {source.aqi_standard}</span>}
          {source.timezone && <span className="mt-1 block">Times shown in {source.timezone}{source.timezone_abbreviation ? ` (${source.timezone_abbreviation})` : ""}</span>}
          {source.fetched_at && <span className="mt-1 block">Fetched {fmtDateTime(source.fetched_at)}</span>}
          {source.note && <span className="mt-1 block font-medium text-amber-700">{source.note}</span>}
        </span>
      )}
    </span>
  );
}
