import { Download } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { Flowsheet } from "@/opd/types";
import { fileName } from "@/state/persistence";
import { downloadText, tableCsv } from "./csv";
import type { List } from "./lists";

/** An engineering list on screen with its CSV button; `file` is the end of the file name. */
export function ListTable({ list, doc, title, file }: { list: List; doc: Flowsheet; title: string; file: string }) {
  const { t, i18n } = useTranslation();
  const { columns } = list;
  const exportCsv = () => downloadText(tableCsv([{ headers: columns.map((c) => c.label), rows: list.values }], i18n.resolvedLanguage),
    fileName(doc).replace(/\.opd\.json$/, `-${file}.csv`));
  return (
    <>
      <div className="flex justify-end">
        <Button type="button" variant="secondary" size="sm" onClick={exportCsv}><Download aria-hidden />{t("engineering_lists.export")}</Button>
      </div>
      <div className="overflow-x-auto rounded-md border border-border bg-surface">
        <table className="w-full text-sm" aria-label={title}>
          <thead className="border-b border-border text-xs text-muted">
            <tr>{columns.map((c) => <th key={c.key} className={`px-2 py-1.5 font-medium ${c.numeric ? "text-right" : "text-left"}`}>{c.label}</th>)}</tr>
          </thead>
          <tbody>{list.rows.map((r, k) => (
            <tr key={k} className="border-b border-border last:border-b-0">
              {columns.map((c, i) => <td key={c.key} className={`px-2 py-1 ${c.numeric ? "num text-right" : ""}`}>{r[i]}</td>)}
            </tr>
          ))}</tbody>
        </table>
      </div>
    </>
  );
}
