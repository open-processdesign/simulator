"""Opening files of earlier format versions (T1029, docs/FILE_FORMAT.md).

A step turns a document of one version into the next one. There is none yet: every file so far has version 0.1.
The web app has the same list in `web/src/opd/upgrade.ts`; a new step goes into both.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

FORMAT_VERSION = "0.1"

#: version of a file -> (next version, change). The change gets a shallow copy and returns the new document.
STEPS: dict[str, tuple[str, Callable[[dict[str, Any]], dict[str, Any]]]] = {}


def upgrade(data: dict[str, Any]) -> dict[str, Any]:
    """The document in the present version. A version without a step is returned as it is; validation then refuses it."""
    while (step := STEPS.get(data.get("version", FORMAT_VERSION))) is not None:
        version, change = step
        data = {**change(dict(data)), "version": version}
    return data
