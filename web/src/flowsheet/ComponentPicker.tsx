import { useTranslation } from "react-i18next";
import { ComponentSearch, useComponentNames } from "@/components/ComponentSearch";
import { useFlowsheet } from "@/state/FlowsheetProvider";

/** Populate the process component list without leaving the equipment editor. */
export function ComponentPicker() {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const labels = useComponentNames();
  return <div>
    <span aria-hidden="true" className="mb-1 block text-sm">{t("feed_window.add_component")}</span>
    <ComponentSearch label={t("feed_window.add_component")} components={doc.components} excluded={new Set(doc.components.map((c) => c.id))} {...labels}
    onPick={(choice) => {
      if (!("id" in choice)) dispatch({ type: "add_component", ...choice });
    }} />
  </div>;
}
