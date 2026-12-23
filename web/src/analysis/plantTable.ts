export interface PlantTable { time: string[]; tags: Record<string, (string | null)[]> }

/** Cells of one line; quotes may hold the separator. */
function cells(line: string, separator: string): string[] {
  const out: string[] = [];
  let cell = "", quoted = false;
  for (let k = 0; k < line.length; k++) {
    const c = line[k];
    if (c === '"') {
      if (quoted && line[k + 1] === '"') { cell += '"'; k++; } else quoted = !quoted;
    } else if (c === separator && !quoted) { out.push(cell.trim()); cell = ""; } else cell += c;
  }
  out.push(cell.trim());
  return out;
}

const looksNumeric = (text: string) => /^[-+]?[\d.,]+([eE][-+]?\d+)?$/.test(text);

/**
 * A table with a time column first: one column per tag, or time, tag and value in three columns.
 * Values and stamps stay text; the engine reads them. Null if it is no such table.
 */
export function parsePlantTable(text: string): PlantTable | null {
  const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/).filter((l) => l.trim());
  if (lines.length < 3) return null;
  const separator = ["\t", ";", ","].find((s) => cells(lines[0], s).length > 1);
  if (!separator) return null;
  const head = cells(lines[0], separator);
  const rows = lines.slice(1).map((l) => cells(l, separator)).filter((r) => r[0]);
  const long = head.length === 3 && rows.every((r) => r.length === 3 && r[1] && !looksNumeric(r[1])) && new Set(rows.map((r) => r[1])).size < rows.length;
  if (long) {
    const at = new Map<string, number>();
    for (const [stamp] of rows) if (!at.has(stamp)) at.set(stamp, at.size);
    const tags: PlantTable["tags"] = {};
    for (const [stamp, tag, value] of rows) (tags[tag] ??= new Array<string | null>(at.size).fill(null))[at.get(stamp)!] = value;
    return { time: [...at.keys()], tags };
  }
  const names = head.slice(1);
  if (rows.some((r) => r.length > head.length) || names.some((n) => !n) || new Set(names).size < names.length) return null;
  return { time: rows.map((r) => r[0]), tags: Object.fromEntries(names.map((n, k) => [n, rows.map((r) => r[k + 1] || null)])) };
}
