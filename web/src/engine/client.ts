import type { AnalysisResult, PartialResult, BinaryParameterRow, OwnComponentRow, Calculation, EngineIssue, EngineResult, Timing } from "./bootstrap";
import { engineKept } from "@/sw/offline";
import type { WorkerRequest, WorkerResponse } from "./protocol";

export interface EngineInfo {
  version: string;
  timings: Timing[];
}

export interface EngineClient {
  /** Resolves once Python, the packages and the engine are loaded. */
  ready: Promise<EngineInfo>;
  simulate(doc: unknown, scope?: import("./protocol").SelectedRequest, stop?: string): Promise<{ result: EngineResult; ms: number }>;
  binaryParameters(doc: unknown): Promise<BinaryParameterRow[]>;
  /** Constants of the user-defined components, with where each comes from. */
  componentProperties(doc: unknown): Promise<OwnComponentRow[]>;
  validate(doc: unknown): Promise<EngineIssue[]>;
  /** One of the calculations next to the flowsheet, such as a phase diagram. */
  calculate(name: Calculation, doc: unknown, request: unknown, onPartial?: (partial: PartialResult) => void, /** From `stopSignal`, for the calculations that can end early. */ stop?: string): Promise<AnalysisResult>;
  onProgress(listener: (step: string) => void): void;
  terminate(): void;
}

type WithoutId<T> = T extends unknown ? Omit<T, "id"> : never;
type Pending = { resolve: (value: never) => void; reject: (error: Error) => void; onPartial?: (partial: PartialResult) => void };

/** Start the engine worker. Loading begins immediately and takes several seconds. */
export function startEngine(): EngineClient {
  const worker = new Worker(new URL("./engine.worker.ts", import.meta.url), { type: "module" });
  const pending = new Map<number, Pending>();
  const listeners: ((step: string) => void)[] = [];
  let nextId = 1;
  let resolveReady!: (v: EngineInfo) => void;
  let rejectReady!: (e: Error) => void;
  const ready = new Promise<EngineInfo>((res, rej) => {
    resolveReady = res;
    rejectReady = rej;
  });

  const settle = (id: number, value: unknown, error?: string) => {
    const p = pending.get(id);
    pending.delete(id);
    if (!p) return;
    if (error !== undefined) p.reject(new Error(error));
    else p.resolve(value as never);
  };

  worker.onmessage = (event: MessageEvent<WorkerResponse>) => {
    const msg = event.data;
    switch (msg.type) {
      case "progress":
        listeners.forEach((l) => l(msg.step));
        break;
      case "ready":
        resolveReady({ version: msg.version, timings: msg.timings });
        break;
      case "kept":
        engineKept();
        break;
      case "failed":
        rejectReady(new Error(msg.error));
        break;
      case "result":
        settle(msg.id, { result: msg.result, ms: msg.ms });
        break;
      case "partial":
        pending.get(msg.id)?.onPartial?.(msg.partial);
        break;
      case "validate":
        settle(msg.id, msg.issues);
        break;
      case "calculate":
        settle(msg.id, msg.result);
        break;
      case "binary_parameters":
      case "component_properties":
        settle(msg.id, msg.rows);
        break;
      case "error":
        settle(msg.id, undefined, msg.error);
        break;
    }
  };

  function call<T>(request: WithoutId<WorkerRequest>, onPartial?: Pending["onPartial"]): Promise<T> {
    const id = nextId++;
    return new Promise<T>((resolve, reject) => {
      pending.set(id, { resolve: resolve as (value: never) => void, reject, onPartial });
      worker.postMessage({ ...request, id } as WorkerRequest);
    });
  }

  return {
    ready,
    onProgress: (listener) => listeners.push(listener),
    simulate: (doc, scope, stop) => call({ type: "simulate", doc, scope, stop }),
    binaryParameters: (doc) => call({ type: "binary_parameters", doc }),
    componentProperties: (doc) => call({ type: "component_properties", doc }),
    validate: (doc) => call({ type: "validate", doc }),
    calculate: (name, doc, request, onPartial, stop) => call({ type: "calculate", name, doc, request, ...(stop ? { stop } : {}) }, onPartial),
    terminate: () => {
      worker.terminate();
      const error = new Error("Engine worker stopped");
      rejectReady(error);
      pending.forEach(({ reject }) => reject(error));
      pending.clear();
    },
  };
}
