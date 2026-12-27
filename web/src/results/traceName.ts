import type { TFunction } from "i18next";

/** Name of a trace: a unit by its id, a recycle loop by the stream at which it is cut, and the optimiser (T1408). */
export function traceName(t: TFunction, id: string) {
  const [group, stream] = id.split("/");
  return group === "recycle" && stream ? t("trace.names.recycle", { id: stream }) : group === "stream" && stream ? t("trace.names.stream", { id: stream })
    : id === "study/optimiser" ? t("trace.names.optimiser") : id;
}
