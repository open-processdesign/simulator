/**
 * Prepares what the site would otherwise do on every first visit (T1305); part of `npm run build`. Writes to `.engine-pack/`:
 *
 * - `python-….zip`, `opd-….zip`: compiled files of the packages and of `opd_engine` that the start of the engine imports, and
 *   `late-….zip`: those that calculations load soon after (AFTER_START in `wheels.ts`). Wheels hold source text, and compiling it takes the browser longer than anything else. Python itself, in Pyodide, compiles here too.
 * - `chemicals-….zip`: the `chemicals` wheel without its largest table of names, and `names-….zip`: that table, which the engine
 *   reads only for a component that is not in the smaller tables.
 *
 * Nothing is done when the pack already fits the sources. Without a network the build goes on without a pack, except in CI.
 * PYODIDE_DIST and WHEEL_DIR: folders to read the packages from instead of downloading them.
 */
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { crc32, deflateRawSync } from "node:zlib";
import { loadPyodide } from "pyodide";
import { PACK_FOLDER, sourcesKey } from "../src/engine/pack.ts";
import { PYODIDE_CDN, PYODIDE_VERSION, PYPI_WHEELS } from "../src/engine/versions.ts";
import { AFTER_START, download, LATE_PACKAGE, START_PACKAGES, unpackPackages, writeFiles } from "../src/engine/wheels.ts";

const FORMAT = 3;
const NAMES = "chemicals/Identifiers/chemical identifiers pubchem large.tsv";
const ENGINE = fileURLToPath(new URL("../../engine/opd_engine/", import.meta.url));
const EXAMPLE = fileURLToPath(new URL("../../examples/flash-drum.opd.json", import.meta.url));

const hash = (text) => createHash("sha256").update(text).digest("hex").slice(0, 12);

/** A zip archive of files, always the same for the same files. */
function zip(files) {
  const parts = [], directory = [];
  let offset = 0;
  for (const { path, data } of files) {
    const name = Buffer.from(path), packed = deflateRawSync(data, { level: 9 });
    const head = Buffer.alloc(26); // the part that both headers share, from "version needed" on
    head.writeUInt16LE(20, 0); head.writeUInt16LE(0x800, 2); head.writeUInt16LE(8, 4); head.writeUInt16LE(0x21, 8);
    head.writeUInt32LE(crc32(data), 10); head.writeUInt32LE(packed.length, 14); head.writeUInt32LE(data.length, 18); head.writeUInt16LE(name.length, 22);
    const tail = Buffer.alloc(14);
    tail.writeUInt32LE(offset, 10);
    parts.push(Buffer.from("PK\x03\x04"), head, name, packed);
    directory.push(Buffer.from("PK\x01\x02\x14\x00"), head, tail, name);
    offset += 30 + name.length + packed.length;
  }
  const list = Buffer.concat(directory), end = Buffer.alloc(22);
  end.write("PK\x05\x06", 0, "latin1"); end.writeUInt16LE(files.length, 8); end.writeUInt16LE(files.length, 10);
  end.writeUInt32LE(list.length, 12); end.writeUInt32LE(offset, 16);
  return Buffer.concat([...parts, list, end]);
}

