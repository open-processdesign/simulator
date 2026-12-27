"""Property methods: what each can do, which fit a mixture, and how their answers differ (T1412 to T1422).

`methods.json` is the only place where the abilities and limits of the methods are written. The engine reads it here, the
site reads the same file (`web/src/thermo/methods.ts`). It holds, in SI units:

- `sources`: the publications, and what this project found itself, by key.
- `families`: the light gases and metals by which components are classed. Water, hydrocarbons and salts follow from the
  formula; `associating` is a component that forms hydrogen bonds with itself, `polar` everything else that is neither a
  hydrocarbon nor a light gas, and `acid` a carboxylic acid.
- `methods`, in the order in which the site offers them:
  - `kind`, `vapour` (`ideal_gas` or `equation`), `liquids` (how many liquid phases it can describe here);
  - `needs`: data of every component without which it cannot be used;
  - `pairs`: names of its binary parameters and what a missing one does: `zero`, `ideal` (the pair counts as ideal),
    `part_of_method` or `not_used`;
  - `range`: temperature and highest pressure stated by the source; null where no source with a range could be opened;
  - `limits`: `cannot` is something the method is unable to describe, `approximate` something it describes poorly. A limit
    holds for `families` or `components` (CAS) if it names them, else for every mixture.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


@lru_cache(maxsize=1)
def catalogue() -> dict[str, Any]:
    """The whole file; `methods` by id."""
    data = json.loads(Path(__file__).with_name("methods.json").read_text(encoding="utf-8"))
    return {**data, "methods": {row["id"]: row for row in data["methods"]}}
