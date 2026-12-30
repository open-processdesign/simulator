import type { Column } from "@/engine/bootstrap";
import type { Profile, StudyResults } from "@/state/RunProvider";
import type { Kind, UnitSet } from "@/units/units";
import type { TableView } from "./tableSelection";

export type ChartSource =
  | { kind: "table"; view: TableView }
  | { kind: "profile"; unitId: string }
  | { kind: "sensitivity" };

export type ChartDefinition = {
  source: ChartSource;
  x: string;
  y: string[];
  units: UnitSet;
};

export type ChartField = {
  key: string;
  label: string;
  kind: Kind | "stage" | "unknown";
  unit: string;
  values: readonly (number | null | undefined)[];
};

export type ChartRequest =
  | { source: Extract<ChartSource, { kind: "table" }> }
  | { source: Extract<ChartSource, { kind: "profile" }>; expected: Profile }
  | { source: Extract<ChartSource, { kind: "sensitivity" }>;
      expected: NonNullable<StudyResults["sensitivity"]>; columns: Record<string, Column & { quantity: Kind }> };

export const OPEN_CHART = "opd:open-chart";
