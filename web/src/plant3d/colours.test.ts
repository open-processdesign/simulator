import { expect, it } from "vitest";
import type { RunResults } from "@/state/RunProvider";
import { colouring, RAMP, ramp } from "./colours";
import { APART, marks, MOST } from "./flow";
import type { Pipe } from "./pipes";

const at = (temperature: number) => ({ temperature: { value: temperature, unit: "K" }, molar_flow: { value: temperature / 100, unit: "mol/s" } });
const results = { converged: true, streams: { S1: at(300), S2: at(400), S3: { pressure: { value: 1e5, unit: "Pa" } } }, units: { U1: { temperature: { value: 500, unit: "K" } }, U2: { duty: { value: 1, unit: "W" } } } } as unknown as RunResults;

it("colours streams, and units that have the value, between the lowest and the highest (T1548)", () => {
  const c = colouring(results, "temperature")!;
  expect([c.low, c.high]).toEqual([300, 500]);
  expect(c.streams).toEqual({ S1: RAMP[0].toLowerCase(), S2: ramp(0.5) });
  expect(c.units).toEqual({ U1: RAMP[3].toLowerCase() });
  expect(colouring(results, "molar_flow")!.units).toEqual({});
  expect(colouring({ ...results, streams: {} }, "temperature")).toBeNull();
  expect(ramp(-1)).toBe(ramp(0));
  expect(ramp(2)).toBe(ramp(1));
});

it("puts marks along the pipe in its direction and keeps them on it while they move", () => {
  const pipe: Pipe = { id: "S1", stream: "S1", radius: 0.1, points: [[0, 1, 0], [6, 1, 0], [6, 1, 9]] };
  const first = marks([pipe], 0), later = marks([pipe], 1);
  expect(first.length).toBe(15 / APART);
  expect(first[0]).toEqual({ at: [0, 1, 0], along: [1, 0, 0], radius: 0.1 });
  expect(later[0].at).toEqual([1, 1, 0]);
  expect(later.at(-1)!.along).toEqual([0, 0, 1]);
  for (const t of [0.5, 2.9, 3, 100]) for (const { at: [x, y, z] } of marks([pipe], t)) expect(y === 1 && ((z === 0 && x >= 0 && x <= 6) || (x === 6 && z >= 0 && z <= 9))).toBe(true);
  expect(marks(Array.from({ length: 900 }, () => pipe), 0).length).toBe(MOST);
});
