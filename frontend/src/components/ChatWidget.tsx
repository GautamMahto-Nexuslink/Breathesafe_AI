import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, Bot, ChevronDown, Info, Leaf, MessageCircle, Send, Sparkles, Trash2, Wrench, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Markdown } from "@/components/Markdown";
import { DataSourceBadge } from "@/components/DataSourceBadge";
import { useToast } from "@/components/ui/toast";
import { api, ApiError } from "@/services/api";
import { cn } from "@/lib/utils";
import type { AiStatus, ChatMessage, ChatStructured } from "@/types";

const RISK: Record<string, { label: string; cls: string }> = {
  low: { label: "Low risk", cls: "bg-green-50 text-green-700 border-green-200" },
  moderate: { label: "Moderate risk", cls: "bg-yellow-50 text-yellow-800 border-yellow-200" },
  high: { label: "High risk (sensitive groups)", cls: "bg-orange-50 text-orange-700 border-orange-200" },
  very_high: { label: "Very high risk", cls: "bg-red-50 text-red-700 border-red-200" },
  severe: { label: "Severe risk", cls: "bg-purple-50 text-purple-700 border-purple-200" },
  hazardous: { label: "Hazardous", cls: "bg-rose-100 text-rose-900 border-rose-300" },
  unknown: { label: "Risk unknown", cls: "bg-slate-50 text-slate-600 border-slate-200" },
};

/** Ask Breathe AI from anywhere: window.dispatchEvent(new CustomEvent("breathe:ask", { detail: "question" })) */
export const askBreatheAI = (q: string) => window.dispatchEvent(new CustomEvent("breathe:ask", { detail: q }));

function AssistantBody({ s, onAsk }: { s: ChatStructured; onAsk: (q: string) => void }) {
  const [more, setMore] = React.useState(false);
  const risk = RISK[s.risk_level] ?? RISK.unknown;
  return (
    <div className="space-y-2.5 text-sm">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className={cn("rounded-full border px-2 py-0.5 text-[11px] font-semibold", risk.cls)}>{risk.label}</span>
        <DataSourceBadge source={{ is_demo: s.data.is_demo, provider: s.data.source, aqi_standard: s.data.aqi_standard }} compact />
      </div>
      <Markdown text={s.answer} />
      {s.recommendations.length > 0 && (
        <ul className="space-y-1.5">
          {s.recommendations.map((r) => (
            <li key={r.title} className="rounded-lg border border-teal-100 bg-teal-50/50 p-2">
              <p className="font-semibold text-teal-900">{r.title}</p>
              <p className="text-xs text-slate-600">{r.detail}</p>
            </li>
          ))}
        </ul>
      )}
      {s.warnings.length > 0 && (
        <div className="space-y-1">
          {s.warnings.map((w) => <p key={w} className="flex gap-1.5 rounded-lg bg-amber-50 p-2 text-xs text-amber-900"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />{w}</p>)}
        </div>
      )}
      <button onClick={() => setMore((m) => !m)} className="flex items-center gap-1 text-xs font-semibold text-teal-700 hover:underline" aria-expanded={more}>
        <ChevronDown className={cn("h-3.5 w-3.5 transition-transform", more && "rotate-180")} />Why & environmental impact
      </button>
      {more && (
        <div className="space-y-2 rounded-lg bg-slate-50 p-2.5 text-xs text-slate-600">
          {s.reasoning_summary && <p><b className="text-slate-800">Reasoning: </b>{s.reasoning_summary}</p>}
          {s.environmental_impact && <p className="flex gap-1"><Leaf className="mt-0.5 h-3.5 w-3.5 shrink-0 text-forest-600" /><span><b className="text-slate-800">Impact: </b>{s.environmental_impact}</span></p>}
          <p><b className="text-slate-800">Data used: </b>{s.data.location} · AQI {s.data.aqi ?? "n/a"} · PM2.5 {s.data.pm2_5 ?? "n/a"} μg/m³ · {s.data.observed_at?.replace("T", " ")} local</p>
          {s.tools_used.length > 0 && <p className="flex gap-1"><Wrench className="mt-0.5 h-3.5 w-3.5 shrink-0" /><span><b className="text-slate-800">Tools called: </b>{s.tools_used.join(", ")}</span></p>}
          <p><b className="text-slate-800">Engine: </b>{s.mode === "llm" ? s.provider : "Offline rule-based assistant (no AI provider available)"}</p>
        </div>
      )}
      {s.disclaimer && <p className="flex gap-1.5 text-[11px] leading-snug text-slate-500"><Info className="mt-0.5 h-3 w-3 shrink-0" />{s.disclaimer}</p>}
      {s.follow_up_questions.length > 0 && (
        <div className="flex flex-wrap gap-1.5 pt-1">
          {s.follow_up_questions.map((q) => <button key={q} onClick={() => onAsk(q)} className="rounded-full border bg-white px-2.5 py-1 text-xs text-slate-700 hover:border-teal-300 hover:bg-teal-50">{q}</button>)}
        </div>
      )}
    </div>
  );
}

