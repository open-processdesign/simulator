import { expect, test } from "vitest";
import { Pace } from "./pace";

/** Pictures that take `ms` each, with `pause` before each of them is asked for; the number of the first one after which it is too slow. */
function slowAfter(ms: number, count: number, pause = 0) {
  const pace = new Pace();
  let now = 0;
  for (let k = 1; k <= count; k++) {
    now += pause;
    pace.ask(now);
    now += ms;
    if (pace.drawn(now)) return k;
  }
  return null;
}

test("tells slow pictures from fast ones, also when each takes over a second (T1551)", () => {
  expect(slowAfter(16, 200)).toBeNull();
  expect(slowAfter(32, 200)).toBeNull();
  expect(slowAfter(40, 200)).toBe(10);
  expect(slowAfter(700, 200)).toBe(4);
  expect(slowAfter(3000, 200)).toBe(4);
});

test("does not take pauses, or one slow picture, for a slow machine", () => {
  expect(slowAfter(16, 200, 400)).toBeNull();
  const pace = new Pace();
  let now = 0;
  for (let k = 0; k < 40; k++) {
    pace.ask(now);
    now += k === 3 ? 2500 : 16;
    expect(pace.drawn(now)).toBe(false);
  }
  expect(pace.drawn(now + 9000)).toBe(false); // nobody asked
  pace.ask(now);
  pace.forget();
  expect(pace.drawn(now + 60_000)).toBe(false);
});
