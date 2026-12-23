import { jsx as _jsx } from "react/jsx-runtime";
import { createContext, useCallback, useContext, useMemo, useState } from "react";
import { useEngine } from "@/engine/EngineProvider";
import { useFlowsheet } from "./FlowsheetProvider";
/** Process data used to identify the input to a simulation run. */
export function runInput(doc) {
    const { results: _r, layout: _l, economics: _e, ...rest } = doc;
    return JSON.stringify(rest);
}
const RunContext = createContext(null);
/** Runs the flowsheet in the engine and keeps the last result (DECISIONS.md D017). */
export function RunProvider({ children }) {
    const { doc } = useFlowsheet();
    const { client, status } = useEngine();
    const [run, setRun] = useState({ state: "idle" });
    const start = useCallback(async () => {
        if (!client || status.state !== "ready")
            return "failed";
        const input = runInput(doc);
        setRun({ state: "running" });
        try {
            const { result, ms } = await client.simulate(doc);
            const results = result.converged ? result.document.results : null;
            setRun({ state: "done", converged: result.converged, results, issues: result.issues, ms, input });
            return result.converged ? "solved" : "failed";
        }
        catch (error) {
            setRun({ state: "failed", error: String(error) });
            return "failed";
        }
    }, [client, status.state, doc]);
    const currentInput = useMemo(() => runInput(doc), [doc]);
    const stale = run.state === "done" && run.input !== currentInput;
    return _jsx(RunContext.Provider, { value: { run, stale, start }, children: children });
}
export function useRun() {
    const value = useContext(RunContext);
    if (!value)
        throw new Error("useRun must be used inside <RunProvider>");
    return value;
}
