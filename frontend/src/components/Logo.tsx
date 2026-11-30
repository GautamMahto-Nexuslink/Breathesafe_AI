import { useId } from "react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";

export function LogoMark({ className }: { className?: string }) {
  // Unique gradient id per instance: a shared id breaks when the first instance is display:none.
  const gid = `lg-logo-${useId().replace(/:/g, "")}`;
  return (
    <svg viewBox="0 0 64 64" className={cn("h-9 w-9", className)} aria-hidden>
      <defs>
        <linearGradient id={gid} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#166444" /><stop offset="1" stopColor="#0ca598" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="16" fill={`url(#${gid})`} />
      <path d="M18 38c6-14 22-18 30-20-2 10-8 24-24 24-3 0-5-1-6-4z" fill="#fff" opacity=".95" />
      <path d="M14 46c8-6 16-10 26-14" stroke="#c8f6ef" strokeWidth="3" fill="none" strokeLinecap="round" />
    </svg>
  );
}

export function Logo({ to = "/", className, light }: { to?: string; className?: string; light?: boolean }) {
  return (
    <Link to={to} className={cn("flex items-center gap-2.5 font-extrabold tracking-tight", className)} aria-label="BreatheSafe AI home">
      <LogoMark />
      <span className={cn("text-lg", light ? "text-white" : "text-forest-900")}>
        BreatheSafe <span className={light ? "text-teal-200" : "text-teal-600"}>AI</span>
      </span>
    </Link>
  );
}
