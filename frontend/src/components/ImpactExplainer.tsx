import { Calculator, HelpCircle, Lightbulb, ListChecks, User, Home, Users } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { Impact } from "@/types";

export const IMPACT_TYPES = {
  personal_exposure: { label: "Personal exposure", icon: User, variant: "info" as const, explain: "How much pollution you breathe. Not related to emissions." },
  household_emissions: { label: "Household emissions", icon: Home, variant: "teal" as const, explain: "What your household releases (CO2, local pollutants). Not a change in your local AQI." },
  community_emissions: { label: "Community emissions", icon: Users, variant: "live" as const, explain: "Emissions avoided across many households - estimates, not measured AQI change." },
};

export function ImpactTypeBadge({ type }: { type: Impact["type"] }) {
  const t = IMPACT_TYPES[type] ?? IMPACT_TYPES.personal_exposure;
  const Icon = t.icon;
  return <Badge variant={t.variant} title={t.explain}><Icon />{t.label}</Badge>;
}

/** AI Impact Explainer: What changes? Why it matters? How it's calculated? Assumptions. */
export function ImpactExplainer({ title, why, benefit, impact, trigger }: { title: string; why: string; benefit?: string; impact: Impact; trigger?: React.ReactNode }) {
  const t = IMPACT_TYPES[impact.type] ?? IMPACT_TYPES.personal_exposure;
  return (
    <Dialog>
      <DialogTrigger asChild>{trigger ?? <Button variant="ghost" size="sm" className="text-teal-700"><HelpCircle />Impact explained</Button>}</DialogTrigger>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <div className="flex flex-wrap items-center gap-2"><ImpactTypeBadge type={impact.type} /></div>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{t.explain}</DialogDescription>
        </DialogHeader>
        <section className="space-y-4 text-sm">
          <div className="flex gap-3"><Lightbulb className="mt-0.5 h-5 w-5 shrink-0 text-amber-500" /><div><p className="font-semibold">What changes?</p><p className="text-muted-foreground">{impact.summary}</p></div></div>
          <div className="flex gap-3"><HelpCircle className="mt-0.5 h-5 w-5 shrink-0 text-sky-600" /><div><p className="font-semibold">Why does it matter?</p><p className="text-muted-foreground">{why}{benefit ? ` ${benefit}` : ""}</p></div></div>
          {impact.metrics.length > 0 && (
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {impact.metrics.map((m) => (
                <div key={m.label} className="rounded-xl bg-secondary/60 p-3">
                  <p className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{m.label}</p>
                  <p className="text-lg font-bold text-forest-800">{m.value} <span className="text-xs font-medium text-muted-foreground">{m.unit}</span></p>
                </div>
              ))}
            </div>
          )}
          <div className="flex gap-3"><Calculator className="mt-0.5 h-5 w-5 shrink-0 text-forest-600" /><div><p className="font-semibold">How is the impact calculated?</p><p className="text-muted-foreground">{impact.methodology}</p></div></div>
          {impact.assumptions.length > 0 && (
            <div className="flex gap-3"><ListChecks className="mt-0.5 h-5 w-5 shrink-0 text-teal-600" /><div><p className="font-semibold">What assumptions were used?</p>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-muted-foreground">{impact.assumptions.map((a) => <li key={a}>{a}</li>)}</ul></div></div>
          )}
          {impact.note && <p className="rounded-lg bg-amber-50 p-3 text-xs text-amber-900">{impact.note}</p>}
        </section>
      </DialogContent>
    </Dialog>
  );
}
