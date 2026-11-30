import * as React from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { AuthShell } from "./AuthShell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useToast } from "@/components/ui/toast";
import { api, type ApiError } from "@/services/api";

export default function ResetPassword() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const nav = useNavigate();
  const toast = useToast();
  const [pw, setPw] = React.useState("");
  const [pw2, setPw2] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (pw !== pw2) { setError("Passwords don't match."); return; }
    setBusy(true); setError(null);
    try { await api("/api/auth/reset-password", { method: "POST", body: { token, password: pw } }); toast({ kind: "success", title: "Password updated", description: "Please sign in." }); nav("/login"); }
    catch (err) { setError((err as ApiError).message); } finally { setBusy(false); }
  };
  return (
    <AuthShell title="Choose a new password" subtitle="At least 8 characters with a letter and a number.">
      {!token ? <p className="text-sm text-red-700">This reset link is missing its token. <Link to="/forgot-password" className="underline">Request a new one.</Link></p> : (
        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-1.5"><Label htmlFor="pw">New password</Label><Input id="pw" type="password" autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} /></div>
          <div className="space-y-1.5"><Label htmlFor="pw2">Confirm password</Label><Input id="pw2" type="password" autoComplete="new-password" value={pw2} onChange={(e) => setPw2(e.target.value)} /></div>
          {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
          <Button type="submit" className="w-full" size="lg" loading={busy} disabled={!pw}>Update password</Button>
        </form>
      )}
    </AuthShell>
  );
}
