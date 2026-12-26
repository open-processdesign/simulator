"""Do results change when CoolProp is only installed? Solves the examples; run it in both environments and compare (T1325).

    python trials/coolprop/installed.py > a.json      # the other environment: > b.json, then: python trials/coolprop/installed.py a.json b.json
"""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))


def numbers(value, path=""):
    if isinstance(value, dict):
        for k, v in value.items():
            if k != "timestamp":
                yield from numbers(v, f"{path}/{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from numbers(v, f"{path}/{i}")
    elif isinstance(value, float):
        yield path, value


if len(sys.argv) == 3:
    a, b = (json.loads(Path(f).read_text()) for f in sys.argv[1:])
    print("seconds:", a.pop("seconds"), b.pop("seconds"))
    for name in a:
        x, y = dict(a[name]), dict(b[name])
        moved = sorted(((abs(y.get(k, 0) - v) / max(abs(v), 1e-9), k) for k, v in x.items() if abs(y.get(k, 0) - v) > 1e-7 * abs(v) + 1e-9), reverse=True)
        print(f"{name}: {len(moved)} of {len(x)} numbers differ", *[f"{k} {100 * d:.3g} %" for d, k in moved[:2]])
else:
    from opd_engine.runtime import simulate

    out, start = {}, time.perf_counter()
    for f in sorted((ROOT / "examples").glob("*.opd.json")):
        out[f.name] = list(numbers(simulate(json.loads(f.read_text()))["document"]["results"]))
    print(json.dumps({**out, "seconds": round(time.perf_counter() - start, 1)}))
