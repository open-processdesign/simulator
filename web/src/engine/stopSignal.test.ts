import { afterEach, expect, it, vi } from "vitest";
import { stopped } from "./stopSignal";

afterEach(() => vi.unstubAllGlobals());
const answering = (send: (this: { status: number }) => void) => vi.stubGlobal("XMLHttpRequest", class { status = 0; open() {} send = send; });

it("goes on while the address answers and stops when it does not", () => {
  answering(function () { this.status = 200; });
  expect(stopped("blob:x")).toBe(false);
  answering(() => { throw new Error("gone"); });
  expect(stopped("blob:x")).toBe(true);
  answering(function () { this.status = 404; });
  expect(stopped("blob:x")).toBe(true);
});
