import type { TFunction } from "i18next";
import { isNumber, type Line } from "@/analysis/charts";
import { plain } from "@/i18n/scripts";
import { fileName } from "@/state/persistence";
import { fieldLabel } from "./chartData";
import type { ChartDefinition, ChartField, ChartValues } from "./chartSource";
import { downloadBlob, downloadText, selectionCsv } from "./csv";
import { writeWorkbook, type WorkbookSheet } from "./xlsx";

export type ChartFile = "svg" | "png" | "image" | "csv" | "xlsx";
export type ChartLabels = { title: string; x: string; y: string; right?: string };

const cell = (value: unknown) => isNumber(value) ? value : null;
export const rowCount = (values: ChartValues) => Math.max(values.categories?.length ?? 0, ...values.fields.map(field => field.values.length));

export function chartRows(values: ChartValues, t: TFunction) {
  const { fields, categories, run } = values;
  const headers = [
    ...(categories ? [t("flowsheet.id")] : []), ...fields.map(fieldLabel),
    t("xy_keep.run"), t("report.date"), t("report.flowsheet"), t("table_view.source"),
  ].map(plain);
  const rows = Array.from({ length: rowCount(values) }, (_, i) => [
    ...(categories ? [categories[i] ?? null] : []), ...fields.map(field => cell(field.values[i])),
    run.id, run.date, run.document, values.context ?? null,
  ]);
  return { headers, rows };
}

export function chartSheets(values: ChartValues, definition: ChartDefinition, labels: ChartLabels,
  x: ChartField, ys: ChartField[], t: TFunction, pinned: boolean): WorkbookSheet[] {
  const data = chartRows(values, t);
  const index = (field: ChartField) => values.fields.indexOf(field) + (values.categories ? 1 : 0);
  const series = ys.map(y => {
    let yColumn = index(y);
    // Excel scatter charts can treat a missing X as an ordinal. Make its
    // paired Y empty for the chart while retaining the raw source columns.
    if (data.rows.some((_, i) => !isNumber(x.values[i]) && isNumber(y.values[i]))) {
      yColumn = data.headers.length;
      data.headers.push(fieldLabel(y));
      data.rows.forEach((row, i) => row.push(isNumber(x.values[i]) ? cell(y.values[i]) : null));
    }
    return { x: index(x), y: yColumn, right: definition.y2?.includes(y.key) };
  });
  const f = definition.format;
  return [
    { name: "Chart", headers: [t("csv.quantity"), t("csv.value")],
      rows: [[t("xy_keep.title"), labels.title], [t("xy_keep.run"), values.run.id], [t("report.date"), values.run.date],
        [t("report.flowsheet"), values.run.document], [t("table_view.source"), values.context ?? null],
        [t("report.status"), t(pinned ? "xy_keep.pinned" : "xy_keep.live")]],
      chart: { dataSheet: 1, title: labels.title, series, x: { ...f?.x, title: labels.x }, y: { ...f?.y, title: labels.y },
        right: labels.right ? { ...f?.right, title: labels.right } : undefined, points: f?.points, grid: f?.grid, legend: f?.legend } },
    { name: "Chart Data", ...data },
  ].map(sheet => ({ ...sheet, headers: sheet.headers.map(plain),
    rows: sheet.rows.map(row => row.map(value => typeof value === "string" ? plain(value) : value)) }));
}

