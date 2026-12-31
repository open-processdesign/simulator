"""Keep the README counts aligned with the catalogs used by the web app."""

import json
import re
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"


def example_count():
    # The gallery uses this top-level glob in web/src/examples.ts.
    return sum(1 for _ in (ROOT / "examples").glob("*.opd.json"))


def language_count():
    # Count the exported app menu entries, including both project languages.
    catalog = (ROOT / "web/src/i18n/languages.ts").read_text(encoding="utf-8")
    declaration = re.search(r"export const LANGUAGES = (\[[^\]]*\])", catalog)
    assert declaration, "Could not find the app's LANGUAGES list"
    return len(json.loads(declaration[1]))


@pytest.mark.parametrize(("label", "count"), [
    ("examples", example_count),
    ("languages", language_count),
])
def test_readme_count(label, count):
    readme = README.read_text(encoding="utf-8")
    claimed = re.findall(rf"\b(\d+) {label}\b", readme)
    assert claimed == [str(count())], f"Update the README {label} count"
