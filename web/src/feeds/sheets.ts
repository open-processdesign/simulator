import { openZip } from "@/lib/zip";

/** A cell: a number as Excel stores it, or text. Empty cells are "". */
export type Cell = string | number;
export interface Sheet { name: string; rows: Cell[][] }

const MAX_ROWS = 2000, MAX_COLUMNS = 300;

/** Text with separators: a CSV file, or cells copied from a spreadsheet (tabs). Values stay text. */
export function readText(text: string): Cell[][] {
  const source = text.replace(/^\uFEFF/, "").replace(/^sep=.\r?\n/i, "");
  const first = source.split(/\r?\n/).filter((l) => l.trim()).slice(0, 20).join("\n").replace(/"[^"]*"/g, "");
  const separator = ["\t", ";", ","].find((s) => first.includes(s)) ?? ",";
  const rows: string[][] = [[]];
  let cell = "", quoted = false;
  const endCell = () => { rows[rows.length - 1].push(cell.trim()); cell = ""; };
  for (let k = 0; k < source.length && rows.length <= MAX_ROWS; k++) {
    const c = source[k];
    if (quoted) {
      if (c !== '"') cell += c;
      else if (source[k + 1] === '"') { cell += '"'; k++; } else quoted = false;
    } else if (c === '"' && !cell.trim()) { cell = ""; quoted = true; }
    else if (c === separator) endCell();
    else if (c === "\n") { endCell(); rows.push([]); }
    else if (c !== "\r") cell += c;
  }
  endCell();
  return rows.filter((r) => r.some((c) => c !== "")).map((r) => r.slice(0, MAX_COLUMNS));
}

const tags = (node: Document | Element, name: string) => Array.from(node.getElementsByTagNameNS("*", name));

/** "AB12" → column 27, row 11. */
function position(ref: string): [number, number] | null {
  const m = /^([A-Z]+)(\d+)$/.exec(ref);
  if (!m) return null;
  return [[...m[1]].reduce((n, c) => n * 26 + c.charCodeAt(0) - 64, 0) - 1, Number(m[2]) - 1];
}

/** Text of a string cell; the reading aids beside East Asian text (rPh) are not part of it. */
const stringOf = (node: Element) => tags(node, "t").filter((t) => (t.parentNode as Element | null)?.localName !== "rPh").map((t) => t.textContent ?? "").join("");

/** Sheets of an .xlsx workbook, with the values Excel saved for formulas. Nothing in the file is run. */
export async function readWorkbook(bytes: Uint8Array): Promise<Sheet[]> {
  const files = openZip(bytes);
  const xml = async (path: string) => {
    const file = files.get(path);
    if (!file) return null;
    const parsed = new DOMParser().parseFromString(new TextDecoder().decode(await file()), "application/xml");
    if (tags(parsed, "parsererror").length) throw new Error("xlsx: damaged");
    return parsed;
  };
  const [book, links, shared] = [await xml("xl/workbook.xml"), await xml("xl/_rels/workbook.xml.rels"), await xml("xl/sharedStrings.xml")];
  if (!book || !links) throw new Error("xlsx: no workbook");
  const strings = shared ? tags(shared, "si").map(stringOf) : [];
  const target = new Map(tags(links, "Relationship").map((r) => [r.getAttribute("Id"), r.getAttribute("Target") ?? ""]));
  const sheets: Sheet[] = [];
  for (const sheet of tags(book, "sheet")) {
    const id = sheet.getAttributeNS("http://schemas.openxmlformats.org/officeDocument/2006/relationships", "id") ?? sheet.getAttribute("r:id");
    const path = target.get(id) ?? "";
    const content = await xml(path.startsWith("/") ? path.slice(1) : `xl/${path}`);
    if (!content) continue;
    const rows: Cell[][] = [];
    for (const c of tags(content, "c")) {
      const at = position(c.getAttribute("r") ?? "");
      if (!at || at[0] >= MAX_COLUMNS || at[1] >= MAX_ROWS) continue;
      const kind = c.getAttribute("t"), raw = tags(c, "v")[0]?.textContent ?? "";
      const value: Cell = kind === "s" ? strings[Number(raw)] ?? "" : kind === "inlineStr" ? stringOf(c)
        : kind === "e" || raw === "" ? "" : kind === "str" || kind === "b" || kind === "d" || !Number.isFinite(Number(raw)) ? raw : Number(raw);
      const row = (rows[at[1]] ??= []);
      while (row.length < at[0]) row.push("");
      row[at[0]] = typeof value === "string" ? value.trim() : value;
    }
    const filled = Array.from(rows, (r) => r ?? []).filter((r) => r.some((c) => c !== ""));
    if (filled.length) sheets.push({ name: sheet.getAttribute("name") ?? "", rows: filled });
  }
  return sheets;
}

/** Sheets of a chosen file; null for a file that is neither a workbook nor text. */
export async function readFile(file: File): Promise<Sheet[] | null> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  try {
    if (bytes[0] === 0x50 && bytes[1] === 0x4b) return await readWorkbook(bytes);
    // The old .xls format is a compound file, not text.
    if (bytes[0] === 0xd0 && bytes[1] === 0xcf) return null;
    let text: string;
    if (bytes[0] === 0xff && bytes[1] === 0xfe) text = new TextDecoder("utf-16le").decode(bytes);
    else {
      try { text = new TextDecoder("utf-8", { fatal: true }).decode(bytes); }
      catch { text = new TextDecoder("windows-1254").decode(bytes); } // "CSV" from an older Excel, in Turkish or Western letters
    }
    return [{ name: file.name, rows: readText(text) }];
  } catch {
    return null;
  }
}