export function ChatWidget() {
  const toast = useToast();
  const [open, setOpen] = React.useState(false);
  const [messages, setMessages] = React.useState<ChatMessage[]>([]);
  const [suggestions, setSuggestions] = React.useState<string[]>([]);
  const [status, setStatus] = React.useState<AiStatus | null>(null);
  const [input, setInput] = React.useState("");
  const [sending, setSending] = React.useState(false);
  const [loaded, setLoaded] = React.useState(false);
  const endRef = React.useRef<HTMLDivElement>(null);
  const inputRef = React.useRef<HTMLTextAreaElement>(null);

  const load = React.useCallback(async () => {
    try {
      const [h, s] = await Promise.all([
        api<{ messages: ChatMessage[]; ai_status: AiStatus }>("/api/chat/history"),
        api<{ suggestions: string[] }>("/api/chat/suggestions"),
      ]);
      setMessages(h.messages); setStatus(h.ai_status); setSuggestions(s.suggestions); setLoaded(true);
    } catch (e) { toast({ kind: "error", title: "Couldn't load chat", description: (e as ApiError).message }); }
  }, [toast]);

  React.useEffect(() => { if (open && !loaded) load(); }, [open, loaded, load]);
  React.useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, sending, open]);

  const send = React.useCallback(async (text: string) => {
    const msg = text.trim();
    if (!msg || sending) return;
    setInput("");
    const temp: ChatMessage = { id: -Date.now(), role: "user", content: msg, structured: null, created_at: new Date().toISOString(), pending: true };
    setMessages((m) => [...m, temp]);
    setSending(true);
    try {
      const r = await api<{ user_message: ChatMessage; message: ChatMessage }>("/api/chat", { method: "POST", body: { message: msg }, timeoutMs: 60000 });
      setMessages((m) => [...m.filter((x) => x.id !== temp.id), r.user_message, r.message]);
    } catch (e) {
      setMessages((m) => m.filter((x) => x.id !== temp.id));
      setInput(msg);
      toast({ kind: "error", title: "Breathe AI couldn't answer", description: (e as ApiError).message });
    } finally { setSending(false); inputRef.current?.focus(); }
  }, [sending, toast]);

  React.useEffect(() => {
    const h = (e: Event) => { setOpen(true); const q = (e as CustomEvent<string>).detail; if (q) setTimeout(() => send(q), loaded ? 0 : 400); };
    window.addEventListener("breathe:ask", h);
    return () => window.removeEventListener("breathe:ask", h);
  }, [send, loaded]);

  const clear = async () => {
    try { await api("/api/chat/history", { method: "DELETE" }); setMessages([]); toast({ kind: "success", title: "Conversation cleared" }); }
    catch (e) { toast({ kind: "error", title: "Couldn't clear", description: (e as ApiError).message }); }
  };

  return (
    <>
      <AnimatePresence>
        {!open && (
          <motion.button initial={{ scale: 0.8, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.8, opacity: 0 }}
            onClick={() => setOpen(true)} aria-label="Open Breathe AI chat"
            className="fixed bottom-5 right-5 z-40 flex items-center gap-2 rounded-full bg-gradient-to-r from-forest-700 to-teal-600 px-4 py-3.5 font-semibold text-white shadow-lift transition-transform hover:scale-105 lg:bottom-6 lg:right-6">
            <MessageCircle className="h-5 w-5" /><span className="hidden sm:inline">Ask Breathe AI</span>
            <span className="absolute -right-0.5 -top-0.5 h-3 w-3 rounded-full border-2 border-white bg-teal-300" />
          </motion.button>
        )}
      </AnimatePresence>
      <AnimatePresence>
        {open && (
          <motion.section initial={{ opacity: 0, y: 24, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: 24, scale: 0.98 }} transition={{ duration: 0.2 }}
            className="fixed inset-0 z-50 flex flex-col bg-white sm:inset-auto sm:bottom-5 sm:right-5 sm:h-[min(680px,calc(100vh-2.5rem))] sm:w-[420px] sm:rounded-2xl sm:border sm:shadow-lift"
            aria-label="Breathe AI chat">
            <header className="flex items-center gap-3 border-b bg-gradient-to-r from-forest-700 to-teal-600 px-4 py-3 text-white sm:rounded-t-2xl">
              <div className="rounded-xl bg-white/15 p-2"><Bot className="h-5 w-5" /></div>
              <div className="min-w-0 flex-1">
                <p className="font-bold leading-tight">Breathe AI</p>
                <p className="truncate text-xs text-teal-100">{status ? (status.mode === "llm" ? `Powered by ${status.provider}` : "Offline mode · grounded rule-based answers") : "Your clean-air assistant"}</p>
              </div>
              <Button variant="ghost" size="icon" onClick={clear} className="text-white hover:bg-white/15 hover:text-white" title="Clear conversation" aria-label="Clear conversation" disabled={!messages.length}><Trash2 /></Button>
              <Button variant="ghost" size="icon" onClick={() => setOpen(false)} className="text-white hover:bg-white/15 hover:text-white" aria-label="Close chat"><X /></Button>
            </header>
            {status && status.mode === "fallback" && (
              <p className="border-b bg-amber-50 px-4 py-1.5 text-[11px] text-amber-800">AI provider not configured - answers are composed from live data by the rule-based assistant.</p>
            )}
            <div className="flex-1 space-y-4 overflow-y-auto bg-slate-50/60 p-4 scrollbar-thin">
              {!loaded && <p className="text-center text-sm text-muted-foreground">Loading conversation…</p>}
              {loaded && messages.length === 0 && (
                <div className="space-y-3">
                  <div className="rounded-2xl bg-white p-4 text-sm shadow-soft">
                    <p className="flex items-center gap-1.5 font-semibold"><Sparkles className="h-4 w-4 text-teal-600" />Hi! I'm Breathe AI.</p>
                    <p className="mt-1 text-muted-foreground">I check live air quality and the forecast for your location, then tailor advice to your household. Try a question:</p>
                  </div>
                  <div className="flex flex-col gap-2">
                    {suggestions.map((q) => (
                      <button key={q} onClick={() => send(q)} className="rounded-xl border bg-white px-3 py-2 text-left text-sm text-slate-700 shadow-sm transition hover:border-teal-300 hover:bg-teal-50">{q}</button>
                    ))}
                  </div>
                </div>
              )}
              {messages.map((m) => (
                <div key={m.id} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
                  {m.role === "user" ? (
                    <div className={cn("max-w-[85%] rounded-2xl rounded-br-md bg-forest-700 px-3.5 py-2 text-sm text-white", m.pending && "opacity-70")}>{m.content}</div>
                  ) : (
                    <div className="max-w-[92%] rounded-2xl rounded-bl-md border bg-white px-3.5 py-3 shadow-sm">
                      {m.structured ? <AssistantBody s={m.structured} onAsk={send} /> : <Markdown text={m.content} />}
                    </div>
                  )}
                </div>
              ))}
              {sending && (
                <div className="flex items-center gap-2" aria-live="polite">
                  <div className="flex gap-1 rounded-2xl border bg-white px-4 py-3 shadow-sm">
                    {[0, 1, 2].map((i) => <motion.span key={i} className="h-2 w-2 rounded-full bg-teal-500" animate={{ y: [0, -4, 0] }} transition={{ repeat: Infinity, duration: 0.8, delay: i * 0.15 }} />)}
                  </div>
                  <span className="text-xs text-muted-foreground">Checking live air quality…</span>
                </div>
              )}
              <div ref={endRef} />
            </div>
            <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="flex items-end gap-2 border-t bg-white p-3 sm:rounded-b-2xl">
              <textarea ref={inputRef} value={input} onChange={(e) => setInput(e.target.value)} rows={1} maxLength={1500}
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); } }}
                placeholder="Ask about air quality, your family, commute…" aria-label="Message Breathe AI"
                className="max-h-32 min-h-[42px] flex-1 resize-none rounded-xl border border-input bg-white px-3 py-2.5 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" />
              <Button type="submit" size="icon" className="h-[42px] w-[42px] rounded-xl" disabled={!input.trim() || sending} aria-label="Send"><Send /></Button>
            </form>
            <p className="bg-white px-3 pb-2 text-center text-[10px] text-muted-foreground sm:rounded-b-2xl">General guidance, not medical advice. <Badge variant="outline" className="ml-1 px-1.5 py-0 text-[10px]">US EPA AQI</Badge></p>
          </motion.section>
        )}
      </AnimatePresence>
    </>
  );
}
