import * as React from "react";
import { tokenStore, wsUrl } from "@/services/api";

export interface LiveState { unread: number; aqi: number | null; categoryLabel: string | null; color: string | null; isDemo: boolean; connected: boolean }

/** Subscribes to /ws/live for live AQI + unread alert count. Reconnects with backoff. */
export function useLive(enabled: boolean): LiveState {
  const [state, setState] = React.useState<LiveState>({ unread: 0, aqi: null, categoryLabel: null, color: null, isDemo: false, connected: false });
  React.useEffect(() => {
    if (!enabled) return;
    let ws: WebSocket | null = null;
    let stopped = false;
    let retry = 1000;
    let timer: ReturnType<typeof setTimeout>;
    const connect = () => {
      const token = tokenStore.get();
      if (!token || stopped) return;
      try { ws = new WebSocket(wsUrl(`/ws/live?token=${encodeURIComponent(token)}`)); } catch { return; }
      ws.onopen = () => { retry = 1000; setState((s) => ({ ...s, connected: true })); };
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === "alerts") setState((s) => ({ ...s, unread: msg.unread_count }));
          if (msg.type === "conditions") setState((s) => ({ ...s, aqi: msg.data.aqi, categoryLabel: msg.data.category?.label ?? null, color: msg.data.category?.color ?? null, isDemo: msg.data.is_demo }));
        } catch { /* ignore malformed */ }
      };
      ws.onclose = (ev) => {
        setState((s) => ({ ...s, connected: false }));
        if (!stopped && ev.code !== 4401) { timer = setTimeout(connect, retry); retry = Math.min(retry * 2, 30000); }
      };
    };
    connect();
    return () => { stopped = true; clearTimeout(timer); ws?.close(); };
  }, [enabled]);
  return state;
}
