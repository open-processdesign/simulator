import { deflateRawSync } from "node:zlib";
import { describe, expect, it, vi } from "vitest";
import { integrity, lockedWheels, unpackPackages, unzip, writeFiles, type Lock } from "./wheels";

/** A small zip archive; `stored` files are not compressed. */
function zip(files: { path: string; text: string; stored?: boolean; method?: number }[], comment = ""): Uint8Array {
  const parts: Buffer[] = [], directory: Buffer[] = [];
  let offset = 0;
  for (const { path, text, stored, method } of files) {
    const name = Buffer.from(path), raw = Buffer.from(text), data = stored ? raw : deflateRawSync(raw);
    const local = Buffer.alloc(30), entry = Buffer.alloc(46);
    local.writeUInt32LE(0x04034b50, 0); local.writeUInt16LE(name.length, 26); local.writeUInt16LE(3, 28);
    entry.writeUInt32LE(0x02014b50, 0); entry.writeUInt16LE(method ?? (stored ? 0 : 8), 10);
    entry.writeUInt32LE(data.length, 20); entry.writeUInt32LE(raw.length, 24); entry.writeUInt16LE(name.length, 28); entry.writeUInt32LE(offset, 42);
    parts.push(local, name, Buffer.from("abc"), data);
    directory.push(entry, name);
    offset += 33 + name.length + data.length;
  }
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(files.length, 10); end.writeUInt32LE(offset, 16); end.writeUInt16LE(comment.length, 20);
  return new Uint8Array(Buffer.concat([...parts, ...directory, end, Buffer.from(comment)]));
}

const read = async (archive: Uint8Array) => Object.fromEntries((await unzip(archive)).map((f) => [f.path, new TextDecoder().decode(f.data)]));

describe("packages are unpacked by the browser (T1304)", () => {
  it("reads packed, stored and empty files, and skips folders, tests and type files", async () => {
    const files = [{ path: "a/b.py", text: "x = 1\n".repeat(500) }, { path: "a/ç.txt", text: "stored", stored: true }, { path: "a/__init__.py", text: "" },
      { path: "a/", text: "", stored: true }, { path: "a/tests/test_b.py", text: "no" }, { path: "a/b.pyi", text: "no" }];
    expect(await read(zip(files, "a comment"))).toEqual({ "a/b.py": "x = 1\n".repeat(500), "a/ç.txt": "stored", "a/__init__.py": "" });
  });

  it("refuses what it cannot read", async () => {
    await expect(unzip(new Uint8Array(100))).rejects.toThrow("not an archive");
    await expect(unzip(zip([{ path: "a", text: "b", method: 12 }]))).rejects.toThrow("unsupported");
  });

  it("finds a package with all it needs, once", async () => {
    const lock: Lock = { packages: { pandas: { file_name: "pandas.whl", sha256: "00ff", depends: ["numpy", "python-dateutil"] }, numpy: { file_name: "numpy.whl", sha256: "01", depends: [] },
      "python-dateutil": { file_name: "dateutil.whl", sha256: "02", depends: [] }, scipy: { file_name: "scipy.whl", sha256: "03", depends: ["numpy"] },
      pydantic: { file_name: "pydantic.whl", sha256: "04", depends: ["pydantic_core"] }, "pydantic-core": { file_name: "core.whl", sha256: "05", depends: [] } } };
    expect(lockedWheels(lock, ["pandas", "numpy"]).map((w) => w.file)).toEqual(["pandas.whl", "numpy.whl", "dateutil.whl"]);
    expect(() => lockedWheels(lock, ["nothing"])).toThrow("no package nothing");
    const get = vi.fn(async (url: string) => zip([{ path: `${url}.txt`, text: url }]));
    const files = await unpackPackages("py/", Promise.resolve(lock), ["scipy", "pandas", "pydantic"], ["w/thermo.whl"], get);
    expect(files.map((f) => f.path).sort()).toEqual(["py/core.whl.txt", "py/dateutil.whl.txt", "py/numpy.whl.txt", "py/pandas.whl.txt", "py/pydantic.whl.txt", "py/scipy.whl.txt", "w/thermo.whl.txt"]);
    expect(get).toHaveBeenCalledWith("py/numpy.whl", "01");
  });

  it("hands the browser the checksum of the lock file", () => {
    expect(integrity("00ff10")).toBe("sha256-AP8Q");
  });

  it("makes each folder once", () => {
    const FS = { mkdirTree: vi.fn(), writeFile: vi.fn() };
    writeFiles({ FS } as never, "/site", ["a/b.py", "a/c.py", "d.py"].map((path) => ({ path, data: new Uint8Array(1) })));
    expect(FS.mkdirTree.mock.calls.flat()).toEqual(["/site/a", "/site"]);
    expect(FS.writeFile.mock.calls.map((c) => c[0])).toEqual(["/site/a/b.py", "/site/a/c.py", "/site/d.py"]);
  });
});
