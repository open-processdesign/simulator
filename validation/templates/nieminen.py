"""T1530 alternate-method unit cases, from the Nieminen S1/S2 audit and D965."""

from math import isfinite

from chemicals.identifiers import MW

from opd_engine.kinetics_library import kinetics_library
from opd_engine.runtime import simulate

CAS = {
    "co2": "124-38-9",
    "co": "630-08-0",
    "methanol": "67-56-1",
    "h2": "1333-74-0",
    "h2o": "7732-18-5",
    "sec-butanol": "78-92-2",
}
PRESETS = ("methanol_from_carbon_dioxide_mignard", "reverse_water_gas_shift_mignard")


def quantity(value, unit):
    return {"value": value, "unit": unit}


def document(name, package, unit, feed_id, feed_kg_h, temperature, pressure, outlets, *, cas=CAS):
    # Use component kg/h directly. Independently rounded molar rows do not set the feed.
    rates = {key: mass / (3.6 * MW(cas[key])) for key, mass in feed_kg_h.items()}
    flow = sum(rates.values())
    return {
        "format": "opd-flowsheet",
        "version": "0.1",
        "name": name,
        "components": [{"id": key, "name": key, "cas": cas[key]} for key in rates],
        "thermo": {"package": package},
        "units": [
            {"id": "feed", "type": "feed"},
            unit,
            *({"id": f"product-{stream}", "type": "product"} for stream in outlets),
        ],
        "streams": [
            {
                "id": feed_id,
                "from": {"unit": "feed", "port": "out"},
                "to": {"unit": unit["id"], "port": "in"},
                "state": {
                    "temperature": quantity(temperature, "K"),
                    "pressure": quantity(pressure, "Pa"),
                    "molar_flow": quantity(flow, "mol/s"),
                    "mole_fractions": {key: rate / flow for key, rate in rates.items()},
                },
            },
            *(
                {
                    "id": stream,
                    "from": {"unit": unit["id"], "port": port},
                    "to": {"unit": f"product-{stream}", "port": "in"},
                }
                for stream, port in outlets.items()
            ),
        ],
    }


def gas_reactor():
    feed = {"co2": 16095, "co": 2751, "methanol": 214, "h2": 3529, "h2o": 25}
    library = kinetics_library({
        "phase": "gas", "catalyst": "Cu/ZnO/Al2O3", "component_ids": {CAS[key]: key for key in feed},
    })
    presets = {record["id"]: record["reaction"] for record in library["records"] if record["id"] in PRESETS}
    unit = {
        "id": "RPLUG",
        "type": "packed_bed_reactor",
        "specs": {
            "bed_length": quantity(2, "m"),
            "bed_diameter": quantity(0.05, "m"),
            "tubes": quantity(1000, "1"),
            "particle_diameter": quantity(0.0055, "m"),
            "voidage": quantity(0.4, "1"),
            # The adapter takes kg catalyst per m3 of bed, not per m3 of particles.
            "catalyst_density": quantity(1775 * (1 - 0.4), "kg/m3"),
        },
        "options": {"phase": "gas", "reactions": [presets[key] for key in PRESETS]},
    }
    return document("Nieminen S1 RPLUG (alternate SRK)", "SRK", unit, "S12", feed, 488.15, 5e6, {"S13": "out"})


def flash3():
    feed = {"co2": 355, "co": 0, "methanol": 2557, "h2": 34, "h2o": 0, "sec-butanol": 0}
    unit = {
        "id": "FLASH3",
        "type": "flash",
        "specs": {"temperature": quantity(308.15, "K"), "pressure": quantity(1e5, "Pa")},
    }
    return document("Nieminen S2 FLASH3 (alternate PR)", "PR", unit, "S31", feed, 308.15, 1e5,
                    {"S32": "liquid", "S33": "vapor"})


def solve(doc):
    answer = simulate(doc)
    if not answer["converged"]:
        raise ValueError(f"{doc['name']}: {answer['issues']}")
    return answer["document"]["results"]


def check(label, path, unit, reference, value, limit):
    deviation = value - reference
    return {
        "label": {"en": label}, "path": path, "unit": unit, "reference": reference, "value": value,
        "deviation": deviation, "absolute": True, "tolerance": limit,
        "status": "pass" if isfinite(value) and abs(deviation) <= limit else "gap",
    }


def mass_rows(results, stream, total, components):
    state = results["streams"][stream]
    kg_h = state["mass_flow"]["value"] * 3600
    path = f"streams.{stream}.mass_flow"
    yield check(f"{stream} total mass rate", path, "kg/h", total, kg_h, 0.02 * total + 0.5)
    for key, reference in components.items():
        value = kg_h * state["mass_fractions"][key]
        yield check(f"{stream} {key} mass rate", f"{path}.{key}", "kg/h", reference, value, 0.02 * reference + 0.5)


def rows():
    case = "nieminen-s1-rplug-alternate-srk"
    result = solve(gas_reactor())
    for row in mass_rows(result, "S13", 22614, {"co2": 12773, "co": 2834, "methanol": 2538, "h2": 3085, "h2o": 1384}):
        yield case, row
    yield case, check("S13 outlet temperature", "streams.S13.temperature", "degC", 274.4,
                      result["streams"]["S13"]["temperature"]["value"] - 273.15, 1.05)

    case = "nieminen-s2-flash3-alternate-pr"
    result = solve(flash3())
    for row in mass_rows(result, "S32", 2329, {"co2": 18, "co": 0, "methanol": 2311, "h2": 0, "h2o": 0, "sec-butanol": 0}):
        yield case, row
    # S2 and S6 disagree on the vapour's methanol mass rate.
    for row in mass_rows(result, "S33", 616, {"co2": 337, "co": 0, "h2": 34, "h2o": 0, "sec-butanol": 0}):
        yield case, row
    yield case, check("FLASH3 molar vapour split", "units.FLASH3.vapor_fraction", "1", 0.3,
                      result["units"]["FLASH3"]["vapor_fraction"]["value"], 0.07)
    yield case, check("S32 methanol purity", "streams.S32.mass_fractions.methanol", "%", 99.2,
                      100 * result["streams"]["S32"]["mass_fractions"]["methanol"], 0.55)
