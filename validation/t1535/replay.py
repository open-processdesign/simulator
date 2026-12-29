"""D986 HDA topology, converged balances and Douglas's sharp hand balance."""

import json
from copy import deepcopy
from math import fsum
from pathlib import Path

from opd_engine.adapters.reference import ReferenceAdapter
from opd_engine.design.changes import same_structure
from opd_engine.runtime import recycle_candidates

ROOT = Path(__file__).resolve().parents[2]
ATOMS = {"hydrogen": (0, 2), "methane": (1, 4), "benzene": (6, 6),
         "toluene": (7, 8), "biphenyl": (12, 10)}
CLOSURE = 1e-5
TABLE_LIMIT = 0.15
TABLE_TOLUENE = 273.4
TABLE_OUTLETS = {"hydrogen": 198.7, "methane": 298.0, "benzene": 265.0,
                 "toluene": 0.0, "biphenyl": 4.2}


def hda_request():
    case = json.loads((ROOT / "examples" / "hda-chemcad-validation.opd.json").read_text(encoding="utf-8"))
    units = {unit["id"]: unit for unit in case["units"]}
    states = {s["id"]: s["state"] for s in case["streams"] if "state" in s}
    components = list(ATOMS)
    by_id = {c["id"]: c for c in case["components"]}
    reactions = deepcopy(units["R-6"]["options"]["reactions"])
    reactions[1]["reversible"] = True
    return {
        "components": [by_id[c] for c in components],
        "roles": {c: {"role": role, "light": index < 2, "valuable": value}
                  for index, (c, role, value) in enumerate(zip(
                      components, ("reactant", "byproduct", "product", "reactant", "byproduct"),
                      (True, False, True, True, False)))},
        "thermo": case["thermo"],
        "gas_feed": states["S1"],
        "liquid_feed": states["S3"],
        "reactions": reactions,
        "reactor_temperature": units["R-6"]["specs"]["temperature"]["value"],
        "reactor_pressure": units["K-11"]["specs"]["pressure"]["value"],
        "separator_temperature": units["F-9"]["specs"]["temperature"]["value"],
        "separator_pressure": units["E-8"]["specs"]["pressure"]["value"],
        "purge_fraction": units["S-12"]["specs"]["split_out2"]["value"],
        "compressor_efficiency": units["K-11"]["specs"]["efficiency"]["value"],
        "pump_efficiency": units["P-17"]["specs"]["efficiency"]["value"],
    }


def hand_request():
    request = hda_request()
    request["phase_split"] = "sharp"
    request["reactions"][1]["conversion"] = 1 - 0.9694
    request["gas_feed"]["molar_flow"]["value"] = (467.9 + 24.6) / TABLE_TOLUENE
    request["gas_feed"]["mole_fractions"] = {
        "hydrogen": 467.9 / (467.9 + 24.6), "methane": 24.6 / (467.9 + 24.6)}
    request["liquid_feed"]["molar_flow"]["value"] = 1.0
    request["purge_fraction"] = 298.0 / (298.0 + 2025.0)
    return request


def known_hda(request):
    """Fig. 12.2-5 with the repository pressure restoration convention.

    Represent towers and their letdown drums at the level of the three
    separation blocks. Use explicit inlet and effluent thermal conditioning.
    """
    types = {
        "H2": "feed", "TOL": "feed", "K0": "compressor", "P0": "pump",
        "ADD": "mixer", "H": "heater", "R": "conversion_reactor", "E": "heater",
        "FLASH": "flash", "SPLIT": "splitter", "K": "compressor",
        "T1": "component_splitter", "T2": "component_splitter", "T3": "component_splitter",
        "P": "pump", "PURGE": "product", "LIGHT": "product", "BZ": "product", "DP": "product",
    }
    lines = [
        ("H2", "out", "K0", "in"), ("TOL", "out", "P0", "in"),
        ("K0", "out", "ADD", "in1"), ("P0", "out", "ADD", "in2"),
        ("K", "out", "ADD", "in3"), ("P", "out", "ADD", "in4"),
        ("ADD", "out", "H", "in"), ("H", "out", "R", "in"), ("R", "out", "E", "in"),
        ("E", "out", "FLASH", "in"), ("FLASH", "vapor", "SPLIT", "in"),
        ("SPLIT", "out1", "PURGE", "in"), ("SPLIT", "out2", "K", "in"),
        ("FLASH", "liquid", "T1", "in"), ("T1", "top", "LIGHT", "in"),
        ("T1", "bottom", "T2", "in"), ("T2", "top", "BZ", "in"),
        ("T2", "bottom", "T3", "in"), ("T3", "top", "P", "in"), ("T3", "bottom", "DP", "in"),
    ]
    return {"format": "opd-flowsheet", "version": "0.1", "name": "Douglas Fig. 12.2-5",
            "thermo": request["thermo"], "components": request["components"],
            "units": [{"id": uid, "type": kind} for uid, kind in types.items()],
            "streams": [{"id": f"S{index}", "from": {"unit": a, "port": ap},
                         "to": {"unit": b, "port": bp}} for index, (a, ap, b, bp) in enumerate(lines)]}


