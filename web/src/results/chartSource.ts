import type { Profile, StudyResults } from "@/state/RunProvider";
import type { Kind, UnitSet } from "@/units/units";
import type { TableView } from "./tableSelection";

export type ChartSource =
  | { kind: "table"; view: TableView }
  | { kind: "profile"; unitId: string }
  | { kind: "sensitivity" }
  | { kind: "pump" | "phase" | "envelope"; key: string };

export type AxisFormat = { title?: string; min?: number; max?: number; log?: boolean };
export type ChartFormat = {
  title?: string;
  x?: AxisFormat;
  y?: AxisFormat;
  right?: AxisFormat;
  points?: boolean;
  grid?: boolean;
  legend?: boolean;
};

export type ChartDefinition = {
  source: ChartSource;
  x: string;
  y: string[];
  y2?: string[];
  units: UnitSet;
  format?: ChartFormat;
};

export type ChartRun = { id: number | string; document: string; date: string };
export type ChartValues = {
  fields: ChartField[];
  run: ChartRun;
  categories?: string[];
  context?: string;
};

export type SavedChart = ChartDefinition & { id: string; name: string; report?: boolean };
export type ChartBook = { version: 1; definitions: SavedChart[]; pinned: Record<string, ChartValues> };

export type ChartField = {
  key: string;
  label: string;
  kind: Kind | "stage" | "unknown";
  unit: string;
  values: readonly (number | null | undefined)[];
};

export type ChartRequest =
  | { source: Extract<ChartSource, { kind: "table" }> }
  | { source: Extract<ChartSource, { kind: "profile" }>; expected?: Profile }
  | { source: Extract<ChartSource, { kind: "sensitivity" }>;
      expected?: NonNullable<StudyResults["sensitivity"]> }
  | { source: Extract<ChartSource, { key: string }> }
  | { action: string };

export const OPEN_CHART = "opd:open-chart";
export const canCopyImage = () => typeof ClipboardItem !== "undefined" && !!navigator.clipboard?.write
  && (ClipboardItem.supports?.("image/png") ?? true);
