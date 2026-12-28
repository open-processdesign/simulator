import type { Palette } from "./build";

const channel = (hex: string, k: number) => parseInt(hex.slice(1 + 2 * k, 3 + 2 * k), 16);
/** `share` of the second colour in the first; both as #rrggbb. */
export const mix = (a: string, b: string, share: number) =>
  `#${[0, 1, 2].map((k) => Math.round(channel(a, k) * (1 - share) + channel(b, k) * share).toString(16).padStart(2, "0")).join("")}`;

/** The colours of the design system at this place of the page, so that light and dark follow it. */
export function paletteAt(element: Element): Palette {
  const style = getComputedStyle(element);
  const token = (name: string, otherwise: string) => (/^#[0-9a-f]{6}$/i.exec(style.getPropertyValue(`--opd-${name}`).trim()) ?? [otherwise])[0];
  const background = token("bg", "#FAF8F4"), text = token("text", "#1F1D1A"), border = token("border-strong", "#D4CEC3"), steel = token("text-subtle", "#6E685F");
  const dark = channel(background, 1) < 128;
  return {
    background, accent: token("accent", "#D9733B"), grid: mix(background, border, dark ? 0.8 : 0.75),
    body: dark ? mix(steel, background, 0.2) : mix(border, background, 0.35), trim: mix(border, steel, dark ? 0.1 : 0.45), frame: mix(steel, text, dark ? 0 : 0.3),
    inside: token("accent", "#D9733B"), ground: border, pipe: mix(border, steel, dark ? 0.55 : 0.75), line: dark ? background : text, person: steel,
  };
}
