/**
 * Share by link (T133, D051): the OPD document, without results, compressed with
 * DEFLATE (raw, RFC 1951) and written base64url into the URL fragment. The fragment is
 * never sent to a server, so nothing is stored anywhere and no account is needed.
 *
 *   https://…/#share=1.<base64url>&mode=view   opens read-only
 *   https://…/#share=1.<base64url>&mode=copy   opens as an editable copy
 */
import type { Flowsheet } from "@/opd/types";
import { parseDocument } from "./persistence";

export type ShareMode = "view" | "copy";

const VERSION = "1";

/** Above this many characters some mail and chat apps cut links: suggest a file instead. */
export const LONG_LINK = 8000;

async function pipe(bytes: Uint8Array, stream: CompressionStream | DecompressionStream): Promise<Uint8Array> {
  const source = new ReadableStream<Uint8Array>({ start(c) { c.enqueue(bytes); c.close(); } });
  const out = source.pipeThrough(stream as unknown as TransformStream<Uint8Array, Uint8Array>);
  return new Uint8Array(await new Response(out).arrayBuffer());
}

function toBase64Url(bytes: Uint8Array): string {
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function fromBase64Url(text: string): Uint8Array {
  const bin = atob(text.replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(bin, (c) => c.charCodeAt(0));
}

/** The document as a compact, URL-safe payload. Results are left out (the receiver runs it). */
export async function encodeShare(doc: Flowsheet): Promise<string> {
  const { results: _results, ...rest } = doc;
  const bytes = new TextEncoder().encode(JSON.stringify(rest));
  return `${VERSION}.${toBase64Url(await pipe(bytes, new CompressionStream("deflate-raw")))}`;
}

/** The document from a payload, or null if the link is damaged or not a flowsheet. */
export async function decodeShare(payload: string): Promise<Flowsheet | null> {
  const [version, data] = payload.split(".", 2);
  if (version !== VERSION || !data) return null;
  try {
    const bytes = await pipe(fromBase64Url(data), new DecompressionStream("deflate-raw"));
    const parsed = parseDocument(new TextDecoder().decode(bytes));
    return parsed.ok ? parsed.doc : null;
  } catch {
    return null;
  }
}

export async function shareUrl(doc: Flowsheet, mode: ShareMode, base: string): Promise<string> {
  return `${base.replace(/#.*$/, "")}#share=${await encodeShare(doc)}&mode=${mode}`;
}

/** The share payload and mode in a URL fragment, if there is one. */
export function readShareHash(hash: string): { payload: string; mode: ShareMode } | null {
  const params = new URLSearchParams(hash.replace(/^#\/?/, ""));
  const payload = params.get("share");
  if (!payload) return null;
  return { payload, mode: params.get("mode") === "copy" ? "copy" : "view" };
}
