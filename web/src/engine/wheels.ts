import type { PyodideAPI } from "pyodide";
import { openZip } from "../lib/zip.ts";

/**
 * Downloads and unpacks Python packages outside Python (T1304). A wheel is a zip file. Pyodide's own loader unpacks it
 * with Python and then compiles every extension module in it, 165 in all. Here the
 * browser unpacks, beside the start of Python, and an extension module is compiled when it is first imported.
 */
export interface WheelFile { path: string; data: Uint8Array }

/** What is read of `pyodide-lock.json`. */
export interface Lock { packages: Record<string, { file_name: string; sha256: string; depends: string[] }> }

/** Tests of the packages themselves, and files for type checkers and compilers; they are not installed. */
const SKIPPED = /(^|\/)tests\/|\/$|\.(pyi|pxd|h)$/;

/** The packages and all they need, as files of the Pyodide distribution. */
export function lockedWheels(lock: Lock, names: string[]): { file: string; sha256: string }[] {
  const found = new Map<string, { file: string; sha256: string }>();
  const visit = (name: string) => {
    const key = name.toLowerCase().replace(/[-_.]+/g, "-");
    if (found.has(key)) return;
    const entry = lock.packages[key];
    if (!entry) throw new Error(`no package ${name} in this Pyodide`);
    found.set(key, { file: entry.file_name, sha256: entry.sha256 });
    entry.depends.forEach(visit);
  };
  names.forEach(visit);
  return [...found.values()];
}

/** A checksum in hex as the browser wants it for `fetch`. */
export const integrity = (sha256: string) => `sha256-${btoa(String.fromCharCode(...sha256.match(/../g)!.map((b) => parseInt(b, 16))))}`;

export async function download(url: string, sha256?: string): Promise<Uint8Array> {
  const answer = await fetch(url, sha256 ? { integrity: integrity(sha256) } : {});
  if (!answer.ok) throw new Error(`${url}: ${answer.status}`);
  return new Uint8Array(await answer.arrayBuffer());
}

/** Files of a wheel, unpacked. */
export const unzip = async (archive: Uint8Array): Promise<WheelFile[]> => Promise.all(
  [...openZip(archive)].filter(([path]) => !SKIPPED.test(path)).map(async ([path, unpack]) => {
    const data = await unpack();
    // A file that was stored as it is would keep the whole archive in memory.
    return { path, data: data.buffer === archive.buffer ? data.slice() : data };
  }));

/** Puts unpacked files into a folder of Python's file system. The data is handed over, not copied. */
export function writeFiles(pyodide: PyodideAPI, folder: string, files: WheelFile[]): void {
  const made = new Set<string>();
  for (const { path, data } of files) {
    const full = `${folder}/${path}`;
    const parent = full.slice(0, full.lastIndexOf("/"));
    if (!made.has(parent)) { pyodide.FS.mkdirTree(parent); made.add(parent); }
    pyodide.FS.writeFile(full, data, { canOwn: true });
  }
}

/** Packages of the Pyodide distribution (compiled to WebAssembly) that the start of the engine needs. */
export const START_PACKAGES = ["numpy", "pandas", "pydantic"];

/** The largest package, needed by many calculations but not by the start (`engine/tests/test_start.py`): it comes afterwards (T1307). */
export const LATE_PACKAGE = "scipy";

/** Modules of the late package, loaded in this order as soon as it is there. */
export const AFTER_START = ["scipy.special", "scipy.linalg", "scipy.integrate", "scipy.optimize", "scipy.interpolate"];

/** Downloads and unpacks packages; needs no Python, so it runs beside the start of Python (T1304). */
export async function unpackPackages(pyodideUrl: string, lock: Promise<Lock>, names: string[], wheels: string[], get = download): Promise<WheelFile[]> {
  const own = lock.then((read) => Promise.all(lockedWheels(read, names).map(({ file, sha256 }) => get(pyodideUrl + file, sha256).then(unzip))));
  const all = await Promise.all([own, Promise.all(wheels.map((url) => get(url).then(unzip)))]);
  return all.flat(2);
}
