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

VERSION = 5

_PINCH = ("NPTEL, Process Integration (103107094), module 5, lecture 26: heat across the pinch raises the heating and the cooling by the same amount",
          "https://archive.nptel.ac.in/content/storage2/courses/103107094/module5/lecture1/lecture1.pdf")
_OWN_APPROACH = {"en": "The smallest temperature difference of 10 K, as in the exchanger network, and the shares from which the rule speaks are ours.",
                 "tr": "Eşanjör ağındaki gibi 10 K olan en küçük sıcaklık farkı ve kuralın konuştuğu oranlar bizim seçimimizdir."}

_LINNINGER = "https://my.che.utah.edu/~ring/Design%20I/Articles/distillation%20design.pdf"
_REFLUX = [("A. Linninger et al., Distillation, Senior Design CHE 396, University of Illinois at Chicago: most columns run at 1.2 to 1.5 times the minimum reflux", _LINNINGER),
           ("D. Frey, ENCH 445, lecture 7, UMBC: total cost is least near 1.25 times the minimum reflux", "https://userpages.umbc.edu/~dfrey1/ench445/ench445-lecture7.html")]
_PLAIN = {"en": "Rigorous columns with one feed and two products, whose keys have no azeotrope and whose relative volatility changes by less than half between top and bottom.",
          "tr": "Bir beslemeli, iki ürünlü, anahtar bileşenleri azeotrop yapmayan ve bağıl uçuculuğu tepe ile dip arasında yarıdan az değişen ayrıntılı kolonlar."}

