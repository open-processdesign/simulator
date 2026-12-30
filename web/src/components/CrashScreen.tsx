import { Component, type ErrorInfo, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Download, ExternalLink, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Flowsheet } from "@/opd/types";
import { issueLink, reportText, reportTitle, type Report } from "@/reportIssue/issue";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { downloadDocument, setBookAside, storedDocuments } from "@/state/persistence";

interface GuardProps {
  children: ReactNode;
  /** A new value tries the content again: another view, another tool, an edited flowsheet. */
  resetOn?: unknown;
  fallback: (error: Error, retry: () => void) => ReactNode;
}

/** Catches an error while drawing, so that one broken part does not leave an empty page (T1019). */
export class Guard extends Component<GuardProps, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: unknown) {
    return { error: error instanceof Error ? error : new Error(String(error)) };
  }
  componentDidCatch(error: unknown, info: ErrorInfo) {
    console.error("A part of the page failed:", error, info.componentStack);
  }
  componentDidUpdate(before: GuardProps) {
    if (this.state.error && before.resetOn !== this.props.resetOn) this.retry();
  }
  retry = () => this.setState({ error: null });
  render() {
    return this.state.error ? this.props.fallback(this.state.error, this.retry) : this.props.children;
  }
}

function Message({ error, retry, docs, aside, title, text }: {
  error: Error; retry?: () => void; docs: Flowsheet[]; aside?: () => void; title: string; text: string;
}) {
  const { t } = useTranslation();
  const report: Report = { kind: "error", text: "", error: (error.stack || error.message).slice(0, 1500) };
  const link = issueLink(reportTitle(report), reportText(report));
  return (
    <div role="alert" className="mx-auto flex max-w-xl flex-col gap-3 px-6 py-10 text-sm">
      <h1 className="font-display text-2xl font-medium">{title}</h1>
      <p className="text-muted">{text}</p>
      <div className="flex flex-wrap gap-2">
        {docs.length > 0 && <Button onClick={() => docs.forEach(downloadDocument)}><Download />{t("crash.save", { count: docs.length })}</Button>}
        {retry && <Button variant="secondary" onClick={retry}>{t("crash.retry")}</Button>}
        <Button variant="secondary" onClick={() => window.location.reload()}><RotateCcw />{t("crash.reload")}</Button>
        {link && <Button variant="secondary" asChild><a href={link} target="_blank" rel="noreferrer"><ExternalLink />{t("report_issue.crash")}</a></Button>}
      </div>
      {aside && docs.length > 0 && (
        <div className="border-t border-border pt-3">
          <p className="mb-2 text-muted">{t("crash.aside_help")}</p>
          <Button variant="secondary" onClick={aside}>{t("crash.aside")}</Button>
        </div>
      )}
      <details>
        <summary className="cursor-pointer text-muted">{t("crash.details")}</summary>
        <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap rounded-sm bg-surface-muted p-3 font-mono text-xs">{error.stack || error.message}</pre>
      </details>
    </div>
  );
}

/** Around one view or tool: menus, tabs and undo keep working. */
export function ViewGuard({ name, children, onRetry }: { name: string; children: ReactNode; onRetry?: () => void }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  return <Guard key={name} resetOn={doc} fallback={(error, retry) =>
    <Message error={error} retry={() => { onRetry?.(); retry(); }} docs={[doc]} title={t("crash.view_title")} text={t("crash.view_text")} />}>{children}</Guard>;
}

function leaveAside() {
  setBookAside();
  window.location.hash = "/flowsheet";
  window.location.reload();
}

/** Around the whole page. Nothing else may be left, so it reads the flowsheets from the browser's storage. */
export function PageGuard({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  return <Guard fallback={(error) =>
    <Message error={error} docs={storedDocuments()} aside={leaveAside} title={t("crash.page_title")} text={t("crash.page_text")} />}>{children}</Guard>;
}
