import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";

export default function DirtyClose({ name, answer }: {
  name: string; answer: (choice: "save" | "discard" | "cancel") => void;
}) {
  const { t } = useTranslation();
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const root = dialog.current;
    root?.showModal();
    root?.querySelector<HTMLButtonElement>("button:last-child")?.focus();
    return () => root?.close();
  }, []);
  return <dialog ref={dialog} className="quick-find" aria-labelledby="close-document"
    onCancel={e => { e.preventDefault(); answer("cancel"); }}>
    <div className="space-y-4 p-4">
      <h2 id="close-document" className="font-medium">{t("workspace_cmd.dirty", { name })}</h2>
      <div className="flex flex-wrap justify-end gap-2">
        {(["save", "discard", "cancel"] as const).map(choice =>
          <button key={choice} type="button" autoFocus={choice === "cancel"} className="rounded-md border border-border px-3 py-2"
            onClick={() => answer(choice)}>{t(choice === "save" ? "file.save" : `workspace_cmd.${choice}`)}</button>)}
      </div>
    </div>
  </dialog>;
}
