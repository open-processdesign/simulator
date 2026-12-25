import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { Grid } from "./CostTools";
import { Card } from "./shared";

const STATUSES = ["passed", "web", "failed", "blocked", "not_run"] as const;
type Counts = Partial<Record<"passed" | "failed" | "skipped" | "absent" | "web" | "blocked" | "not run", number>>;
interface Report {
  date: string; commit: string; engine: string; planned: number; distinct_tests: number; status: Counts;
  tests: Record<string, number>; categories: Record<string, Counts>;
  suites: { id: string; title: string; category: string; status: Counts; reference: number }[];
}

const REPOSITORY = "https://github.com/open-processdesign/simulator";
const sum = (c: Counts) => Object.values(c).reduce((a, b) => a + b, 0);
/** A linked test that was skipped or no longer exists proves nothing: it counts as failed. */
const count = (c: Counts, s: (typeof STATUSES)[number]) =>
  s === "failed" ? (c.failed ?? 0) + (c.skipped ?? 0) + (c.absent ?? 0) : c[s === "not_run" ? "not run" : s] ?? 0;

/** Planned cases of the validation campaign and what became of them in one recorded run (T543); written by `campaign.py report`. */
export function CampaignCoverage() {
  const { t, i18n } = useTranslation();
  const [report, setReport] = useState<Report | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  useEffect(() => {
    let mounted = true;
    void import("../../../validation/coverage.json").then((m) => { if (mounted) setReport(m.default as unknown as Report); });
    return () => { mounted = false; };
  }, []);
  if (!report) return null;

  const number = (n: number) => n.toLocaleString(i18n.resolvedLanguage);
  const link = (path: string, text: string) => <a href={`${REPOSITORY}/${path}`} target="_blank" rel="noreferrer" className="text-accent-strong underline">{text}</a>;
  const cells = (c: Counts) => STATUSES.map((s) => {
    const n = count(c, s);
    return s === "failed" && n > 0 ? <span className="text-error">{number(n)}</span> : number(n);
  });
  const headers = ["planned", ...STATUSES].map((k) => t(`analysis.validation.coverage.${k}`));
  const suites = report.suites.filter((s) => s.category === selected);
  return (
    <>
      <Card title={t("analysis.validation.coverage.title")}>
        <p className="text-sm text-muted">
          {t("analysis.validation.coverage.intro", {
            date: new Date(`${report.date}T12:00:00Z`).toLocaleDateString(i18n.resolvedLanguage, { dateStyle: "long" }), engine: report.engine,
            planned: number(report.planned), passed: number(count(report.status, "passed")), distinct: number(report.distinct_tests) })}
          {" "}{link(`commit/${report.commit}`, t("analysis.validation.coverage.commit", { commit: report.commit.slice(0, 7) }))}
          {" · "}{link("blob/main/docs/VALIDATION_REPORT.md", t("analysis.validation.coverage.report"))}
        </p>
        <Grid headers={[t("analysis.validation.coverage.category"), t("analysis.validation.coverage.calculations"), ...headers]}
          rows={[...Object.entries(report.categories).map(([key, c]) => ({ key, cells: [
            <button key="b" type="button" aria-pressed={key === selected} onClick={() => setSelected(key === selected ? null : key)}
              className={cn("text-left underline-offset-2 hover:underline", key === selected && "font-medium text-accent-strong")}>{t(`analysis.validation.coverage.categories.${key}`)}</button>,
            number(report.suites.filter((s) => s.category === key).length), number(sum(c)), ...cells(c)] })),
          { key: "all", cells: [<strong key="s">{t("analysis.validation.coverage.all")}</strong>, number(report.suites.length), number(report.planned), ...cells(report.status)] }]} />
        <p className="text-xs text-subtle">{t("analysis.validation.coverage.help")}</p>
      </Card>
      {selected && (
        <Card title={t("analysis.validation.coverage.suites", { category: t(`analysis.validation.coverage.categories.${selected}`) })}>
          <Grid headers={[t("analysis.validation.coverage.suite"), t("analysis.validation.coverage.calculation"), ...headers, t("analysis.validation.coverage.reference")]}
            rows={suites.map((s) => ({ key: s.id, cells: [s.id, <span key="n" lang="en">{s.title}</span>, number(sum(s.status)), ...cells(s.status), number(s.reference)] }))} />
          <p className="text-xs text-subtle">{t("analysis.validation.coverage.suites_help")} {link("blob/main/docs/validation_case_plan.csv", t("analysis.validation.coverage.plan"))}</p>
        </Card>
      )}
    </>
  );
}
