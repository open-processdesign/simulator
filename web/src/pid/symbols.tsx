import type { Fail, Place, ValveType } from "./model";

/** Own drawings of instrument and valve symbols in the shapes of ISA-5.1 (T272). */
export const BUBBLE = 40;

/** Circle with the letters over the loop number; a line shows the place, a square the shared display. */
export function Bubble({ letters, number, place, shared, size = BUBBLE }: {
  letters: string; number: number | string; place: Place; shared?: boolean; size?: number;
}) {
  return (
    <svg viewBox="-20 -20 40 40" width={size} height={size} aria-hidden style={{ display: "block", overflow: "visible" }}
      fill="var(--opd-surface)" stroke="currentColor" strokeWidth={1.4}>
      {shared && <rect x={-19} y={-19} width={38} height={38} />}
      <circle r={19} />
      {place !== "field" && <line x1={-19} x2={19} y1={0} y2={0} strokeDasharray={place === "behind" ? "4 3" : undefined} />}
      <g fill="currentColor" stroke="none" textAnchor="middle" fontSize={11} fontWeight={600}>
        <text y={number === "" && place === "field" ? 4 : -4}>{letters}</text>
        <text y={12} fontSize={10} fontWeight={500}>{number}</text>
      </g>
    </svg>
  );
}

/** Spring-loaded angle valve: inlet from below, outlet to the right. */
export function ReliefValve({ size = BUBBLE }: { size?: number }) {
  return (
    <svg viewBox="-20 -20 40 40" width={size} height={size} aria-hidden style={{ display: "block", overflow: "visible" }}
      fill="var(--opd-surface)" stroke="currentColor" strokeWidth={1.4} strokeLinejoin="round">
      <path d="M0 4 L-7 18 H7 Z M0 4 L14 -3 V11 Z" />
      <path d="M0 4 V-18 M-5 -5 L5 -8 M-5 -9 L5 -12 M-5 -13 L5 -16" fill="none" />
    </svg>
  );
}

/** A valve in a pipe that runs from left to right, centred on 0, 0. */
export function ValveBody({ type, fail }: { type: ValveType; fail?: Fail }) {
  return (
    <g fill="var(--opd-surface)" stroke="currentColor" strokeWidth={1.4} strokeLinejoin="round">
      {type === "check"
        ? <><rect x={-10} y={-7} width={20} height={14} stroke="none" /><path d="M-10 -7 V7 M10 -7 V7 M-10 -7 L10 7" fill="none" /><path d="M10 7 L3.5 5.6 L6.6 1.2 Z" fill="currentColor" /></>
        : <path d="M-11 -7 V7 L11 -7 V7 Z" />}
      {type === "globe" && <circle r={3.6} fill="currentColor" />}
      {type === "ball" && <circle r={4.6} />}
      {type === "control" && <>
        <path d="M0 0 V-15" fill="none" />
        <path d="M-9 -15 A9 8 0 0 1 9 -15 Z" />
        {fail === "open" && <path d="M-3 -8 L0 -12 L3 -8" fill="none" />}
        {fail === "closed" && <path d="M-3 -10 L0 -6 L3 -10" fill="none" />}
        {fail === "last" && <path d="M-4 -7 H4 M-4 -10 H4" fill="none" />}
      </>}
    </g>
  );
}

/** Top of a control valve's actuator above the pipe, where its signal arrives. */
export const ACTUATOR = 23;
