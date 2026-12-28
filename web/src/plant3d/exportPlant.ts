import type { Palette } from "./build";
import type { Drawn, Placed } from "./model";
import type { Pipe } from "./pipes";

/** Saves the plant as a glTF file. The exporter comes only when it is asked for. */
export async function exportPlant(name: string, items: Drawn[], placed: Placed[], pipes: Pipe[], palette: Palette) {
  const { drawSign, exportScene, toGlb } = await import("./gltf");
  const notes = Object.fromEntries(items.map((x) => [x.id, x.dimensions]));
  const file = await toGlb(exportScene(placed, pipes, palette, { name, notes }, drawSign(palette)));
  const link = document.createElement("a"), url = URL.createObjectURL(new Blob([file], { type: "model/gltf-binary" }));
  link.href = url;
  link.download = `${name.replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "") || "plant"}-concept.glb`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
