import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { startEngine, type EngineClient } from "./client";

export type EngineStatus =
  | { state: "loading"; step: string }
  | { state: "ready"; version: string }
  | { state: "failed"; error: string };

const EngineContext = createContext<{
  status: EngineStatus;
  client: EngineClient | null;
  solving: boolean;
  reserve: (client: EngineClient) => (() => void) | undefined;
  restartWorker: (client: EngineClient) => void;
}>({
  status: { state: "loading", step: "" },
  client: null,
  solving: false,
  reserve: () => undefined,
  restartWorker: () => undefined,
});

/**
 * Starts the in-browser engine as soon as the app opens (DECISIONS.md D014) and shares
 * its status. `create` replaces the Web Worker in tests.
 */
export function EngineProvider({ children, create = startEngine }: { children: ReactNode; create?: () => EngineClient }) {
  const [client, setClient] = useState<EngineClient | null>(null);
  const [status, setStatus] = useState<EngineStatus>({ state: "loading", step: "" });
  const [generation, setGeneration] = useState(0);
  const [solving, setSolving] = useState(false);
  const active = useRef<EngineClient | null>(null);
  const lease = useRef<symbol | null>(null);
  const reserve = useCallback((engine: EngineClient) => {
    if (active.current !== engine || lease.current) return;
    const owner = Symbol();
    lease.current = owner;
    setSolving(true);
    return () => {
      if (lease.current !== owner) return;
      lease.current = null;
      setSolving(false);
    };
  }, []);
  const restartWorker = useCallback((engine: EngineClient) => {
    if (active.current !== engine) return;
    active.current = null;
    engine.terminate();
    setClient(null);
    setStatus({ state: "loading", step: "" });
    setGeneration((n) => n + 1);
  }, []);

  useEffect(() => {
    const engine = create();
    active.current = engine;
    setClient(engine);
    engine.onProgress((step) => active.current === engine && setStatus({ state: "loading", step }));
    engine.ready
      .then((info) => active.current === engine && setStatus({ state: "ready", version: info.version }))
      .catch((error: Error) => active.current === engine && setStatus({ state: "failed", error: error.message }));
    return () => {
      if (active.current === engine) {
        active.current = null;
        engine.terminate();
      }
    };
  }, [create, generation]);

  return <EngineContext.Provider value={{ status, client, solving, reserve, restartWorker }}>{children}</EngineContext.Provider>;
}

export function useEngine() {
  return useContext(EngineContext);
}
