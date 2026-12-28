import { lazy } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";

/** The file is not kept for use without a network before it was opened once, and a new version of the site replaces it (T1548). */
export function PlantMissing() {
  const { t } = useTranslation();
  return (
    <div role="alert" className="flex max-w-3xl flex-col items-start gap-2 text-sm">
      <p className="text-error">{t("plant3d.missing")}</p>
      <Button type="button" size="sm" variant="secondary" onClick={() => window.location.reload()}>{t("crash.reload")}</Button>
    </div>
  );
}

/** The 3D plant, which comes with three.js when it is opened. Without its file it says so; the rest of the app goes on. */
export const openPlant = (load: () => Promise<typeof import("./PlantSection")>) => lazy(() => load().then((m) => ({ default: m.PlantSection }), () => ({ default: PlantMissing as unknown as (typeof import("./PlantSection"))["PlantSection"] })));
export const PlantSection = openPlant(() => import("./PlantSection"));
