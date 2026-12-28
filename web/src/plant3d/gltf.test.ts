import { writeFileSync } from "node:fs";
import { expect, it } from "vitest";
import { arrange } from "./arrange";
import { EXAMPLES } from "./cases";
import { exportScene, MARK, toGlb } from "./gltf";
import { paletteAt } from "./palette";
import { route } from "./pipes";

/** Reads the parts of a binary glTF 2.0 file: https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#binary-gltf-layout */
function read(file: ArrayBuffer) {
  const view = new DataView(file), length = view.getUint32(12, true);
  return { magic: view.getUint32(0, true), version: view.getUint32(4, true), size: view.getUint32(8, true), json: JSON.parse(new TextDecoder().decode(new Uint8Array(file, 20, length))) };
}

it("writes one node for each item and pipe, in metres, with the mark inside (T1550)", async () => {
  const { doc, items } = EXAMPLES.find((e) => e.name === "hda-chemcad-validation")!, plant = arrange(items, doc), pipes = route(plant, doc, []);
  const file = await toGlb(exportScene(plant.placed, pipes, paletteAt(document.body), { name: "HDA", notes: Object.fromEntries(items.map((x) => [x.id, x.dimensions])) }, null));
  if (process.env.GLB) writeFileSync(process.env.GLB, new Uint8Array(file)); // for the validator of Khronos and other programs
  const { magic, version, size, json } = read(file);
  expect([magic, version, size]).toEqual([0x46546c67, 2, file.byteLength]);
  expect(json.scenes[0].name).toBe(`HDA (${MARK})`);
  expect(json.scenes[0].extras).toMatchObject({ mark: MARK, unit: "m" });
  const names = json.nodes.map((n: { name: string }) => n.name);
  expect(names).toEqual(expect.arrayContaining([...items.map((x) => x.id), ...pipes.map((p) => `pipe ${p.id}`)]));
  const column = json.nodes.find((n: { name: string }) => n.name === "T-15"), at = plant.placed.find((p) => p.item.id === "T-15")!.at;
  expect(column.translation ?? [column.matrix[12], column.matrix[13], column.matrix[14]]).toEqual([at[0], 0, at[1]]);
  expect(column.extras.dimensions.diameter).toMatchObject({ value: 1.2, source: "schematic" });
  // The highest point of the column in the file is that of the drawing.
  const top = json.accessors[json.meshes[column.mesh].primitives[0].attributes.POSITION].max[1];
  expect(top).toBeCloseTo(plant.placed.find((p) => p.item.id === "T-15")!.shape.height, 1);
});
