import { useLayoutEffect, type RefObject } from "react";

const SYMBOLS_AND_PORTS = 'div:has(+ [data-testid="unit-label"]), .react-flow__handle';
const LABELS = [
  '[data-testid="unit-label"] > span:first-child',
  "[data-stream] > span:first-child",
  '[data-testid="unit-label"] > span:nth-child(2)',
  '[data-stream] > [data-testid^="values-"]',
];

/** Give symbols and ports first claim on space, followed by tags and then details. */
export function useDrawingLabels(canvas: RefObject<HTMLDivElement | null>) {
  useLayoutEffect(() => {
    const root = canvas.current;
    if (!root) return;
    let frame = 0;
    const layout = () => {
      frame = 0;
      const occupied = Array.from(root.querySelectorAll(SYMBOLS_AND_PORTS), element => element.getBoundingClientRect())
        .filter(rect => rect.width && rect.height);
      const labels = LABELS.flatMap(selector =>
        Array.from(root.querySelectorAll(selector), element => ({ element, rect: element.getBoundingClientRect() })));

      // Read all boxes before changing visibility. Hidden labels keep their layout so
      // they can return as soon as the zoom, route or contents leave enough space.
      for (const { element, rect } of labels) {
        const blocked = occupied.some(box => box.left < rect.right && box.right > rect.left
          && box.top < rect.bottom && box.bottom > rect.top);
        if (!blocked && rect.width && rect.height) occupied.push(rect);
        element.toggleAttribute("data-label-hidden", blocked);
      }
    };
    const schedule = () => { if (!frame) frame = requestAnimationFrame(layout); };
    const changes = new MutationObserver(schedule);
    changes.observe(root, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["style", "class"] });
    const resize = new ResizeObserver(schedule);
    resize.observe(root);
    document.fonts?.addEventListener("loadingdone", schedule);
    schedule();
    return () => {
      changes.disconnect();
      resize.disconnect();
      document.fonts?.removeEventListener("loadingdone", schedule);
      cancelAnimationFrame(frame);
    };
  }, [canvas]);
}
