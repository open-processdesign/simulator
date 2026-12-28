import { lazy, Suspense, useState } from "react";
import { useTranslation } from "react-i18next";
import type { Flowsheet } from "@/opd/types";

const TemplateList = lazy(() => import("./TemplateList"));

export function TemplateLibrary({ open }: { open: (doc: Flowsheet) => void }) {
  const { t } = useTranslation();
  const [loaded, setLoaded] = useState(false);
  return <details className="rounded-md border border-border bg-surface p-3 text-xs"
    onToggle={event => { if (event.currentTarget.open) setLoaded(true); }}>
    <summary className="cursor-pointer font-semibold text-text">{t("templateLibrary.title")}</summary>
    {loaded && <Suspense fallback={<span role="status">…</span>}><TemplateList open={open} /></Suspense>}
  </details>;
}
