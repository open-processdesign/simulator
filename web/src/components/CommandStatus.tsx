import { useEffect, useState } from "react";

export function CommandStatus() {
  const [message, setMessage] = useState({ text: "", sequence: 0 });
  useEffect(() => {
    const announce = (event: Event) => setMessage(({ sequence }) => ({
      text: (event as CustomEvent<string>).detail, sequence: sequence + 1,
    }));
    window.addEventListener("opd-command-refused", announce);
    return () => window.removeEventListener("opd-command-refused", announce);
  }, []);
  return <div aria-live="polite" aria-atomic="true" className="sr-only" data-testid="command-status">{message.text && <span key={message.sequence}>{message.text}</span>}</div>;
}
