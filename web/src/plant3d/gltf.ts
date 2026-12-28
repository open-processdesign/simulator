import { CanvasTexture, Mesh, MeshBasicMaterial, MeshStandardMaterial, PlaneGeometry, Scene, SRGBColorSpace, type Material } from "three";
import { GLTFExporter } from "three/examples/jsm/exporters/GLTFExporter.js";
import { merge, paint, type Palette } from "./build";
import type { Placed } from "./model";
import { pipeSolids, type Pipe } from "./pipes";

/** English on purpose: the file leaves the app, and its reader's language is not known. */
export const MARK = "Concept, not for construction";

export interface ExportInfo { name: string; /** Dimensions with their marks, by item. */ notes: Record<string, unknown> }

/** The scene of the file: one mesh for each item and each pipe, in metres, with the mark as a name, as data and as a sign on the ground. */
export function exportScene(placed: Placed[], pipes: Pipe[], palette: Palette, info: ExportInfo, sign: HTMLCanvasElement | null): Scene {
  const scene = new Scene(), paintwork = new MeshStandardMaterial({ vertexColors: true, metalness: 0.1, roughness: 0.75 });
  paintwork.name = "equipment";
  scene.name = `${info.name} (${MARK})`;
  scene.userData = { mark: MARK, note: "Schematic dimensions are assumed for the drawing. No layout, piping or safety design.", source: "Open Process Design", unit: "m" };
  for (const p of placed) {
    const { faces, edges, tones } = merge(p.shape.solids, 24);
    edges.dispose();
    paint(faces, tones, palette);
    const mesh = new Mesh(faces, paintwork);
    mesh.name = p.item.id;
    mesh.position.set(p.at[0], 0, p.at[1]);
    mesh.rotation.y = p.turn;
    mesh.userData = { kind: p.item.shape, count: p.item.count, dimensions: info.notes[p.item.id] };
    scene.add(mesh);
  }
  for (const pipe of pipes) {
    const { faces, edges, tones } = merge(pipeSolids(pipe), 8);
    edges.dispose();
    paint(faces, tones, palette, palette.pipe);
    const mesh = new Mesh(faces, paintwork);
    mesh.name = `pipe ${pipe.id}`;
    mesh.userData = { kind: "pipe", stream: pipe.stream ?? null };
    scene.add(mesh);
  }
  if (sign && placed.length) {
    const xs = placed.map((p) => p.at[0]), zs = placed.map((p) => p.at[1] + p.shape.footprint[1] / 2), wide = Math.max(6, (Math.max(...xs) - Math.min(...xs)) * 0.5), map = new CanvasTexture(sign);
    map.colorSpace = SRGBColorSpace;
    const plate = new Mesh(new PlaneGeometry(wide, (wide * sign.height) / sign.width).rotateX(-Math.PI / 2), new MeshBasicMaterial({ map }));
    plate.name = MARK;
    plate.position.set((Math.max(...xs) + Math.min(...xs)) / 2, 0.02, Math.max(...zs) + 2 + (wide * sign.height) / sign.width / 2);
    scene.add(plate);
  }
  return scene;
}

/** The words of the sign, drawn by the browser. */
export function drawSign(palette: Palette): HTMLCanvasElement {
  const canvas = document.createElement("canvas"), pen = canvas.getContext("2d")!;
  [canvas.width, canvas.height] = [1024, 128];
  pen.fillStyle = palette.background;
  pen.fillRect(0, 0, 1024, 128);
  pen.fillStyle = palette.accent;
  pen.font = "600 58px sans-serif";
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  pen.fillText(MARK, 512, 66, 980);
  return canvas;
}

/** A binary glTF 2.0 file. */
export async function toGlb(scene: Scene): Promise<ArrayBuffer> {
  const file = await new GLTFExporter().parseAsync(scene, { binary: true }) as ArrayBuffer;
  scene.traverse((o) => { if (o instanceof Mesh) { o.geometry.dispose(); (o.material as Material).dispose(); } });
  return file;
}
