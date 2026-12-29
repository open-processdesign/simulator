import { useTranslation } from "react-i18next";
import { CircleAlert, CircleCheck } from "lucide-react";
import type { Todo } from "./status";

/** What is still missing, in words and with a sign; a click goes to the input. */
export function StatusBar({ todo, onGo }: { todo: Todo[]; onGo: (item: Todo) => void }) {
  const { t } = useTranslation();
  return (
    <div role="status" className="min-w-0 text-sm">
      {todo.length === 0 ? <span className="flex items-center gap-1.5 text-ok"><CircleCheck aria-hidden className="size-4 shrink-0" />{t("equipment_window.ready")}</span> : (
        <button type="button" title={todo.map((x) => x.text).join("\n")} onClick={() => onGo(todo[0])} className="flex max-w-full items-center gap-1.5 text-left text-warn-text hover:underline">
          <CircleAlert aria-hidden className="size-4 shrink-0" />
          <span className="min-w-0">{todo[0].text}</span>
          {todo.length > 1 && <span className="shrink-0 text-muted">{t("equipment_window.more", { count: todo.length - 1 })}</span>}
        </button>
      )}
    </div>
  );
}
