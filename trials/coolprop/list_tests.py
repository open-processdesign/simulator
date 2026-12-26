"""Which tests take their expected values from the equations CoolProp has (T1325)? Follows the names of the constants through the test files.

    python trials/coolprop/list_tests.py            # Markdown; counts the collected cases with pytest
"""

import ast
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "engine" / "tests"
# Constants whose numbers were read from CoolProp 8.1 (the files say so), and tests with such numbers in their own text.
COOLPROP = {
    "test_near_critical.py": {"REFERENCE"},
    "test_val_equations.py": {"PURE", "GAS", "test_dense_hydrogen_with_srk"},
    "test_val_method_ranges.py": {"BOILING", "DENSE", "CUT_PRESSURES", "test_raoult_at_both_ends_of_the_boiling_range", "test_slope_of_the_vapour_pressure"},
    "test_val_phase_cases.py": {"LETDOWN", "BOILING_TOGETHER"},
    "test_val_properties.py": {"REFERENCE"},
}
# Takes only the starting point of a search from the table.
STATE_ONLY = {"test_api_srk_would_give_nearly_the_numbers_of_srk"}


def users(path, seeds):
    """Names of the test functions of a file that use one of `seeds`, directly, through another constant or function, or in a decorator."""
    found, tree = set(seeds), ast.parse(path.read_text())
    while True:
        size = len(found)
        for node in tree.body:
            names = [node.name] if isinstance(node, ast.FunctionDef) else [t.id for t in getattr(node, "targets", []) if isinstance(t, ast.Name)]
            if names and any(isinstance(n, ast.Name) and n.id in found for n in ast.walk(node) if not (isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))):
                found.update(names)
        if len(found) == size:
            return [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_") and n.name in found - STATE_ONLY]


def main():
    files = {name: users(TESTS / name, seeds) for name, seeds in COOLPROP.items()}
    listing = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", *(f"tests/{f}" for f in files)],
                             cwd=TESTS.parent, capture_output=True, text=True, check=True).stdout
    cases = Counter(m.groups() for m in re.finditer(r"([\w]+\.py)::(\w+)", listing))
    print("| File | Test | Cases |\n|---|---|---|")
    for name, tests in files.items():
        for test in tests:
            print(f"| `{name}` | `{test}` | {cases[name, test]} |")
    print(f"\n{sum(map(len, files.values()))} tests, {sum(cases[n, t] for n, ts in files.items() for t in ts)} cases")


if __name__ == "__main__":
    main()
