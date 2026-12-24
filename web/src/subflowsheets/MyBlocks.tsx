import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Boxes, Download, FolderOpen, Trash2 } from "lucide-react";
import { DRAG_TYPE } from "@/flowsheet/Palette";
import { downloadDocument, parseDocument } from "@/state/persistence";
import { BLOCK_TYPE, asBlock, deleteBlock, saveBlock, useBlocks } from "./blocks";

/** The user's own process blocks in the palette (T276). A block is saved from its right-click menu, or read from a file. */
export function MyBlocks({ query, onAdd }: { query: string; onAdd: (type: string) => void }) {
  const { t, i18n } = useTranslation();
  const all = useBlocks();
  const picker = useRef<HTMLInputElement>(null);
  const [problem, setProblem] = useState("");
  const lang = i18n.resolvedLanguage;
  const found = all.filter((b) => b.name.toLocaleLowerCase(lang).includes(query));
  if (query && !found.length) return null;
  const read = async (file: File) => {
    const parsed = parseDocument(await file.text().catch(() => ""));
    const block = parsed.ok ? asBlock(parsed.doc) : null;
    setProblem(!block ? t("sub.bad_file", { file: file.name }) : saveBlock(block) ? "" : t("sub.no_room"));
  };
  const button = "rounded-sm p-1 text-muted hover:text-text";
  return (
    <details open>
      <summary className="cursor-pointer py-1 text-xs font-medium text-muted">{t("sub.mine")} <span className="num float-right">{found.length}</span></summary>
      <ul className="flex flex-col gap-1">
        {found.map((b) => (
          <li key={b.id} className="flex items-center rounded-sm border border-border bg-surface text-xs hover:border-border-strong">
            <button type="button" draggable title={t("sub.add_block", { name: b.name })} onClick={() => onAdd(BLOCK_TYPE + b.id)}
              onDragStart={(e) => { e.dataTransfer.setData(DRAG_TYPE, BLOCK_TYPE + b.id); e.dataTransfer.effectAllowed = "move"; }}
              className="flex min-w-0 flex-1 items-center gap-2 px-2 py-1.5 text-left">
              <Boxes aria-hidden className="size-4 shrink-0 text-accent-strong" />
              <span className="truncate font-medium">{b.name}</span>
              <span className="ml-auto shrink-0 text-muted">{t("menu.units", { n: b.doc.units.length })}</span>
            </button>
            <button type="button" className={button} aria-label={t("sub.save_file", { name: b.name })} title={t("sub.save_file", { name: b.name })} onClick={() => downloadDocument(b.doc)}><Download size={14} /></button>
            <button type="button" className={`${button} hover:text-error`} aria-label={t("sub.forget", { name: b.name })} title={t("sub.forget", { name: b.name })}
              onClick={() => window.confirm(t("sub.forget_ask", { name: b.name })) && deleteBlock(b.id)}><Trash2 size={14} /></button>
          </li>
        ))}
      </ul>
      {!all.length && <p className="px-1 text-xs text-subtle">{t("sub.mine_empty")}</p>}
      <button type="button" onClick={() => picker.current?.click()} className="mt-1 flex items-center gap-1.5 rounded-sm px-1 py-0.5 text-xs text-accent-strong hover:underline">
        <FolderOpen aria-hidden size={13} />{t("sub.read_file")}
      </button>
      <input ref={picker} type="file" hidden accept=".json,application/json" aria-label={t("sub.read_file")} onChange={(e) => { const file = e.target.files?.[0]; if (file) void read(file); e.target.value = ""; }} />
      {problem && <p role="alert" className="px-1 text-xs text-error">{problem}</p>}
    </details>
  );
}
