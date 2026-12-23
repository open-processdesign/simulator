import type { PyodideAPI } from "pyodide";

/**
 * Compiled Python kept between visits (T173). The wheels hold source text only, so without this the browser
 * compiles thermo, scipy and the rest on every visit, which is more than half of the time after the download.
 */
export interface BytecodeStore {
  load(): Promise<Uint8Array | null>;
  save(data: Uint8Array): Promise<void>;
}

const DIR = "/pyc";
const ARCHIVE = "/pyc.tar";

/** Before the engine is imported: puts back the compiled files, or has Python write them. */
export async function restoreBytecode(pyodide: PyodideAPI, store: BytecodeStore): Promise<boolean> {
  const data = await store.load().catch(() => null);
  pyodide.runPython(`import os, sys
os.makedirs("${DIR}", exist_ok=True)
sys.pycache_prefix = "${DIR}"
sys.dont_write_bytecode = False`);
  if (!data) return false;
  try {
    pyodide.FS.writeFile(ARCHIVE, data);
    pyodide.runPython(`import tarfile
with tarfile.open("${ARCHIVE}") as archive:
    archive.extractall("${DIR}", filter="data")`);
    return true;
  } catch {
    return false; // damaged: Python compiles again and the archive is replaced
  }
}

/** After the engine works: hands over the compiled files if they are new, then frees their memory. */
export async function finishBytecode(pyodide: PyodideAPI, store: BytecodeStore, restored: boolean): Promise<void> {
  if (!restored) {
    // Installed files get a new date on every visit, so the files are marked as valid without a check.
    // They are stored under the versions of all packages and the text of the engine.
    pyodide.runPython(`def _pack():
    import io, os, tarfile
    with tarfile.open("${ARCHIVE}", "w") as archive:
        for folder, _, names in os.walk("${DIR}"):
            for name in names:
                path = os.path.join(folder, name)
                with open(path, "rb") as file:
                    data = file.read()
                data = data[:4] + (1).to_bytes(4, "little") + bytes(8) + data[16:]
                info = tarfile.TarInfo(os.path.relpath(path, "${DIR}"))
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
_pack()
del _pack`);
  }
  const data = restored ? null : pyodide.FS.readFile(ARCHIVE) as Uint8Array;
  pyodide.runPython(`import os, shutil, sys
sys.dont_write_bytecode = True
sys.pycache_prefix = None
shutil.rmtree("${DIR}", ignore_errors=True)
if os.path.exists("${ARCHIVE}"): os.remove("${ARCHIVE}")`);
  if (data) await store.save(data).catch(() => {}); // no room: compiled again next time
}