async function pack(key) {
  const { PYODIDE_DIST, WHEEL_DIR } = process.env;
  const base = PYODIDE_DIST ? `${PYODIDE_DIST}/` : PYODIDE_CDN;
  const get = async (url, sha256) => (url.includes("://") ? download(url, sha256) : new Uint8Array(readFileSync(url)));
  const wheels = PYPI_WHEELS.map((url) => (WHEEL_DIR ? join(WHEEL_DIR, url.slice(url.lastIndexOf("/") + 1)) : url));
  const lock = JSON.parse(new TextDecoder().decode(await get(`${base}pyodide-lock.json`)));
  const files = await unpackPackages(base, Promise.resolve(lock), [...START_PACKAGES, LATE_PACKAGE], wheels, get);

  const pyodide = await loadPyodide();
  const site = pyodide.runPython("import site; site.getsitepackages()[0]");
  writeFiles(pyodide, site, files.map((f) => ({ ...f }))); // Python takes the data over; it is only read here
  writeFiles(pyodide, "/home/pyodide/opd_engine", readdirSync(ENGINE, { recursive: true }).filter((p) => p.endsWith(".py"))
    .map((path) => ({ path: path.replaceAll("\\", "/"), data: new Uint8Array(readFileSync(join(ENGINE, path))) })));
  pyodide.FS.writeFile("/example.json", readFileSync(EXAMPLE, "utf8"));
  // Files are marked as valid without a check, because installed files get a new date on every visit.
  const [compiled, late] = JSON.parse(pyodide.runPython(`
import importlib, json, os, sys
importlib.invalidate_caches()
sys.path.insert(0, "/home/pyodide")
os.makedirs("/pyc")
sys.pycache_prefix = "/pyc"
sys.dont_write_bytecode = False
import opd_engine.adapters.reference
from opd_engine import runtime
if not json.loads(runtime.simulate_json(open("/example.json").read()))["converged"]:
    raise RuntimeError("the example did not converge")
def finished():
    found = []
    for folder, _, names in os.walk("/pyc"):
        for name in names:
            path = os.path.join(folder, name)
            with open(path, "rb") as file:
                data = file.read()
            with open(path, "wb") as file:
                file.write(data[:4] + (1).to_bytes(4, "little") + bytes(8) + data[16:])
            found.append(os.path.relpath(path, "/pyc"))
    return found
start = finished()
for name in ${JSON.stringify(AFTER_START)}:
    importlib.import_module(name)
json.dumps([sorted(start), sorted(set(finished()) - set(start))])`));

  const names = files.filter((f) => f.path === NAMES);
  if (names.length !== 1) throw new Error("the large table of names is not where it was; update this script");
  const own = compiled.filter((path) => path.startsWith("home/pyodide/opd_engine/"));
  const libraries = compiled.filter((path) => !own.includes(path));
  if (!own.length || !libraries.length || !late.length) throw new Error("Python wrote no compiled files");
  const read = (paths) => paths.map((path) => ({ path, data: pyodide.FS.readFile(`/pyc/${path}`) }));
  const versions = JSON.stringify([FORMAT, PYODIDE_VERSION, PYPI_WHEELS]);
  const out = {
    python: [`python-${hash(versions + libraries)}.zip`, read(libraries)],
    late: [`late-${hash(versions + late)}.zip`, read(late)],
    engine: [`opd-${key}.zip`, read(own)],
    chemicals: [`chemicals-${hash(versions)}.zip`, files.filter((f) => /^chemicals[/-]/.test(f.path) && f.path !== NAMES)],
    names: [`names-${hash(versions)}.zip`, names],
  };
  rmSync(PACK_FOLDER, { recursive: true, force: true });
  mkdirSync(PACK_FOLDER, { recursive: true });
  for (const [name, content] of Object.values(out)) {
    const data = zip(content);
    writeFileSync(join(PACK_FOLDER, name), data);
    console.log(`${(data.length / 1e6).toFixed(1).padStart(6)} MB  ${name}  ${content.length} files`);
  }
  writeFileSync(join(PACK_FOLDER, "manifest.json"), JSON.stringify({ key, files: Object.fromEntries(Object.entries(out).map(([k, [name]]) => [k, name])) }));
}

const key = sourcesKey(FORMAT);
const manifest = join(PACK_FOLDER, "manifest.json");
if (existsSync(manifest) && JSON.parse(readFileSync(manifest, "utf8")).key === key) console.log("engine pack is up to date");
else {
  try {
    await pack(key);
  } catch (error) {
    rmSync(PACK_FOLDER, { recursive: true, force: true });
    if (process.env.CI) throw error;
    console.warn(`No engine pack, the site will start more slowly: ${error.message}`);
  }
}
process.exit(0); // Python keeps Node alive
