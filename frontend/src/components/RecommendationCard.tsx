import { motion } from "framer-motion";
import { useNavigate } from "react-router-dom";
import { Bus, Check, Factory, Heart, Home, Sparkles, Users, Wind, Baby, ArrowRight } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ImpactExplainer, ImpactTypeBadge } from "@/components/ImpactExplainer";
import { cn } from "@/lib/utils";
import type { Recommendation } from "@/types";

const CAT_ICON: Record<string, React.ComponentType<{ className?: string }>> = {
  health: Heart, indoor: Home, transport: Bus, household: Factory, community: Users, family: Baby,
};
const PRIORITY: Record<string, { label: string; variant: "danger" | "warning" | "info" | "secondary" }> = {
  critical: { label: "Critical", variant: "danger" }, high: { label: "High priority", variant: "warning" },
  medium: { label: "Medium", variant: "info" }, low: { label: "Low", variant: "secondary" },
};

export function RecommendationCard({ rec, onToggle, busy }: { rec: Recommendation; onToggle: (r: Recommendation) => void; busy?: boolean }) {
  const nav = useNavigate();
  const Icon = CAT_ICON[rec.category] ?? Wind;
  const p = PRIORITY[rec.priority];
  const top = rec.impact.metrics[0];
  return (
    <motion.article layout initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
      className={cn("group flex flex-col rounded-2xl border bg-white p-4 shadow-soft transition-shadow hover:shadow-lift", rec.completed && "bg-forest-50/40 opacity-80")}>
      <div className="flex items-start gap-3">
        <div className={cn("rounded-xl p-2", rec.priority === "critical" ? "bg-red-50 text-red-600" : rec.priority === "high" ? "bg-orange-50 text-orange-600" : "bg-teal-50 text-teal-700")}>
          <Icon className="h-5 w-5" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="mb-1 flex flex-wrap items-center gap-1.5">
            <Badge variant={p.variant}>{p.label}</Badge>
            <ImpactTypeBadge type={rec.impact.type} />
          </div>
          <h4 className={cn("font-semibold leading-snug", rec.completed && "line-through decoration-forest-400")}>{rec.title}</h4>
        </div>
      </div>
      <p className="mt-2 text-sm text-muted-foreground"><span className="font-medium text-slate-700">Why: </span>{rec.why}</p>
      <p className="mt-1.5 text-sm text-muted-foreground"><span className="font-medium text-slate-700">Benefit: </span>{rec.expected_benefit}</p>
      {rec.exposure_note && <p className="mt-1.5 text-sm text-sky-800">{rec.exposure_note}</p>}
      {rec.ai_note && (
        <p className="mt-2 flex gap-1.5 rounded-lg bg-gradient-to-r from-teal-50 to-sky-50 p-2 text-sm text-teal-900"><Sparkles className="mt-0.5 h-4 w-4 shrink-0" />{rec.ai_note}</p>
      )}
      <div className="mt-3 rounded-lg bg-slate-50 p-2.5 text-xs">
        <span className="font-semibold text-slate-700">Estimated impact: </span>
        {top ? <span className="text-slate-600">{top.label} <b className="text-forest-800">{top.value} {top.unit}</b>{rec.impact.metrics.length > 1 ? ` · +${rec.impact.metrics.length - 1} more` : ""}</span>
          : <span className="text-slate-600">{rec.impact.summary}</span>}
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2 pt-1">
        {rec.action.kind === "navigate" && rec.action.target ? (
          <>
            <Button size="sm" variant="outline" onClick={() => nav(rec.action.target!)}>{rec.action.label}<ArrowRight /></Button>
            <Button size="sm" variant={rec.completed ? "secondary" : "ghost"} onClick={() => onToggle(rec)} loading={busy} aria-pressed={rec.completed}>
              <Check />{rec.completed ? "Done" : "Mark done"}
            </Button>
          </>
        ) : (
          <Button size="sm" variant={rec.completed ? "secondary" : "default"} onClick={() => onToggle(rec)} loading={busy} aria-pressed={rec.completed}>
            <Check />{rec.completed ? "Completed" : rec.action.label}
          </Button>
        )}
        <ImpactExplainer title={rec.title} why={rec.why} benefit={rec.expected_benefit} impact={rec.impact} />
      </div>
    </motion.article>
  );
}
