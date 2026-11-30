"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api";

/** Fetch JSON from the API with loading/error state and a reload function. */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  // Which path the current data/error belongs to; loading is derived from it.
  const [loadedPath, setLoadedPath] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);
  const [reloading, setReloading] = useState(false);

  useEffect(() => {
    if (!path) return;
    let cancelled = false;
    api
      .get<T>(path)
      .then((r) => { if (!cancelled) { setData(r); setError(null); } })
      .catch((e) => { if (!cancelled) setError(e instanceof ApiError ? e : new ApiError(0, String(e))); })
      .finally(() => { if (!cancelled) { setLoadedPath(path); setReloading(false); } });
    return () => { cancelled = true; };
  }, [path, nonce]);

  const reload = useCallback(() => { setReloading(true); setNonce((n) => n + 1); }, []);
  const loading = !!path && (loadedPath !== path || reloading);
  return { data, error, loading, reload, setData };
}
