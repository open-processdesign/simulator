"""What the start of the engine loads: in the browser every module costs time (T1306)."""

import json
import subprocess
import sys
from pathlib import Path

EXAMPLE = Path(__file__).parents[2] / "examples" / "flash-drum.opd.json"

CODE = """
import json, sys
from opd_engine import runtime
import opd_engine.adapters.reference
result = runtime.simulate_json(open(sys.argv[1]).read())
print(json.dumps([json.loads(result)["converged"], sorted(m for m in sys.modules if m.split(".")[0] == "scipy")]))
"""


def test_the_start_and_a_flash_do_not_load_scipy():
    # `from scipy.optimize import …` at the top of a module that the adapter imports takes the browser about 2 s: import it in the function.
    out = subprocess.run([sys.executable, "-c", CODE, str(EXAMPLE)], capture_output=True, text=True, check=True).stdout
    assert json.loads(out.splitlines()[-1]) == [True, []]
