"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/client";

/** Minimal data hook: load on mount (and when the path changes), expose reload. */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | Error | null>(null);
  const [loadedPath, setLoadedPath] = useState<string | null>(null);

  const fetchData = useCallback(async (): Promise<void> => {
    if (!path) return;
    try {
      const result = await api<T>(path);
      setData(result);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e : new Error(String(e)));
    } finally {
      setLoadedPath(path);
    }
  }, [path]);

  useEffect(() => {
    let cancelled = false;
    if (path) {
      api<T>(path)
        .then((result) => {
          if (!cancelled) {
            setData(result);
            setError(null);
          }
        })
        .catch((e: unknown) => {
          if (!cancelled) setError(e instanceof Error ? e : new Error(String(e)));
        })
        .finally(() => {
          if (!cancelled) setLoadedPath(path);
        });
    }
    return () => {
      cancelled = true;
    };
  }, [path]);

  return { data, error, loading: Boolean(path) && loadedPath !== path, reload: fetchData, setData };
}
