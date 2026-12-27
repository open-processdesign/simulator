import "@testing-library/jest-dom/vitest";
import { afterEach } from "vitest";
import { cleanup, configure } from "@testing-library/react";
import i18n from "@/i18n";
import { LOCALES } from "@/i18n/locales";

// Rendering the whole app takes longer than the default 1 s on a busy CI machine; the wait still
// ends as soon as the element is there.
configure({ asyncUtilTimeout: 4000 });

afterEach(() => {
  cleanup();
  if (typeof window !== "undefined") window.location.hash = "";
});

// jsdom lacks the layout APIs React Flow uses; minimal stand-ins for tests.
if (typeof window !== "undefined") {
  window.innerWidth = 1440; // a desktop window; jsdom starts at 1024, which has no side panes
  class ResizeObserverStub {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  window.ResizeObserver ??= ResizeObserverStub as unknown as typeof ResizeObserver;
  class DOMMatrixStub {
    m22: number;
    constructor(transform?: string) {
      const scale = /scale\(([\d.]+)\)/.exec(transform ?? "");
      this.m22 = scale ? Number(scale[1]) : 1;
    }
  }
  (window as unknown as { DOMMatrixReadOnly: unknown }).DOMMatrixReadOnly ??= DOMMatrixStub;
}

// jsdom has no modal dialogs; opening and closing is all the tests need.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) { this.setAttribute("open", ""); };
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) { this.removeAttribute("open"); this.dispatchEvent(new Event("close")); };

// Tests have all languages from the start; the app loads one.
for (const [language, texts] of Object.entries(LOCALES)) i18n.addResourceBundle(language, "translation", texts, true, true);