// Light series and ink from the app palette for standalone images.
const colors: Record<string, string> = {
  "--opd-surface": "#ffffff", "--opd-border": "#e6e1d8", "--opd-border-strong": "#c8c1b5",
  "--opd-text": "#1f1d1a", "--opd-text-muted": "#6b655c", "--opd-text-subtle": "#6b655c",
  "--opd-font-num": "monospace",
};
["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
  .forEach((color, i) => { colors[`--opd-series-${i + 1}`] = color; });

export function chartSvg(svg: SVGSVGElement, labels: ChartLabels, legend: Line[], details: string[]) {
  const ns = "http://www.w3.org/2000/svg";
  const out = document.createElementNS(ns, "svg");
  const plot = svg.cloneNode(true) as SVGSVGElement;
  const [, , width, height] = svg.getAttribute("viewBox")!.split(" ").map(Number);
  const textWidth = document.createElement("canvas").getContext("2d");
  const addText = (label: string, y: number, size: number, callback?: (y: number) => void, centre = false) => {
    if (!label) return y;
    if (textWidth) textWidth.font = `${size}px sans-serif`;
    const lineWidth = (s: string) => textWidth?.measureText(s).width ?? s.length * size;
    const lines: string[] = [];
    for (const paragraph of label.split(/\r?\n/)) {
      let line = "";
      for (const ch of paragraph) {
        if (line && lineWidth(line + ch) > width - 56) { lines.push(line); line = ""; }
        line += ch;
      }
      lines.push(line);
    }
    callback?.(y - size / 3);
    for (const line of lines) {
      const node = document.createElementNS(ns, "text");
      node.setAttribute("x", centre ? String(width / 2) : "36");
      if (centre) node.setAttribute("text-anchor", "middle");
      node.setAttribute("y", String(y));
      node.setAttribute("font-size", String(size));
      node.setAttribute("fill", colors["--opd-text"]);
      node.textContent = line;
      out.append(node);
      y += size + 5;
    }
    return y;
  };
  let top = addText(labels.title, 28, 17);
  for (const item of details) if (item !== labels.title) top = addText(item, top, 12);
  for (const line of legend) top = addText(line.name, top, 12, y => {
    const dot = document.createElementNS(ns, "circle");
    dot.setAttribute("cx", "23");
    dot.setAttribute("cy", String(y));
    dot.setAttribute("r", "4");
    dot.setAttribute("fill", line.color);
    out.append(dot);
  });
  // The Y titles stand above the plot and the X title below it, horizontal and wrapped, so that long ones are never cut.
  top = addText(labels.right ? `Y · ${labels.y}` : labels.y, top + 6, 12);
  if (labels.right) top = addText(`Y₂ · ${labels.right}`, top, 12);
  top -= 8;
  const bottom = addText(labels.x, top + height + 8, 12, undefined, true);
  plot.querySelectorAll("[data-axis-label], [data-chart-interaction]").forEach(node => node.remove());
  plot.removeAttribute("class");
  plot.setAttribute("y", String(top));
  plot.setAttribute("width", String(width));
  plot.setAttribute("height", String(height));
  out.setAttribute("viewBox", `0 0 ${width} ${bottom}`);
  out.setAttribute("width", String(width));
  out.setAttribute("height", String(bottom));
  out.setAttribute("font-family", "sans-serif");
  const white = document.createElementNS(ns, "rect");
  white.setAttribute("width", "100%");
  white.setAttribute("height", "100%");
  white.setAttribute("fill", "#ffffff");
  out.prepend(white);
  out.append(plot);
  for (const element of out.querySelectorAll("*")) for (const attr of element.attributes) {
    if (!attr.value.startsWith("var(")) continue;
    const color = colors[attr.value.slice(4, -1)];
    if (color) element.setAttribute(attr.name, color);
  }
  const svgText = new XMLSerializer().serializeToString(out);
  return { width, height: bottom, svgText,
    blob: new Blob([svgText], { type: "image/svg+xml;charset=utf-8" }) };
}

export function pngAt2x({ width, height, blob }: ReturnType<typeof chartSvg>): Promise<Blob> {
  const url = URL.createObjectURL(blob);
  return new Promise<Blob>((resolve, reject) => {
    const image = new Image();
    image.onerror = reject;
    image.onload = () => {
      try {
        const canvas = document.createElement("canvas");
        canvas.width = width * 2;
        canvas.height = height * 2;
        const context = canvas.getContext("2d");
        if (!context) throw new Error("2D canvas unavailable");
        context.drawImage(image, 0, 0, canvas.width, canvas.height);
        canvas.toBlob(file => file ? resolve(file) : reject(new Error("PNG encoding failed")), "image/png");
      } catch (error) { reject(error); }
    };
    image.src = url;
  }).finally(() => URL.revokeObjectURL(url));
}

export async function exportChart(file: ChartFile, values: ChartValues, definition: ChartDefinition, labels: ChartLabels,
  x: ChartField, ys: ChartField[], lines: Line[], svg: SVGSVGElement | null, lang: string | undefined,
  pinned: boolean, t: TFunction, eligible: () => boolean) {
  const name = fileName({ name: labels.title.slice(0, 120) }).replace(/\.opd\.json$/, "");
  if (file === "csv") {
    const { headers, rows } = chartRows(values, t);
    downloadText(selectionCsv([headers, ...rows], lang), name + ".csv");
    return;
  }
  if (file === "xlsx") {
    const workbook = await writeWorkbook(chartSheets(values, definition, labels, x, ys, t, pinned));
    if (eligible()) downloadBlob(workbook, name + ".xlsx");
    return;
  }
  if (!svg) throw new Error("Chart preview unavailable");
  const image = chartSvg(svg, labels, definition.format?.legend === false ? [] : lines, [
    values.context ?? "", `${t(pinned ? "xy_keep.pinned" : "xy_keep.live")} · ${t("table_view.run", { id: values.run.id })} · ${new Date(values.run.date).toLocaleString(lang)}`,
  ]);
  if (file === "image") {
    await navigator.clipboard.write([new ClipboardItem({ "image/png": pngAt2x(image).then(blob => {
      if (!eligible()) throw new Error("Chart changed");
      return blob;
    }) })]);
  } else if (file === "svg") {
    downloadBlob(image.blob, name + ".svg");
  } else {
    const png = await pngAt2x(image);
    if (eligible()) downloadBlob(png, name + ".png");
  }
}
