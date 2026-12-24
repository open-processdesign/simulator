import { expect, it } from "vitest";
import { readKinetics } from "./kineticData";

it("starts an experiment at every line with t = 0", () => {
  const data = readKinetics("T t A B\n320 0 10 0\n320 5 8,5 -\n\n340, 0, 9, 1\n340, 2, 4, 6\n340, 4, -, 8");
  expect(data.row).toBeNull();
  expect(data.experiments).toEqual([
    { temperature: 320, initial: { A: 10, B: 0 }, points: [{ time: 5, concentrations: { A: 8.5 } }] },
    { temperature: 340, initial: { A: 9, B: 1 }, points: [{ time: 2, concentrations: { A: 4, B: 6 } }, { time: 4, concentrations: { B: 8 } }] }]);
  expect(readKinetics("T,t,A\n320,0,10\n320,5,8").experiments[0].points[0].concentrations).toEqual({ A: 8 });
});

it("names the line that cannot be read", () => {
  expect(readKinetics("320 0 10\n320 5 8").row).toBe(1); // no names
  expect(readKinetics("T t A\n320 5 8").row).toBe(2); // no start
  expect(readKinetics("T t A\n320 0 -").row).toBe(2);
  expect(readKinetics("T t A\n320 0 10\n330 5 8").row).toBe(3); // the temperature changes within an experiment
  expect(readKinetics("T t A\n320 0 10\n320 5 8\n320 5 7").row).toBe(4);
  expect(readKinetics("T t A\n320 0 10\n320 5 8 9").row).toBe(3);
  expect(readKinetics("T t A\n320 0 10").experiments).toEqual([]);
});
