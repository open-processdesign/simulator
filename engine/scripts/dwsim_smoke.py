"""T90 spike: solve the flash-drum example on a running DWSIM MCP server and compare it with
the reference engine.

    export DWSIM_MCP_URL=http://<host>:5901 DWSIM_MCP_TOKEN=<token>
    python engine/scripts/dwsim_smoke.py

Prints server health, wall times, and DWSIM vs. reference vapour fraction and phase
compositions with relative differences. Exit code 1 if the server cannot be reached.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from opd_engine.adapters.dwsim_mcp_client import (  # noqa: E402
    DwsimMcpClient,
    http_transport,
    solve_flash_drum,
)

PACKAGES = {"PR": "Peng-Robinson (PR)", "SRK": "Soave-Redlich-Kwong (SRK)"}  # DWSIM names


def main() -> int:
    url = os.environ.get("DWSIM_MCP_URL", "http://localhost:5901")
    client = DwsimMcpClient(http_transport(url, os.environ.get("DWSIM_MCP_TOKEN")))
    try:
        print("health:", client.health())
    except OSError as exc:
        print(f"cannot reach {url}: {exc}", file=sys.stderr)
        return 1
    print("server:", client.initialize().get("serverInfo"))
    print("tools:", len(client.list_tools()))

    doc = json.loads((ROOT / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))
    comps = {c["id"]: c["name"] for c in doc["components"]}
    mw = {"benzene": 78.11, "toluene": 92.14}  # g/mol, only used to convert the feed basis
    drum = next(u for u in doc["units"] if u["type"] == "flash")["specs"]
    feed = next(s for s in doc["streams"] if s["id"] == "S1")["state"]
    T, P = drum["temperature"]["value"], drum["pressure"]["value"]

    t0 = time.perf_counter()
    dw = solve_flash_drum(client, comps, mw, feed["mole_fractions"], T, P,
                          feed["molar_flow"]["value"], PACKAGES[doc["thermo"]["package"]])
    t_dw = time.perf_counter() - t0
    vf_dw = dw["vapor"]["molar_flow_mol_s"] / dw["feed"]["molar_flow_mol_s"]

    def overall(stream: dict) -> dict[str, float]:
        ph = next(p for p in stream["phases"] if p["name"].lower() == "mixture")  # DWSIM's overall phase
        return {k: v["mole_fraction"] for k, v in ph["compounds"].items()}

    print(f"\nDWSIM solve: {t_dw:.2f} s, solve result: {dw['solve']}")
    rows = [("vapour fraction", vf_dw, None)]
    y_dw, x_dw = overall(dw["vapor"]), overall(dw["liquid"])

    try:
        from opd_engine.adapters.reference import ReferenceAdapter
    except ImportError:
        ReferenceAdapter = None  # noqa: N806
    if ReferenceAdapter is not None:
        res = ReferenceAdapter().simulate(doc).document["results"]["streams"]
        rows = [("vapour fraction", vf_dw, res["S2"]["molar_flow"]["value"] / feed["molar_flow"]["value"])]
        for cid, name in comps.items():
            rows.append((f"y {cid}", y_dw.get(name), res["S2"]["mole_fractions"][cid]))
            rows.append((f"x {cid}", x_dw.get(name), res["S3"]["mole_fractions"][cid]))
    print(f"\n{'quantity':<18}{'DWSIM':>12}{'reference':>12}{'rel. diff':>12}")
    for label, a, b in rows:
        rel = "" if b in (None, 0) or a is None else f"{abs(a - b) / abs(b):.2e}"
        print(f"{label:<18}{a if a is not None else float('nan'):>12.5f}"
              f"{b if b is not None else float('nan'):>12.5f}{rel:>12}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
