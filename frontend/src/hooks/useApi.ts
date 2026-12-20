import { useEffect, useState } from "react";

export interface ApiState<T> { data: T | null; error: Error | null; loading: boolean }

/**
 * Fetch whenever `deps` change. State is keyed by the deps, so a stale response from a superseded
 * request is ignored and `loading` is derived rather than set synchronously inside the effect.
 */
export function useApi<T>(fn: () => Promise<T>, deps: unknown[]): ApiState<T> {
  const key = JSON.stringify(deps);
  const [state, setState] = useState<{ key: string | null; data: T | null; error: Error | null }>({ key: null, data: null, error: null });
  useEffect(() => {
    let live = true;
    fn().then(
      (data) => live && setState({ key, data, error: null }),
      (error: Error) => live && setState({ key, data: null, error }),
    );
    return () => {
      live = false;
    };
    // fn is re-created every render; deps (via key) decide when to refetch
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const current = state.key === key;
  return { data: current ? state.data : null, error: current ? state.error : null, loading: !current };
}
