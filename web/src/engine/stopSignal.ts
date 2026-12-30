/**
 * A way to reach a calculation that is running (T1376, D777). While Python calculates, the worker takes no message, and
 * shared memory needs headers that a static site cannot send. But the worker can ask for an address and wait for the
 * answer: the page makes a small object with an address of its own and withdraws the address to say stop.
 */
export interface StopSignal { url: string; stop: () => void }

export function stopSignal(): StopSignal {
  const url = URL.createObjectURL(new Blob(["go on"]));
  let active = true;
  return { url, stop: () => {
    if (!active) return;
    active = false;
    URL.revokeObjectURL(url);
  } };
}

/** In the worker: true once the address is withdrawn. */
export function stopped(url: string): boolean {
  try {
    const request = new XMLHttpRequest();
    request.open("GET", url, false);
    request.send();
    return request.status !== 200;
  } catch {
    return true;
  }
}
