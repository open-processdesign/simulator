/** Start the engine worker. Loading begins immediately and takes several seconds. */
export function startEngine() {
    const worker = new Worker(new URL("./engine.worker.ts", import.meta.url), { type: "module" });
    const pending = new Map();
    const listeners = [];
    let nextId = 1;
    let resolveReady;
    let rejectReady;
    const ready = new Promise((res, rej) => {
        resolveReady = res;
        rejectReady = rej;
    });
    const settle = (id, value, error) => {
        const p = pending.get(id);
        pending.delete(id);
        if (!p)
            return;
        if (error !== undefined)
            p.reject(new Error(error));
        else
            p.resolve(value);
    };
    worker.onmessage = (event) => {
        const msg = event.data;
        switch (msg.type) {
            case "progress":
                listeners.forEach((l) => l(msg.step));
                break;
            case "ready":
                resolveReady({ version: msg.version, timings: msg.timings });
                break;
            case "failed":
                rejectReady(new Error(msg.error));
                break;
            case "result":
                settle(msg.id, { result: msg.result, ms: msg.ms });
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
    function call(request) {
        const id = nextId++;
        return new Promise((resolve, reject) => {
            pending.set(id, { resolve: resolve, reject });
            worker.postMessage({ ...request, id });
        });
    }
    return {
        ready,
        onProgress: (listener) => listeners.push(listener),
        simulate: (doc) => call({ type: "simulate", doc }),
        binaryParameters: (doc) => call({ type: "binary_parameters", doc }),
        componentProperties: (doc) => call({ type: "component_properties", doc }),
        validate: (doc) => call({ type: "validate", doc }),
        calculate: (name, doc, request) => call({ type: "calculate", name, doc, request }),
        terminate: () => worker.terminate(),
    };
}
