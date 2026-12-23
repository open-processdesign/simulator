import { useState } from "react";

/** Text being edited that follows the shown value when that changes. It is adjusted while rendering:
 *  an effect can run after the first keystrokes on a busy page and would wipe them. */
export function useDraftText(shown: string) {
  const [text, setText] = useState(shown);
  const [previous, setPrevious] = useState(shown);
  if (previous !== shown) {
    setPrevious(shown);
    setText(shown);
  }
  return [text, setText] as const;
}
