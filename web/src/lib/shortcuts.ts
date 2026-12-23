/** The letter pressed with Ctrl or ⌘, or null when the keys belong to a text field, a dialog or selected text. */
export function commandKey(e: KeyboardEvent): string | null {
  if (!(e.ctrlKey || e.metaKey) || e.altKey || e.defaultPrevented) return null;
  if (e.target instanceof Element && e.target.closest("input, textarea, select, [contenteditable=true], [role=dialog]")) return null;
  return e.key.toLowerCase();
}
