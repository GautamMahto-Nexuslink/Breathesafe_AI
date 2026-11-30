import { motion } from "framer-motion";
import { ShieldAlert } from "lucide-react";
import type { CriticalWarning } from "@/types";
import { cn } from "@/lib/utils";

export function CriticalBanner({ warning }: { warning: CriticalWarning }) {
  const critical = warning.level === "critical";
  return (
    <motion.div role="alert" initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }}
      className={cn("flex items-start gap-3 rounded-2xl border p-4", critical ? "border-purple-200 bg-gradient-to-r from-purple-50 to-red-50" : "border-red-200 bg-red-50")}>
      <ShieldAlert className={cn("mt-0.5 h-6 w-6 shrink-0", critical ? "text-purple-700" : "text-red-600")} />
      <div className="text-sm">
        <p className={cn("font-bold", critical ? "text-purple-900" : "text-red-900")}>Health warning: {warning.category} (AQI {warning.aqi})</p>
        <p className={critical ? "text-purple-800" : "text-red-800"}>{warning.message}</p>
        <p className="mt-1 text-xs text-slate-500">{warning.source}</p>
      </div>
    </motion.div>
  );
}
