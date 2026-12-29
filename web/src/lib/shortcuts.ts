/** Editing controls and dialogs own their keys, unless the command works `anywhere`. Ctrl bindings also work with Command on macOS. */
export function matchesCommandKey(command: { keys: readonly string[] }, event: KeyboardEvent, anywhere = false): boolean {
  if (event.defaultPrevented || event.isComposing || event.altKey) return false;
  const target = event.target;
  if (!anywhere && target instanceof Element && target.closest("input, textarea, select, dialog, [role=dialog]")) return false;
  const editable = !anywhere && target instanceof Element ? target.closest("[contenteditable]") : null;
  if (editable && editable.getAttribute("contenteditable") !== "false") return false;
  const prefix = (event.ctrlKey || event.metaKey ? "Ctrl+" : "") + (event.shiftKey ? "Shift+" : "");
  return command.keys.some((key) => key.toLowerCase() === (prefix + event.key).toLowerCase());
}
