import * as React from "react";
import { Link, useNavigate } from "react-router-dom";
import { AuthShell } from "./AuthShell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";
import type { ApiError } from "@/services/api";

export default function Register() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [form, setForm] = React.useState({ name: "", email: "", password: "", confirm: "" });
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  const pwOk = /^(?=.*[A-Za-z])(?=.*\d).{8,}$/.test(form.password);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pwOk) { setError("Password must be at least 8 characters with a letter and a number."); return; }
    if (form.password !== form.confirm) { setError("Passwords don't match."); return; }
    setBusy(true); setError(null);
    try { await register(form.name.trim(), form.email.trim(), form.password); nav("/onboarding", { replace: true }); }
    catch (err) { setError((err as ApiError).message); } finally { setBusy(false); }
  };
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  return (
    <AuthShell title="Create your account" subtitle="Takes a minute. You can skip any onboarding question.">
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div className="space-y-1.5"><Label htmlFor="name">Name</Label><Input id="name" autoComplete="name" required value={form.name} onChange={set("name")} /></div>
        <div className="space-y-1.5"><Label htmlFor="email">Email</Label><Input id="email" type="email" autoComplete="email" required value={form.email} onChange={set("email")} /></div>
        <div className="space-y-1.5"><Label htmlFor="pw">Password</Label><Input id="pw" type="password" autoComplete="new-password" required value={form.password} onChange={set("password")} aria-describedby="pw-help" />
          <p id="pw-help" className={`text-xs ${form.password && !pwOk ? "text-amber-700" : "text-muted-foreground"}`}>At least 8 characters, including a letter and a number.</p></div>
        <div className="space-y-1.5"><Label htmlFor="pw2">Confirm password</Label><Input id="pw2" type="password" autoComplete="new-password" required value={form.confirm} onChange={set("confirm")} /></div>
        {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
        <Button type="submit" className="w-full" size="lg" loading={busy} disabled={!form.name || !form.email || !form.password}>Create account</Button>
      </form>
      <p className="mt-8 text-center text-sm text-muted-foreground">Already have an account? <Link to="/login" className="font-semibold text-teal-700 hover:underline">Sign in</Link></p>
    </AuthShell>
  );
}
