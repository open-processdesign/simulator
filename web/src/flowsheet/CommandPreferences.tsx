import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  commandEntries, combinationOf, isCommandId, keysOf, move, pin, resetKeys, resetQuick, setKey, unpin, usePrefs, FIXED_QUICK,
} from "@/lib/commandPrefs";

const button = "rounded-md border border-border px-3 py-2 text-sm disabled:opacity-40";

export function CommandPreferences({ quick, bindings }: {
  quick: boolean; bindings: Map<string | undefined, { place: string }>;
}) {
  const { t } = useTranslation();
  const prefs = usePrefs();
  const [selected, select] = useState("");
  const [shortcut, setShortcut] = useState("");
  const [message, setMessage] = useState("");
  const name = (id: string) => t(commandEntries.find(([key]) => key === id)?.[1].name ?? id);
  const pinned = new Set<string>([...FIXED_QUICK, ...prefs.quick]);
  const options = commandEntries.filter(([id]) => isCommandId(id)
    && !["resetStart", "solveStep", "resumeSolve", "expandScope"].includes(id)
    && (!quick || !pinned.has(id)));
  return <div className="max-h-[60dvh] space-y-3 overflow-auto p-4">
    <form className="flex flex-wrap items-center gap-2" onSubmit={e => {
      e.preventDefault();
      if (!isCommandId(selected)) return;
      const error = quick ? pin(selected) : setKey(selected, shortcut)?.reason;
      setMessage(error ? t("workspace_cmd." + error) : "");
      if (!error && quick) select("");
    }}>
      <select aria-label={t("command.label")} className={button} value={selected} onChange={e => {
        select(e.target.value); setMessage(""); setShortcut("");
      }}>
        <option value="">{t("studio.pick")}</option>
        {options.map(([id]) => <option key={id} value={id}>{name(id)} · {bindings.get(id)?.place}</option>)}
      </select>
      {!quick && <input aria-label={t("workspace_cmd.shortcuts")} className={button} value={shortcut}
        onChange={e => setShortcut(e.target.value)} onKeyDown={e => {
          const combo = combinationOf(e);
          if (combo) { e.preventDefault(); setShortcut(combo); }
        }} />}
      <button className={button} type="submit" disabled={!selected || (!quick && !shortcut)}>
        {t(quick ? "run_history.pin" : "file.save")}
      </button>
      <button className={button} type="button" onClick={() => {
        if (quick) resetQuick(); else resetKeys();
        select(""); setMessage(""); setShortcut("");
      }}>{t("workspace_cmd.reset")}</button>
    </form>
    {message && <p role="status" className="text-warn-text">{message}</p>}
    <ul className="divide-y divide-border">
      {quick ? [...FIXED_QUICK, ...prefs.quick].map((id, i) => <li key={id} className="flex items-center gap-2 py-2">
        <span className="flex-1">{name(id)}</span>
        {i >= FIXED_QUICK.length && <>
          <button type="button" className={button} aria-label={t("workspace_cmd.up", { name: name(id) })}
            disabled={i === FIXED_QUICK.length} onClick={() => move(id, -1)}>↑</button>
          <button type="button" className={button} aria-label={t("workspace_cmd.down", { name: name(id) })}
            disabled={i === FIXED_QUICK.length + prefs.quick.length - 1} onClick={() => move(id, 1)}>↓</button>
          <button type="button" className={button} onClick={() => unpin(id)}>{t("workspace_cmd.unpin")}</button>
        </>}
      </li>) : commandEntries.map(([id]) => isCommandId(id) && keysOf(id).length > 0 &&
        <li key={id} className="flex justify-between gap-2 py-2"><span>{name(id)}</span><kbd>{keysOf(id).join(" / ")}</kbd></li>)}
    </ul>
  </div>;
}
