import { Logo } from "@/components/Logo";
import { CheckCircle2 } from "lucide-react";

export function AuthShell({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="flex flex-col justify-center px-4 py-10 sm:px-10">
        <div className="mx-auto w-full max-w-md">
          <Logo />
          <h1 className="mt-10 text-3xl font-bold">{title}</h1>
          <p className="mt-2 text-muted-foreground">{subtitle}</p>
          <div className="mt-8">{children}</div>
        </div>
      </div>
      <div className="relative hidden overflow-hidden bg-gradient-to-br from-forest-800 via-forest-700 to-teal-700 lg:flex lg:flex-col lg:justify-center lg:px-14">
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-teal-400/20 blur-3xl" />
        <div className="absolute -bottom-32 -left-16 h-96 w-96 rounded-full bg-forest-400/20 blur-3xl" />
        <div className="relative text-white">
          <p className="text-4xl font-extrabold leading-tight">Breathe Better.<br />Live Smarter.</p>
          <ul className="mt-8 space-y-4 text-teal-50">
            {["Live AQI and forecasts for your exact city", "A daily plan that adapts to the smog", "Breathe AI answers questions about your family", "Transparent impact for every recommendation"].map((t) => (
              <li key={t} className="flex items-center gap-3"><CheckCircle2 className="h-5 w-5 text-teal-200" />{t}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
