/** Below this many pictures per second the detail is lowered. */
export const SLOW = 30;

/**
 * Finds out from the time that pictures take whether they come too slowly. The time runs from asking for a picture to drawing it,
 * so a pause between two of them does not count, however long either is.
 */
export class Pace {
  private asked = -1;
  private times: number[] = [];

  ask(now: number) { this.asked = now; }

  /** Tells about a picture that is drawn now; answers whether the last ones were too slow. */
  drawn(now: number): boolean {
    if (this.asked < 0) return false; // nobody waited for it
    this.times.push(Math.max(0, now - this.asked));
    this.asked = -1;
    const all = this.times.reduce((a, b) => a + b, 0);
    if (this.times.length < 4 || (this.times.length < 10 && all < 1500)) return false;
    // The slowest is left out: something may have been prepared for it.
    const mean = (all - Math.max(...this.times)) / (this.times.length - 1);
    this.times = [];
    return mean > 1000 / SLOW;
  }

  /** The page was hidden: what waited says nothing. */
  forget() { this.asked = -1; this.times = []; }
}
