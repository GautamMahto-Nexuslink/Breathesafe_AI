import * as React from "react";
import { Link } from "react-router-dom";
import { MailCheck } from "lucide-react";
import { AuthShell } from "./AuthShell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, type ApiError } from "@/services/api";

export default function ForgotPassword() {
  const [email, setEmail] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [done, setDone] = React.useState<{ detail: string; dev_reset_link?: string } | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setError(null);
    try { setDone(await api("/api/auth/forgot-password", { method: "POST", body: { email } })); }
    catch (err) { setError((err as ApiError).message); } finally { setBusy(false); }
  };
  const devPath = done?.dev_reset_link ? new URL(done.dev_reset_link).pathname + new URL(done.dev_reset_link).search : null;
  return (
    <AuthShell title="Reset your password" subtitle="We'll send a reset link to your email.">
      {done ? (
        <div className="space-y-4 rounded-2xl border bg-forest-50/50 p-5">
          <MailCheck className="h-8 w-8 text-forest-600" />
          <p className="text-sm">{done.detail}</p>
          {devPath && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              <p className="font-semibold">Development email adapter</p>
              <p className="mt-1">No email server is configured, so the link is shown here (and written to the backend's dev_outbox):</p>
              <Link to={devPath} className="mt-2 inline-block font-semibold text-teal-700 underline">Open reset link</Link>
            </div>
          )}
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-1.5"><Label htmlFor="email">Email</Label><Input id="email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></div>
          {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
          <Button type="submit" className="w-full" size="lg" loading={busy} disabled={!email}>Send reset link</Button>
        </form>
      )}
      <p className="mt-8 text-center text-sm text-muted-foreground"><Link to="/login" className="font-semibold text-teal-700 hover:underline">Back to sign in</Link></p>
    </AuthShell>
  );
}
