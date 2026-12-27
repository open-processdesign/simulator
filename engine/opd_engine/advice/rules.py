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

VERSION = 2

_PINCH = ("NPTEL, Process Integration (103107094), module 5, lecture 26: heat across the pinch raises the heating and the cooling by the same amount",
          "https://archive.nptel.ac.in/content/storage2/courses/103107094/module5/lecture1/lecture1.pdf")
_OWN_APPROACH = {"en": "The smallest temperature difference of 10 K, as in the exchanger network, and the shares from which the rule speaks are ours.",
                 "tr": "Eşanjör ağındaki gibi 10 K olan en küçük sıcaklık farkı ve kuralın konuştuğu oranlar bizim seçimimizdir."}

RULES: list[dict[str, Any]] = [
    {
        "id": "cooler_and_heater",
        "group": "heat",
        "when": [("recoverable_share", "above", "smallest_share"), ("avoidable_share", "above", "smallest_avoidable")],
        "limits": {"approach": (10.0, "K"), "smallest_share": (0.1, "1"), "smallest_avoidable": (0.05, "1")},
        "reason": {"en": "One stream is cooled with a utility while a colder one is heated with another. The pinch analysis shows that the plant uses more heating than it has to.",
                   "tr": "Bir akım yardımcı akışkanla soğutulurken daha soğuk bir akım başka biriyle ısıtılıyor. Pinch analizi, tesisin gerekenden çok ısı kullandığını gösteriyor."},
        "drawback": {"en": "One more exchanger with its pressure drop, which is not in the calculation. The two parts of the plant can no longer run without each other. A heater for the start-up stays necessary and is not in the cost.",
                     "tr": "Basınç düşümü hesaba katılmamış bir eşanjör daha. Tesisin iki bölümü artık birbirinden bağımsız çalışamaz. Devreye alma için bir ısıtıcı yine gerekir ve maliyete katılmamıştır."},
        "range": {"en": "Heaters, fired heaters and air coolers with a given outlet state, not a given duty.", "tr": "Isı yükü değil çıkış durumu verilmiş ısıtıcılar, fırınlar ve hava soğutucular."},
        "sources": [_PINCH],
        "own": _OWN_APPROACH,
        "check": "solve_copy",
    },
    {
        "id": "hot_product",
        "group": "heat",
        "when": [("recoverable_share", "above", "smallest_share")],
        "limits": {"approach": (10.0, "K"), "smallest_share": (0.1, "1")},
        "reason": {"en": "A stream leaves the plant hot while a colder one is heated with a utility. Its heat is lost.",
                   "tr": "Bir akım tesisten sıcak çıkarken daha soğuk bir akım yardımcı akışkanla ısıtılıyor. Isısı kayboluyor."},
        "drawback": {"en": "One more exchanger with its pressure drop, which is not in the calculation. The product leaves colder; do not use this where it has to stay hot, for instance on its way to another plant.",
                     "tr": "Basınç düşümü hesaba katılmamış bir eşanjör daha. Ürün daha soğuk çıkar; başka bir tesise giderken olduğu gibi sıcak kalması gerekiyorsa kullanmayın."},
        "range": {"en": "Heaters and fired heaters with a given outlet state. The heat capacity of the hot stream is taken as constant for the estimate.",
                  "tr": "Çıkış durumu verilmiş ısıtıcılar ve fırınlar. Tahminde sıcak akımın ısı kapasitesi sabit alınır."},
        "sources": [],
        "own": {"en": "The rule is ours. The smallest temperature difference of 10 K is that of the exchanger network.", "tr": "Kural bizimdir. 10 K olan en küçük sıcaklık farkı eşanjör ağınınkidir."},
        "check": "solve_copy",
    },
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
