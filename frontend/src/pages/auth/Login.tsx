import * as React from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { FlaskConical } from "lucide-react";
import { AuthShell } from "./AuthShell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";
import type { ApiError } from "@/services/api";

export default function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  const doLogin = async (e: string, p: string) => {
    setBusy(true); setError(null);
    try {
      const u = await login(e, p);
      const from = (loc.state as { from?: string } | null)?.from;
      nav(u.household?.onboarding_completed ? from ?? "/dashboard" : "/onboarding", { replace: true });
    } catch (err) { setError((err as ApiError).message); } finally { setBusy(false); }
  };

  return (
    <AuthShell title="Welcome back" subtitle="Sign in to see today's air and your family's plan.">
      <form onSubmit={(e) => { e.preventDefault(); doLogin(email, password); }} className="space-y-4" noValidate>
        <div className="space-y-1.5"><Label htmlFor="email">Email</Label><Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></div>
        <div className="space-y-1.5">
          <div className="flex items-center justify-between"><Label htmlFor="pw">Password</Label><Link to="/forgot-password" className="text-xs font-semibold text-teal-700 hover:underline">Forgot password?</Link></div>
          <Input id="pw" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
        <Button type="submit" className="w-full" size="lg" loading={busy} disabled={!email || !password}>Sign in</Button>
      </form>
      <div className="my-6 flex items-center gap-3 text-xs text-muted-foreground"><span className="h-px flex-1 bg-border" />or<span className="h-px flex-1 bg-border" /></div>
      <Button variant="outline" className="w-full" size="lg" onClick={() => doLogin("demo@breathesafe.ai", "Demo@1234")} disabled={busy}>
        <FlaskConical />Try the demo account
      </Button>
      <p className="mt-2 text-center text-xs text-muted-foreground">demo@breathesafe.ai · Demo@1234</p>
      <p className="mt-8 text-center text-sm text-muted-foreground">New here? <Link to="/register" className="font-semibold text-teal-700 hover:underline">Create an account</Link></p>
    </AuthShell>
  );
}
