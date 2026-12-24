import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "vitest";
import { parseDocument } from "@/state/persistence";
import { FORMAT_VERSION, upgrade } from "./upgrade";

const KEPT = join(__dirname, "../../../engine/tests/saved_files");

test("the files of every release open", () => {
  const files = readdirSync(KEPT, { recursive: true }).map(String).filter((name) => name.endsWith(".opd.json"));
  expect(files.length).toBeGreaterThan(15);
  for (const name of files) {
    const { file } = JSON.parse(readFileSync(join(KEPT, name), "utf-8"));
    expect(parseDocument(JSON.stringify(file)), name).toEqual({ ok: true, doc: file });
  }
});

test("steps run one after the other and leave the given document alone", () => {
  const old = { format: "opd-flowsheet", version: "0.0a", name: "x" };
  const steps = {
    "0.0a": { to: "0.0b", change: (d: Record<string, unknown>) => ({ ...d, title: d.name }) },
    "0.0b": { to: FORMAT_VERSION, change: ({ name: _name, ...d }: Record<string, unknown>) => d },
  };
  expect(upgrade(old, steps)).toEqual({ format: "opd-flowsheet", version: FORMAT_VERSION, title: "x" });
  expect(old).toEqual({ format: "opd-flowsheet", version: "0.0a", name: "x" });
});

test("a file of a later version is named as such, any other version is refused", () => {
  const file = (version: unknown) => JSON.stringify({ format: "opd-flowsheet", version, name: "x", components: [], units: [], streams: [], thermo: {} });
  expect(parseDocument(file("0.2"))).toEqual({ ok: false, reason: "newer" });
  expect(parseDocument(file("0.10"))).toEqual({ ok: false, reason: "newer" });
  expect(parseDocument(file("0.0"))).toEqual({ ok: false, reason: "format" });
  expect(parseDocument(file(1))).toEqual({ ok: false, reason: "format" });
  expect(parseDocument(file("0.1")).ok).toBe(true);
});
