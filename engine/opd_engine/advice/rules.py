"""The register of rules (T1423, D907). Only data: what a rule says, when it speaks, where it comes from and what checks it.

    id          name of the rule and of its finder in `find.py`, which gives the values that the condition uses
    group       "heat" | "columns" | "pressure" | "utilities" | "recycles"
    when        [value, "above" | "below", limit]; the rule speaks when all of them hold
    limits      {name: (number, SI unit)}; every number that decides something or is proposed stands here and nowhere else
    reason      what is wrong and why it costs something
    drawback    what the change costs in return
    range       where the rule can be used
    sources     [(text, url)]; what is taken from there stands in the text. Without a source the rule is our own heuristic and `own` says so
    own         {"en", "tr"} | None: what of the rule is ours
    check       the calculation that decides, a name in `check.CHECKS`

Raise VERSION with every change of a condition, a limit or a proposal, so that two answers can be told apart.
"""

from __future__ import annotations

from typing import Any

VERSION = 1

RULES: list[dict[str, Any]] = [
    {
        "id": "reflux_high",
        "group": "columns",
        "when": [("reflux_factor", "above", "highest_factor")],
        "limits": {"highest_factor": (1.5, "1"), "proposed_factor": (1.25, "1")},
        "reason": {"en": "The reflux is far above the minimum. Each part of the reflux is evaporated in the reboiler and condensed at the top again.",
                   "tr": "Geri akış en düşük değerin çok üstünde. Geri akışın her kısmı kazanda buharlaştırılıp tepede yeniden yoğuşturulur."},
        "drawback": {"en": "The column needs more stages.", "tr": "Kolon daha çok kademe ister."},
        "range": {"en": "Shortcut columns, where the minimum reflux is calculated and the stages follow from the reflux.",
                  "tr": "En düşük geri akışın hesaplandığı ve kademe sayısının geri akıştan çıktığı kısa yöntem kolonları."},
        "sources": [("A. Linninger et al., Distillation, Senior Design CHE 396, University of Illinois at Chicago: most columns run at 1.2 to 1.5 times the minimum reflux",
                     "https://my.che.utah.edu/~ring/Design%20I/Articles/distillation%20design.pdf"),
                    ("D. Frey, ENCH 445, lecture 7, UMBC: total cost is least near 1.25 times the minimum reflux", "https://userpages.umbc.edu/~dfrey1/ench445/ench445-lecture7.html")],
        "own": None,
        "check": "solve_copy",
    },
]
