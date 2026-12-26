import type { PyodideAPI } from "pyodide";
import { openZip } from "@/lib/zip";

/**
 * Downloads and unpacks Python packages outside Python (T1304). A wheel is a zip file. Pyodide's own loader unpacks it
 * with Python and then compiles the extension modules in it, one after the other, all while the engine waits. Here the
 * browser does both on other threads, while Python starts.
 */
export interface WheelFile {
  path: string;
  data: Uint8Array;
  /** The compiled form of an extension module; null if the browser could not compile it. */
  module?: WebAssembly.Module | null;
}

/** What is read of `pyodide-lock.json`. */
export interface Lock { packages: Record<string, { file_name: string; sha256: string; depends: string[] }> }

/** Tests of the packages themselves; they are not installed. */
const TESTS = /(^|\/)tests\//;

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
  [...openZip(archive)].filter(([path]) => !path.endsWith("/") && !TESTS.test(path)).map(async ([path, unpack]) => {
    const unpacked = await unpack();
    // A file that was stored as it is would keep the whole archive in memory.
    const data = unpacked.buffer === archive.buffer ? unpacked.slice() : unpacked;
    return path.endsWith(".so") ? { path, data, module: await WebAssembly.compile(data as BufferSource).catch(() => null) } : { path, data };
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

/**
 * Has Python take the compiled extension modules while `run` imports. Pyodide reads such a file from its file system and would
 * compile it then; its loader accepts a compiled module in place of the bytes.
 */
export function withModules<T>(pyodide: PyodideAPI, folder: string, files: WheelFile[], run: () => T): T {
  const modules = new Map(files.flatMap(({ path, module }) => (module ? [[`${folder}/${path}`, module] as const] : [])));
  const { FS } = pyodide;
  const readFile = FS.readFile;
  FS.readFile = (path: string, options?: object) => modules.get(path) ?? readFile.call(FS, path, options);
  try {
    return run();
  } finally {
    FS.readFile = readFile;
  }
}
