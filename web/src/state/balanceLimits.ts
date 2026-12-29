import type { Balance } from "./RunProvider";

// Associate the adapter's warning limits with that exact response. They
// are not fields of OPD Balance and must not reach strict OPD consumers.
export const balanceLimits = new WeakMap<Balance, { mass: number; energy: number }>();
