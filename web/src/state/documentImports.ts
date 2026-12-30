import type { TFunction } from "i18next";
import type { Flowsheet } from "@/opd/types";
import { parseDocuments } from "@/assignment/classroom";
import type { DwsimResult } from "@/dwsim/read";

const DWSIM_FILE = /\.dwxm[lz]$/i;
export interface Converted { file: string; result: DwsimResult }

export async function readProcessFiles(files: File[], t: TFunction) {
  const docs: Flowsheet[] = [];
  const errors: string[] = [];
  const converted: Converted[] = [];
  for (const file of files) {
    try {
      if (DWSIM_FILE.test(file.name)) {
        // Its reader is loaded only for such a file.
        const { readDwsim } = await import("@/dwsim/read");
        const result = await readDwsim(new Uint8Array(await file.arrayBuffer()), file.name).catch(() => null);
        if (result) { docs.push(result.doc); converted.push({ file: file.name, result }); }
        else errors.push(t("file.error_dwsim", { file: file.name }));
        continue;
      }
      const parsed = parseDocuments(await file.text());
      if (parsed.ok) docs.push(...parsed.docs);
      else errors.push(t(`file.error_${parsed.reason}`, { file: file.name }));
    } catch { errors.push(t("documents.readError", { file: file.name })); }
  }
  return { docs, errors, converted };
}
