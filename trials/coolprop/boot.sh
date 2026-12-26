#!/usr/bin/env bash
# Start of the engine without and with CoolProp under Node, every run in a process of its own, variants in turn (T1325).
#   PYODIDE_DIST=<unpacked pyodide-314.0.8.tar.bz2> WHEEL_DIR=<wheels of versions.ts> COOLPROP=<coolprop wheel cp314 pyemscripten> [RUNS=5] trials/coolprop/boot.sh
set -euo pipefail
cd "$(dirname "$0")/../../web"
out=$(mktemp)
for _ in $(seq "${RUNS:-5}"); do
  for second in "" 1; do
    for wheel in "" "$COOLPROP"; do
      BOOT_OUT=$out SECOND=$second COOLPROP_WHEEL=$wheel npx vitest run --config coolprop-trial.config.ts > "$out.log" 2>&1 || { tail -30 "$out.log"; echo "a run failed (CoolProp: ${wheel:+yes})"; }
    done
  done
done
node -e '
const rows = require("fs").readFileSync(process.argv[1], "utf8").trim().split("\n").map((l) => JSON.parse(l));
const median = (v) => v.sort((a, b) => a - b)[Math.floor(v.length / 2)];
const sets = [[false, false], [true, false], [false, true], [true, true]].map(([coolprop, second]) => rows.filter((r) => r.coolprop === coolprop && r.second === second));
const steps = [...new Set(rows.flatMap((r) => Object.keys(r)))].filter((k) => k !== "coolprop" && k !== "second");
console.log(`median of ${sets.map((s) => s.length)} runs, ms or MiB\n| Step | today, first | with CoolProp, first | today, second | with CoolProp, second |\n|---|---|---|---|---|`);
for (const s of steps) console.log(`| ${s} | ` + sets.map((set) => { const v = set.map((r) => r[s]).filter((x) => x !== undefined); return v.length ? `${median(v)} (${Math.min(...v)}–${Math.max(...v)})` : "–"; }).join(" | ") + " |");
' "$out"