_THUMB = "https://eprints2.undip.ac.id/id/eprint/1460/1/RuleofThumbsoke.pdf"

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
        "sources": _REFLUX,
        "own": None,
        "check": "solve_copy",
    },
    {
        "id": "few_stages",
        "group": "columns",
        "when": [("reflux_factor", "above", "highest_factor"), ("volatility_range", "below", "widest_range")],
        "limits": {"highest_factor": (1.5, "1"), "proposed_factor": (1.25, "1"), "widest_range": (1.5, "1")},
        "reason": {"en": "The column makes up for few stages with much reflux, and each part of the reflux is evaporated and condensed again. More stages give the same products with less heat.",
                   "tr": "Kolon az kademeyi bol geri akışla telafi ediyor; geri akışın her kısmı yeniden buharlaştırılıp yoğuşturuluyor. Daha çok kademe aynı ürünleri daha az ısıyla verir."},
        "drawback": {"en": "A taller column with more trays and more pressure drop.", "tr": "Daha çok tepsili, daha yüksek ve basınç düşümü daha büyük bir kolon."},
        "range": _PLAIN,
        "sources": _REFLUX,
        "own": {"en": "The minimum reflux is an estimate of ours from the solved column with the equations of Fenske and Gilliland. The range of volatility is our choice too.",
                "tr": "En düşük geri akış, çözülmüş kolondan Fenske ve Gilliland denklemleriyle yaptığımız bir tahmindir. Uçuculuk aralığı da bizim seçimimizdir."},
        "check": "solve_copy",
    },
    {
        "id": "feed_stage",
        "group": "columns",
        "when": [("distance", "above", "smallest_distance"), ("volatility_range", "below", "widest_range")],
        "limits": {"smallest_distance": (0.15, "1"), "widest_range": (1.5, "1")},
        "reason": {"en": "The feed enters far from the stage that has its composition. The stages between do little, and the reflux makes up for them.",
                   "tr": "Besleme, bileşimi kendisine benzeyen kademeden uzağa giriyor. Aradaki kademeler az iş yapıyor ve açığı geri akış kapatıyor."},
        "drawback": {"en": "None in a new column. An existing one needs a feed nozzle at this stage.", "tr": "Yeni kolonda yok. Var olan kolonda bu kademede bir besleme ağzı gerekir."},
        "range": _PLAIN,
        "sources": [],
        "own": {"en": "The proposed stage comes from the equation of Kirkbride (1944), which the shortcut column uses. The distance from which the rule speaks is ours.",
                "tr": "Önerilen kademe, kısa yöntem kolonunun da kullandığı Kirkbride (1944) denkleminden gelir. Kuralın konuştuğu uzaklık bizim seçimimizdir."},
        "check": "solve_copy",
    },
    {
        "id": "cold_condenser",
        "group": "columns",
        "when": [("top_temperature", "below", "least_top"), ("proposed_pressure", "below", "highest_pressure")],
        "limits": {"least_top": (323.15, "K"), "proposed_top": (328.15, "K"), "highest_pressure": (17.2e5, "Pa")},
        "reason": {"en": "The top of the column is too cold for cooling water, so it needs refrigeration. At a higher pressure the same vapour condenses with cooling water.",
                   "tr": "Kolonun tepesi soğutma suyu için fazla soğuk; soğutma makinesi gerekiyor. Daha yüksek basınçta aynı buhar soğutma suyuyla yoğuşur."},
        "drawback": {"en": "The separation gets harder, the bottom hotter and the shell thicker. The feed has to reach the new pressure; its pump or compressor is not in the calculation.",
                     "tr": "Ayırma zorlaşır, dip ısınır, gövde kalınlaşır. Besleme yeni basınca çıkarılmalıdır; bunun pompası veya kompresörü hesapta yoktur."},
        "range": {"en": "Columns with one feed and two products that stand the hotter bottom without decomposing.", "tr": "Bir beslemeli, iki ürünlü ve daha sıcak dipte bozunmayan maddelerin kolonları."},
        "sources": [("A. Linninger et al., Distillation, Senior Design CHE 396, University of Illinois at Chicago: cooling water in the condenser while the pressure stays below 250 psi, with 5 to 15 °C between them",
                     _LINNINGER)],
        "own": {"en": "Cooling water leaves at 40 °C here and 10 K are kept, as in the utility calculation; the proposal keeps 5 K more. The new pressure is estimated from the heat of condensation.",
                "tr": "Burada soğutma suyu 40 °C'de çıkar ve yardımcı akışkan hesabındaki gibi 10 K bırakılır; öneri 5 K daha bırakır. Yeni basınç yoğuşma ısısından tahmin edilir."},
        "check": "solve_copy",
    },
    {
        "id": "high_pressure",
        "group": "columns",
        "when": [("pressure_ratio", "above", "smallest_ratio")],
        "limits": {"smallest_ratio": (1.3, "1"), "proposed_top": (328.15, "K"), "atmosphere": (101325.0, "Pa")},
        "reason": {"en": "The column runs at a higher pressure than its condenser needs. At a lower pressure most mixtures separate more easily and the reboiler can use cooler steam.",
                   "tr": "Kolon, yoğuşturucusunun gerektirdiğinden yüksek basınçta çalışıyor. Daha düşük basınçta çoğu karışım daha kolay ayrılır ve kazan daha soğuk buharla çalışabilir."},
        "drawback": {"en": "The vapour takes more room, so the column gets wider. A product that goes on to a higher pressure needs a larger pump.",
                     "tr": "Buhar daha çok yer kaplar, kolon genişler. Yüksek basınca giden ürün daha büyük pompa ister."},
        "range": {"en": "Columns with one feed and two products. Never below atmospheric pressure.", "tr": "Bir beslemeli ve iki ürünlü kolonlar. Atmosfer basıncının altına inilmez."},
        "sources": [("Rules of Thumb: Summary, after S. M. Walas, Chemical Process Equipment (1988), Universitas Diponegoro: the pressure of a tower is mostly set by the temperature of the condensing medium", _THUMB)],
        "own": {"en": "The limits are ours. The new pressure is estimated from the heat of condensation and keeps the top at 55 °C, warm enough for cooling water.",
                "tr": "Sınırlar bizimdir. Yeni basınç yoğuşma ısısından tahmin edilir ve tepeyi soğutma suyuna yetecek 55 °C'de tutar."},
        "check": "solve_copy",
    },
    {
        "id": "throttled_pressure",
        "group": "pressure",
        "when": [("wasted_share", "above", "smallest_share")],
        "limits": {"smallest_share": (0.1, "1"), "kept_drop": (68950.0, "Pa")},
        "reason": {"en": "A machine raises the pressure and a valve behind it takes a part away again. The power for that part is lost.",
                   "tr": "Bir makine basıncı yükseltiyor, arkasındaki vana bir kısmını geri alıyor. O kısmın gücü boşa gidiyor."},
        "drawback": {"en": "Less room to control the flow with the valve. Less room for a later increase of the flow.", "tr": "Vanayla debiyi kontrol etmek için daha az pay kalır. Debi ileride artırılacaksa pay azalır."},
        "range": {"en": "A pump or compressor whose stream reaches the valve undivided, through heaters or exchangers without a given pressure.",
                  "tr": "Akımı bölünmeden, basıncı verilmemiş ısıtıcı veya eşanjörlerden geçerek vanaya ulaşan pompa veya kompresör."},
        "sources": [("Rules of Thumb: Summary, after S. M. Walas, Chemical Process Equipment (1988), Universitas Diponegoro: a control valve needs at least 10 psi to control well", _THUMB),
                    ("U.S. Department of Energy, Pumping Systems Tip Sheet 10: control valves that throttle much are an opportunity to save energy",
                     "https://www.energy.gov/sites/prod/files/2014/05/f16/control_valves_pumping_ts10.pdf")],
        "own": {"en": "The share from which the rule speaks is ours.", "tr": "Kuralın konuştuğu oran bizim seçimimizdir."},
        "check": "solve_copy",
    },
    {
        "id": "hot_compressor",
        "group": "pressure",
        "when": [("outlet_temperature", "above", "hottest")],
        "limits": {"hottest": (450.0, "K"), "intercooling": (323.15, "K")},
        "reason": {"en": "The gas leaves the compressor very hot, and hot gas takes more power to compress. Stages with cooling between them need less.",
                   "tr": "Gaz kompresörden çok sıcak çıkıyor; sıcak gazı sıkıştırmak daha çok güç ister. Arası soğutulan kademeler daha az güç harcar."},
        "drawback": {"en": "More machines and coolers, and cooling water. If the hot gas is wanted, for instance in front of a reactor, a heater has to replace the heat.",
                     "tr": "Daha çok makine, soğutucu ve soğutma suyu. Sıcak gaz isteniyorsa, örneğin bir reaktörün önünde, ısıyı bir ısıtıcı karşılar."},
        "range": {"en": "Compressors in one stage. A gas that condenses in the cooling between the stages stops the calculation.", "tr": "Tek kademeli kompresörler. Kademeler arasında yoğuşan gazda hesap durur."},
        "sources": [("Rules of Thumb: Summary, after S. M. Walas, Chemical Process Equipment (1988), Universitas Diponegoro: exit temperature of at most 350 to 400 °F, about the same ratio in each stage", _THUMB)],
        "own": {"en": "Cooling to 50 °C is ours: 10 K above the outlet of the cooling water.", "tr": "50 °C'ye soğutma bizim seçimimizdir: soğutma suyunun çıkışından 10 K sıcak."},
        "check": "solve_copy",
    },
    {
        "id": "valve_with_power",
        "group": "pressure",
        "when": [("power", "above", "smallest_power")],
        "limits": {"smallest_power": (2.2e5, "W"), "efficiency": (0.75, "1")},
        "reason": {"en": "A large flow of gas expands in a valve. An expander in its place could drive a machine or a generator.",
                   "tr": "Büyük bir gaz akışı vanada genişliyor. Yerine konacak bir genleştirici, bir makineyi veya jeneratörü çevirebilir."},
        "drawback": {"en": "A costly machine that needs care. The gas leaves much colder; liquid, ice or hydrate can form.", "tr": "Pahalı ve bakım isteyen bir makine. Gaz çok daha soğuk çıkar; sıvı, buz veya hidrat oluşabilir."},
        "range": {"en": "Valves with gas only. The estimate takes an ideal gas.", "tr": "Yalnız gaz geçen vanalar. Tahmin ideal gaz içindir."},
        "sources": [("Rules of Thumb: Summary, after S. M. Walas, Chemical Process Equipment (1988), Universitas Diponegoro: gas expanders may be justified at several hundred horsepower", _THUMB)],
        "own": {"en": "300 horsepower stands for several hundred. The efficiency is the default of the expander here.", "tr": "Birkaç yüz beygir yerine 300 beygir alınmıştır. Verim, buradaki genleştiricinin varsayılan değeridir."},
        "check": "solve_copy",
    },
    {
        "id": "one_utility_level",
        "group": "utilities",
        "when": [("cheaper_share", "above", "smallest_share")],
        "limits": {"smallest_share": (0.2, "1")},
        "reason": {"en": "The whole duty is given to a utility that is only needed for the last few degrees. A cheaper one could do the first part in a unit of its own.",
                   "tr": "Isı yükünün tümü, yalnız son birkaç derece için gereken bir yardımcı akışkana veriliyor. İlk kısmı ayrı bir ünitede daha ucuz biri yapabilir."},
        "drawback": {"en": "One more exchanger and a connection to a second utility.", "tr": "Bir eşanjör daha ve ikinci bir yardımcı akışkan bağlantısı."},
        "range": {"en": "Heaters and coolers with a given outlet temperature or vapour fraction. The estimate takes the heat capacity as constant.",
                  "tr": "Çıkış sıcaklığı veya buhar kesri verilmiş ısıtıcı ve soğutucular. Tahminde ısı kapasitesi sabit alınır."},
        "sources": [],
        "own": {"en": "The rule is ours. Levels, prices and the 10 K between utility and stream are those of the utility calculation.",
                "tr": "Kural bizimdir. Seviyeler, fiyatlar ve akışkanla akım arasındaki 10 K yardımcı akışkan hesabınınkidir."},
        "check": "solve_copy",
    },
    {
        "id": "heated_then_cooled",
        "group": "utilities",
        "when": [("wasted_share", "above", "smallest_share")],
        "limits": {"smallest_share": (0.01, "1")},
        "reason": {"en": "A stream is heated and cooled again right behind it, or the other way round. The second unit gives the same state without the first.",
                   "tr": "Bir akım ısıtılıp hemen ardından soğutuluyor ya da tersi. İkinci ünite, birincisi olmadan da aynı durumu verir."},
        "drawback": {"en": "Heating and cooling can have a purpose that the calculation does not see, such as melting crystals, killing germs or the start-up.",
                     "tr": "Isıtıp soğutmanın hesabın göremediği bir amacı olabilir: kristalleri eritmek, mikropları öldürmek veya devreye alma gibi."},
        "range": {"en": "Two heaters directly one after the other, the second with a given outlet temperature or vapour fraction.",
                  "tr": "Art arda iki ısıtıcı; ikincisinin çıkış sıcaklığı veya buhar kesri verilmiş olmalı."},
        "sources": [],
        "own": {"en": "The rule is ours. It follows from the energy balance.", "tr": "Kural bizimdir. Enerji denkliğinden çıkar."},
        "check": "solve_copy",
    },
    {
        "id": "no_effect",
        "group": "utilities",
        "when": [("temperature_change", "below", "temperature"), ("pressure_change", "below", "pressure"), ("content_change", "below", "content")],
        "limits": {"temperature": (0.01, "K"), "pressure": (1e-4, "1"), "content": (1e-5, "1")},
        "reason": {"en": "The stream leaves this unit as it came in. The flowsheet gives the same results without it.", "tr": "Akım bu üniteden girdiği gibi çıkıyor. Akış şeması onsuz da aynı sonucu verir."},
        "drawback": {"en": "The unit may be there for the start-up, for control or for another operating case. The calculation cannot see that; you can.",
                     "tr": "Ünite devreye alma, kontrol veya başka bir çalışma durumu için konmuş olabilir. Hesap bunu göremez, siz görebilirsiniz."},
        "range": {"en": "Units with one stream in and one out.", "tr": "Bir girişli ve bir çıkışlı üniteler."},
        "sources": [],
        "own": {"en": "The rule is ours.", "tr": "Kural bizimdir."},
        "check": "solve_copy",
    },
]
