import * as React from "react";
import { api, ApiError } from "@/services/api";

/** Fetch JSON with loading/error state and a refetch handle. Pass null to skip. */
export function useApi<T>(path: string | null, deps: React.DependencyList = []) {
  const [data, setData] = React.useState<T | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState<boolean>(!!path);
  const [tick, setTick] = React.useState(0);

  React.useEffect(() => {
    if (!path) { setLoading(false); return; }
    const ctrl = new AbortController();
    setLoading(true);
    setError(null);
    api<T>(path, { signal: ctrl.signal })
      .then((d) => { if (!ctrl.signal.aborted) setData(d); })
      .catch((e: ApiError) => { if (!ctrl.signal.aborted) setError(e.message); })
      .finally(() => { if (!ctrl.signal.aborted) setLoading(false); });
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, tick, ...deps]);

  const refetch = React.useCallback(() => setTick((t) => t + 1), []);
  return { data, setData, error, loading, refetch };
}
