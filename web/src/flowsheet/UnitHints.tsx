import { useTranslation } from "react-i18next";
import { Info } from "lucide-react";
import { HINT_SOURCES } from "./hints";

type HintText = { define: string; ranges: string[]; mistakes: string[] };

/**
 * Side-panel hint for the selected unit (T100): which inputs define it is always shown;
 * typical values, common mistakes and sources fold out. Text from `hints.units.<type>`.
 */
export function UnitHints({ type }: { type: string }) {
  const { t, i18n } = useTranslation();
  if (!i18n.exists(`hints.units.${type}.define`)) return null;
  const hint = t(`hints.units.${type}`, { returnObjects: true }) as HintText;
  const sources = HINT_SOURCES[type] ?? [];
  const more = hint.ranges.length > 0 || hint.mistakes.length > 0;

  return (
    <section aria-label={t("hints.title")} className="flex flex-col gap-1.5 rounded-md border border-border bg-surface p-3 text-sm">
      <h3 className="flex items-center gap-1.5 font-semibold">
        <Info aria-hidden className="size-4 text-accent-strong" />
        {t("hints.title")}
      </h3>
      <p>{hint.define}</p>
      {more && (
        <details>
          <summary className="cursor-pointer text-muted">{t("hints.more")}</summary>
          <div className="mt-1.5 flex flex-col gap-1.5">
            {hint.ranges.length > 0 && <HintList title={t("hints.ranges")} items={hint.ranges} />}
            {hint.mistakes.length > 0 && <HintList title={t("hints.mistakes")} items={hint.mistakes} />}
            {sources.length > 0 && (
              <p className="text-xs text-subtle">
                {t("hints.sources")}: {sources.map((s) => t(`hints.refs.${s}`)).join("; ")}
              </p>
            )}
          </div>
        </details>
      )}
    </section>
  );
}

function HintList({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <h4 className="text-xs font-medium text-muted">{title}</h4>
      <ul className="list-disc pl-4">
        {items.map((x) => <li key={x}>{x}</li>)}
      </ul>
    </div>
  );
}
