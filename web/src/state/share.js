import { parseDocument } from "./persistence";
const VERSION = "1";
/** Above this many characters some mail and chat apps cut links: suggest a file instead. */
export const LONG_LINK = 8000;
async function pipe(bytes, stream) {
    const source = new ReadableStream({ start(c) { c.enqueue(bytes); c.close(); } });
    const out = source.pipeThrough(stream);
    return new Uint8Array(await new Response(out).arrayBuffer());
}
function toBase64Url(bytes) {
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000)
        bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
function fromBase64Url(text) {
    const bin = atob(text.replace(/-/g, "+").replace(/_/g, "/"));
    return Uint8Array.from(bin, (c) => c.charCodeAt(0));
}
/** The document as a compact, URL-safe payload. Results are left out (the receiver runs it). */
export async function encodeShare(doc) {
    const { results: _results, ...rest } = doc;
    const bytes = new TextEncoder().encode(JSON.stringify(rest));
    return `${VERSION}.${toBase64Url(await pipe(bytes, new CompressionStream("deflate-raw")))}`;
}
/** The document from a payload, or null if the link is damaged or not a flowsheet. */
export async function decodeShare(payload) {
    const [version, data] = payload.split(".", 2);
    if (version !== VERSION || !data)
        return null;
    try {
        const bytes = await pipe(fromBase64Url(data), new DecompressionStream("deflate-raw"));
        const parsed = parseDocument(new TextDecoder().decode(bytes));
        return parsed.ok ? parsed.doc : null;
    }
    catch {
        return null;
    }
}
export async function shareUrl(doc, mode, base) {
    return `${base.replace(/#.*$/, "")}#share=${await encodeShare(doc)}&mode=${mode}`;
}
/** The share payload and mode in a URL fragment, if there is one. */
export function readShareHash(hash) {
    const params = new URLSearchParams(hash.replace(/^#\/?/, ""));
    const payload = params.get("share");
    if (!payload)
        return null;
    return { payload, mode: params.get("mode") === "copy" ? "copy" : "view" };
}
