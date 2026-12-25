"""Salts, acids and bases for the component search of the web app (T359).

`build_component_index.py` lists what has the data of a fluid (critical point, boiling point, vapour pressure). Salts have none of that; they work with the method
for salt solutions only (`opd_engine/adapters/salt_components.py`), so they stand in a list of their own.

    python engine/scripts/build_salt_components.py

Output: web/src/data/salts.json — {"components": [{"cas", "name", "formula", "mw" [g/mol], "synonyms"}], "method": [CAS numbers that the method takes]}.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
from opd_engine.adapters.salt_components import COMPONENTS  # noqa: E402

DATA = ROOT / "web" / "src" / "data"
SYNONYMS = {
    "NaCl": ["table salt", "halite", "rock salt"], "KCl": ["sylvite", "potash", "muriate of potash"], "CaCO3": ["limestone", "calcite", "chalk"], "BaSO4": ["barite", "barium sulphate"],
    "Ca(OH)2": ["slaked lime", "hydrated lime", "lime water"], "Mg(OH)2": ["brucite", "milk of magnesia"], "CaSO4": ["anhydrite", "calcium sulphate"],
    "CaSO4:2H2O": ["gypsum", "calcium sulphate dihydrate"], "NH4Cl": ["sal ammoniac"], "NaNO3": ["chile saltpetre", "soda nitre"], "KNO3": ["saltpetre", "saltpeter", "nitre"],
    "Na2SO4": ["thenardite", "sodium sulphate", "salt cake"], "Na2SO4:10H2O": ["glauber's salt", "glaubers salt", "mirabilite"], "K2SO4": ["potassium sulphate", "sulfate of potash"],
    "(NH4)2SO4": ["ammonium sulphate"], "MgSO4": ["magnesium sulphate"], "MgSO4:H2O": ["kieserite"], "MgSO4:7H2O": ["epsom salt", "epsomite"], "MgSO4:6H2O": ["hexahydrite"],
    "Na2CO3": ["soda ash", "washing soda"], "Na2CO3:10H2O": ["natron", "washing soda crystals"], "Na2CO3:H2O": ["thermonatrite"], "K2CO3": ["pearl ash"],
    "NaHCO3": ["baking soda", "sodium hydrogen carbonate"], "KHCO3": ["potassium hydrogen carbonate"], "MgCl2:6H2O": ["bischofite"], "Ca(NO3)2:4H2O": ["norwegian saltpetre"],
    "NaK3(SO4)2": ["glaserite", "aphthitalite", "potassium sodium sulphate"], "Na2Mg(SO4)2:4H2O": ["astrakanite", "bloedite", "blödite"], "K2Mg(SO4)2:6H2O": ["schoenite", "picromerite"],
    "K2Mg(SO4)2:4H2O": ["leonite"], "KMgCl3:6H2O": ["carnallite"], "KMgClSO4:3H2O": ["kainite"], "K2Ca(SO4)2:H2O": ["syngenite"], "Na2Ca(SO4)2": ["glauberite"],
    "Na3H(CO3)2:2H2O": ["trona", "sesquicarbonate"],
    "HCl": ["hydrogen chloride", "muriatic acid"], "HNO3": ["aqua fortis"], "H2SO4": ["sulphuric acid", "oil of vitriol"], "NaOH": ["caustic soda", "lye"], "KOH": ["caustic potash"],
}


def main() -> int:
    listed = {row["cas"] for row in json.loads((DATA / "components.json").read_text(encoding="utf-8"))["components"]}
    rows = [{"cas": cas, "name": part.name, "formula": part.formula, "mw": round(part.mw * 1000, 3), "synonyms": SYNONYMS.get(part.formula, [])}
            for cas, part in COMPONENTS.items() if cas not in listed]
    out = {"components": rows, "method": list(COMPONENTS)}
    (DATA / "salts.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(rows)} salts, acids and bases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
