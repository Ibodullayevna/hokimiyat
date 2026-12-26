import { useCallback, useEffect, useState } from "react";

import { api, toApiError } from "./client";

export interface Page<T> {
  count: number;
  next: string | null;
  results: T[];
}

/** Load ``url`` with ``params``; a change of either loads again. Pass null as url to wait. */
export function useApi<T>(url: string | null, params?: Record<string, unknown>) {
  const key = url === null ? null : JSON.stringify([url, params ?? {}]);
  const [state, setState] = useState<{ key: string | null; data: T | null; error: string }>({
    key: null,
    data: null,
    error: "",
  });
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (key === null) return;
    const [path, query] = JSON.parse(key) as [string, Record<string, unknown>];
    const controller = new AbortController();

    api
      .get<T>(path, {
        signal: controller.signal,
        params: Object.fromEntries(Object.entries(query).filter(([, value]) => value !== "" && value !== null)),
      })
      .then(({ data }) => setState({ key, data, error: "" }))
      .catch((error) => {
        if (controller.signal.aborted) return;
        setState((current) => ({ key, data: current.data, error: toApiError(error).message }));
      });

    return () => controller.abort();
  }, [key, version]);

  const reload = useCallback(() => setVersion((value) => value + 1), []);

  return {
    data: state.data,
    error: state.error,
    /** True until the current request has answered; earlier data stays visible meanwhile. */
    loading: key !== null && state.key !== key,
    reload,
  };
}

/** Run a changing request and report its error as text. Resolves to true on success. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run = useCallback(async (action: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await action();
      return true;
    } catch (exception) {
      setError(toApiError(exception).message);
      return false;
    } finally {
      setBusy(false);
    }
  }, []);

  return { busy, error, setError, run };
}
