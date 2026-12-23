import { jsx as _jsx } from "react/jsx-runtime";
import { createContext, useContext, useEffect, useState } from "react";
import { startEngine } from "./client";
const EngineContext = createContext({
    status: { state: "loading", step: "" },
    client: null,
});
/**
 * Starts the in-browser engine as soon as the app opens (DECISIONS.md D014) and shares
 * its status. `create` replaces the Web Worker in tests.
 */
export function EngineProvider({ children, create = startEngine }) {
    const [client, setClient] = useState(null);
    const [status, setStatus] = useState({ state: "loading", step: "" });
    useEffect(() => {
        let alive = true;
        const engine = create();
        setClient(engine);
        engine.onProgress((step) => alive && setStatus({ state: "loading", step }));
        engine.ready
            .then((info) => alive && setStatus({ state: "ready", version: info.version }))
            .catch((error) => alive && setStatus({ state: "failed", error: error.message }));
        return () => {
            alive = false;
            engine.terminate();
        };
    }, [create]);
    return _jsx(EngineContext.Provider, { value: { status, client }, children: children });
}
export function useEngine() {
    return useContext(EngineContext);
}