def solve(request, document):
    result = ReferenceAdapter().simulate(document)
    assert result.converged, [str(i) for i in result.issues]
    recycle = next(issue.params for issue in result.issues if issue.code == "recycle_converged")
    calculated = result.document["results"]
    states = calculated["streams"]
    reactor = calculated["units"]["Reactor"]
    kinds = {u["id"]: u["type"] for u in document["units"]}
    inputs = [states[s["id"]] for s in document["streams"] if kinds[s["from"]["unit"]] == "feed"]
    outputs = [states[s["id"]] for s in document["streams"] if kinds[s["to"]["unit"]] == "product"]

    def rates(streams):
        return {c: fsum(s["molar_flow"]["value"] * s["mole_fractions"].get(c, 0) for s in streams)
                for c in ATOMS}

    entering, leaving = rates(inputs), rates(outputs)
    total = fsum(entering.values())
    delta = {c: 0.0 for c in ATOMS}
    reactor_feed = rates([states["Preheater-out"]])
    for index, reaction in enumerate(request["reactions"], start=1):
        extent = reactor[f"extent_{index}"]["value"]
        key = reaction["key"]
        actual = -extent * reaction["stoichiometry"][key] / (reactor_feed[key] + delta[key])
        assert abs(actual - reaction["conversion"]) <= 1e-9
        for c, coefficient in reaction["stoichiometry"].items():
            delta[c] += extent * coefficient
    residuals = {c: leaving[c] - entering[c] - delta[c] for c in ATOMS}
    assert max(map(abs, residuals.values())) <= CLOSURE * total
    assert abs(fsum(residuals.values())) <= CLOSURE * total
    atoms = [fsum((leaving[c] - entering[c]) * counts[k] for c, counts in ATOMS.items())
             / fsum(entering[c] * counts[k] for c, counts in ATOMS.items()) for k in (0, 1)]
    assert max(map(abs, atoms)) <= CLOSURE
    mass_in, mass_out = (fsum(s["mass_flow"]["value"] for s in side) for side in (inputs, outputs))
    mass = (mass_out - mass_in) / mass_in
    assert abs(mass) <= CLOSURE
    assert all(states[f"{uid}-out"]["molar_flow"]["value"] > 0 for uid in ("GasReturn", "LiquidReturn"))
    if request.get("phase_split", "flash") == "flash":
        assert all(states[f"PhaseSplit-{port}"]["molar_flow"]["value"] > 0 for port in ("vapor", "liquid"))
    outlet_rates = {s["to"]["unit"]: rates([states[s["id"]]]) for s in document["streams"]
                    if kinds[s["to"]["unit"]] == "product"}
    return {
        "iterations": recycle["iterations"], "feed_mol_s": total, "product_mol_s": fsum(leaving.values()),
        "net_reaction_mol_s": fsum(delta.values()), "component_residuals_mol_s": residuals,
        "carbon_hydrogen_relative_residuals": atoms, "mass_relative_residual": mass,
        "mass_feed_kg_s": mass_in, "mass_product_kg_s": mass_out, "outlets_mol_s": leaving,
        "product_streams_mol_s": outlet_rates,
        "recirculation_mol_s": {uid: states[f"{uid}-out"]["molar_flow"]["value"]
                                for uid in ("GasReturn", "LiquidReturn")},
    }


def sharp_comparison(result):
    outlets = result["product_streams_mol_s"]
    routed = {
        "hydrogen": outlets["Purge"]["hydrogen"],
        "methane": outlets["Purge"]["methane"],
        "benzene": outlets["PrimaryProduct"]["benzene"],
        "toluene": result["outlets_mol_s"]["toluene"],
        "biphenyl": outlets["Byproduct"]["biphenyl"],
    }
    differences = {c: routed[c] * TABLE_TOLUENE - table
                   for c, table in TABLE_OUTLETS.items()}
    assert max(map(abs, differences.values())) <= TABLE_LIMIT, differences
    assert abs(result["product_mol_s"] * TABLE_TOLUENE - fsum(TABLE_OUTLETS.values())) <= TABLE_LIMIT
    return differences


def main():
    physical, sharp = hda_request(), hand_request()
    candidates = recycle_candidates(physical)
    assert candidates["ok"], candidates["issues"]
    reference = known_hda(physical)
    matching = [c for c in candidates["candidates"] if same_structure(c["document"], reference)]
    assert [c["id"] for c in matching] == ["direct"]
    physical_result = solve(physical, matching[0]["document"])
    sharp_candidates = recycle_candidates(sharp)
    assert sharp_candidates["ok"], sharp_candidates["issues"]
    sharp_result = solve(sharp, sharp_candidates["candidates"][0]["document"])
    print(json.dumps({"matching_candidate": matching[0]["id"], "physical": physical_result,
                      "sharp": sharp_result, "table_flow_differences": sharp_comparison(sharp_result)}, indent=2))


if __name__ == "__main__":
    main()
