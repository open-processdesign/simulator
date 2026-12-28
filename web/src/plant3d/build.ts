import { BoxGeometry, BufferAttribute, Color, CylinderGeometry, EdgesGeometry, Matrix4, SphereGeometry, TorusGeometry, Vector3, type BufferGeometry } from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { Axis, Solid, Tone } from "./model";

export type Palette = Record<Tone | "line" | "pipe" | "accent" | "background" | "grid" | "person", string>;

const TURN: Record<Axis, Matrix4> = {
  x: new Matrix4().makeRotationZ(-Math.PI / 2),
  y: new Matrix4(),
  z: new Matrix4().makeRotationX(Math.PI / 2),
};
export const TONES: Tone[] = ["body", "trim", "frame", "inside", "ground"];

/** `cut` leaves out the half that looks towards +z, and the ends. */
function solidGeometry({ kind, size, axis = "y", flip, at }: Solid, segments: number, cut: boolean): BufferGeometry {
  let g: BufferGeometry;
  if (kind === "box") g = new BoxGeometry(size[0], size[1], size[2]);
  else if (kind === "cylinder") g = new CylinderGeometry(size[1], size[0], size[2], segments, 1, cut, cut ? Math.PI / 2 : 0, cut ? Math.PI : Math.PI * 2);
  else if (kind === "ring") g = new TorusGeometry(size[0], size[1], 6, segments).rotateX(Math.PI / 2);
  else {
    g = new SphereGeometry(size[0], segments, Math.max(3, Math.round(segments / 5)), cut && !flip ? Math.PI : 0, cut ? Math.PI : Math.PI * 2, 0, Math.PI / 2);
    g.scale(1, size[1] / size[0], 1);
    if (flip) g.rotateX(Math.PI);
  }
  if (kind !== "box") g.applyMatrix4(TURN[axis]);
  return g.translate(...at);
}

/** One geometry for all solids of a shape, so that an item is one draw call; `tones` keeps what each corner is made of. */
export function merge(solids: Solid[], segments = 32, cut = false): { faces: BufferGeometry; edges: BufferGeometry; tones: Uint8Array; /** Where each solid ends, in corners and in triangles. */ ends: { corners: number; triangles: number }[] } {
  const parts = solids.map((s) => solidGeometry(s, segments, cut));
  const faces = parts.length > 1 ? mergeGeometries(parts) : parts[0].clone();
  const tones = new Uint8Array(faces.getAttribute("position").count);
  let k = 0, triangles = 0;
  const ends = parts.map((g, i) => {
    const n = g.getAttribute("position").count;
    tones.fill(TONES.indexOf(solids[i].tone), k, k + n);
    k += n;
    triangles += g.index!.count / 3;
    return { corners: k, triangles };
  });
  // Lines only at sharp corners; the rounding of a cylinder has none.
  const sharp = parts.filter((_, i) => solids[i].kind !== "ring" && solids[i].kind !== "dome").map((g) => new EdgesGeometry(g, 50));
  const edges = sharp.length > 1 ? mergeGeometries(sharp) : (sharp[0] ?? new EdgesGeometry(faces, 50)).clone();
  [...parts, ...sharp].forEach((g) => g.dispose());
  faces.deleteAttribute("uv");
  return { faces, edges, tones, ends };
}

/** Writes the colours of the palette, or one colour for the body, into the geometry, or into the corners `from` to `to` of it. */
export function paint(faces: BufferGeometry, tones: Uint8Array, palette: Palette, body?: string, from = 0, to = tones.length) {
  const colours = TONES.map((tone) => new Color(tone === "body" && body ? body : palette[tone]));
  const old = faces.getAttribute("color") as BufferAttribute | undefined;
  const target = old ?? new BufferAttribute(new Float32Array(tones.length * 3), 3);
  for (let k = from; k < to; k++) target.setXYZ(k, colours[tones[k]].r, colours[tones[k]].g, colours[tones[k]].b);
  target.needsUpdate = true;
  if (!old) faces.setAttribute("color", target);
}

export const UP = new Vector3(0, 1, 0);
