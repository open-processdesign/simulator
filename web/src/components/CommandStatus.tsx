import { useEffect, useState } from "react";

export function CommandStatus() {
  const [message, setMessage] = useState({ text: "", sequence: 0 });
  const [exportError, setExportError] = useState("");
  useEffect(() => {
    const announce = (event: Event) => setMessage(({ sequence }) => ({
      text: (event as CustomEvent<string>).detail, sequence: sequence + 1,
    }));
    window.addEventListener("opd-command-refused", announce);
    let timeout: ReturnType<typeof setTimeout>;
    const showExportError = (event: Event) => {
      clearTimeout(timeout);
      setExportError((event as CustomEvent<string>).detail);
      timeout = setTimeout(() => setExportError(""), 10000);
    };
    window.addEventListener("opd-export-refused", showExportError);
    return () => {
      window.removeEventListener("opd-command-refused", announce);
      window.removeEventListener("opd-export-refused", showExportError);
      clearTimeout(timeout);
    };
  }, []);
  return <>
    <div aria-live="polite" aria-atomic="true" className="sr-only" data-testid="command-status">{message.text && <span key={message.sequence}>{message.text}</span>}</div>
    {exportError && <div role="alert" className="fixed right-4 bottom-4 z-50 max-w-[calc(100%-2rem)] rounded-md border border-border bg-surface px-3 py-2 text-sm text-warn-text shadow">{exportError}</div>}
  </>;
}
