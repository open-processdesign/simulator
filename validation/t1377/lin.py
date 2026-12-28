"""Replay Lin EPB pairs under D970. Run from the root with PYTHONPATH=engine."""
import argparse
import csv
import json
import sys
from decimal import Decimal
from math import isfinite
from pathlib import Path
from time import perf_counter

from scipy.optimize import root_scalar

from opd_engine.runtime import simulate

HERE = Path(__file__).resolve().parent
COMPONENTS = ("ethanol", "propanol", "butanol")
FEEDS = {"118": (.1, .1, .8), "811": (.8, .1, .1)}
ORDERS = ("direct", "indirect")
TARGET = .990001
DROP = .0068 * 101325
# Lin et al., doi 10.1021/acs.iecr.0c01741, supplement EPB Results rows 10, 20.
FIELDS = "N FS P D B reflux boilup CT RT QC QR diameter capital operating"
SOURCE = {
    ("118", "direct"): ("1643919.51302951",
        "54 15 1 30.1638837 269.836116 4.71972515 .659637519 78.4281231 123.285695 -1876.76985648889 2098.0028894 1.14026979 632123.894856357 489220.963451397",
        "43 19 1 27.5510159 242.2851 8.60425808 1.06550533 97.1386408 124.710522 -3053.26851431111 3035.00816688889 1.41424084 698477.494689281 711164.753062897"),
    ("118", "indirect"): ("1362243.08688376",
        "40 18 1 57.7149041 242.285096 4.12395069 1.19421972 85.2442957 124.235737 -3186.35399986667 3406.12425988889 1.48645968 731369.842590249 795675.342467185",
        "53 24 1.3 30.1638425 27.5510617 1.73265294 2.9068877 85.2541243 111.160128 -884.031934746667 890.462542844444 .678042168 342732.945916383 208533.481581027"),
    ("811", "direct"): ("1737652.09886718",
        "54 16 2.5 242.285096 57.7149041 .725865612 7.49142515 103.739731 137.626298 -4295.7701208 4695.90126591111 1.49955433 978427.511986817 1095978.65678069",
        "39 22 1 27.5552474 30.1596568 2.08882079 2.48998625 97.1393303 124.075454 -982.120524311111 884.081812675555 .743989325 322281.346938278 208103.822444792"),
    ("811", "indirect"): ("2562407.87758134",
        "34 22 1 269.836116 30.1638837 .403426097 11.6871062 79.6617059 123.266461 -4108.11117748889 4158.81178537778 1.60886428 774784.190774476 973723.018955621",
        "58 17 3 242.284476 27.55164 .635494465 15.3007029 109.31031 133.724943 -4012.01181028889 4386.64393931111 1.4214987 919893.633824482 1023792.25042606"),
}


def references(case, order):
    tac, *columns = SOURCE[case, order]
    return Decimal(tac), [dict(zip(FIELDS.split(), map(Decimal, col.split()), strict=True)) for col in columns]


def rates(case):
    _, direct = references(case, "direct")
    _, indirect = references(case, "indirect")
    a, c = direct[0]["D"], indirect[0]["B"]
    return tuple(map(float, (a, 300 - a - c, c)))


def q(value, unit="1"):
    return {"value": value, "unit": unit}


def document(case, order, mode="primary"):
    doc = json.loads((HERE.parent / f"patil-{order}.case.json").read_text(encoding="utf-8"))["document"]
    doc["name"] = f"Lin EPB {case} {order}"
    doc["description"] = "T1377 D970"
    doc["components"] = [
        {"id": name, "name": label, "cas": cas}
        for name, label, cas in zip(COMPONENTS, ("ethanol", "1-propanol", "1-butanol"), ("64-17-5", "71-23-8", "71-36-3"), strict=True)
    ]
    pairs = []
    a, b, c = COMPONENTS
    ideal = mode == "ideal-pairs"
    for i, j, bij, bji in ((a, b, -1., 2.), (a, c, 733.4, -430.6), (b, c, 695.1, -387.3)):
        for first, second, name, value in ((i, j, "nrtl_b", bij), (j, i, "nrtl_b", bji),
                                            (i, j, "nrtl_alpha", .3)):
            if ideal and name == "nrtl_b":
                value = 0.
            pairs.append(dict(i=first, j=second, name=name, value=value, source="user"))
    doc["thermo"] = {"package": "NRTL", "binary_parameters": pairs}
    a_rate, b_rate, _ = rates(case)
    tops = (a_rate, b_rate) if order == "direct" else (a_rate + b_rate, a_rate)
    _, refs = references(case, order)
    units = {u["id"]: u for u in doc["units"]}
    for index, (column, top) in enumerate(zip(refs, tops, strict=True), 1):
        extra = mode == "tray-count"
        specs = units[f"T-{index}"]["specs"] = {
            "number_of_stages": q(int(column["N"]) + 2 * extra),
            "feed_stage": q(int(column["FS"]) + extra),
            "pressure": q(float(column["P"]) * 101325, "Pa"),
            "stage_pressure_drop": q(DROP, "Pa"),
            "top_rate": q(top / 3.6, "mol/s"),
            "reflux_ratio": q(float(column["reflux"])),
        }
        if index == 1:
            doc["streams"][0]["state"] = {
                "pressure": q(specs["pressure"]["value"] + (specs["feed_stage"]["value"] - 1) * DROP, "Pa"),
                "molar_flow": q(300 / 3.6, "mol/s"), "vapor_fraction": q(0),
                "mole_fractions": dict(zip(COMPONENTS, FEEDS[case], strict=True)),
            }
    for index, component in enumerate(COMPONENTS, 1):
        units[f"PROD-{index}"]["label"] = component
    return doc


def targets(order):
    return (("top", COMPONENTS[0]), ("bottom", COMPONENTS[2])) if order == "direct" else (
        ("bottom", COMPONENTS[2]), ("top", COMPONENTS[0]))


def solve(doc):
    response = simulate(doc)
    if not response["converged"]:
        raise RuntimeError(str(response["issues"]))
    return response["document"]["results"]


def outlets(doc, uid):
    return {s["from"]["port"]: s["id"] for s in doc["streams"] if s["from"]["unit"] == uid}


def first_column(doc):
    first = {**doc, "units": [u for u in doc["units"] if u["id"] != "T-2"],
             "streams": []}
    for stream in doc["streams"]:
        if stream["from"]["unit"] == "T-2":
            continue
        if stream["to"]["unit"] == "T-2":
            stream = {**stream, "to": {"unit": "PROD-2", "port": "in"}}
        first["streams"].append(stream)
    used = {s["to"]["unit"] for s in first["streams"]}
    first["units"] = [u for u in first["units"] if u["type"] != "product" or u["id"] in used]
    return first


def solve_reflux(doc, uid, specification):
    port, component = specification
    stream = outlets(doc, uid)[port]
    spec = next(u for u in doc["units"] if u["id"] == uid)["specs"]["reflux_ratio"]
    seed = spec["value"]

    def residual(reflux):
        if not isfinite(reflux) or reflux <= 0:
            raise RuntimeError(f"{uid}: invalid root trial reflux {reflux}")
        spec["value"] = reflux
        error = solve(doc)["streams"][stream]["mole_fractions"][component] - TARGET
        return 0. if abs(error) <= 1e-8 else error

    root = root_scalar(residual, method="secant", x0=seed, x1=1.02 * seed, xtol=1e-7, maxiter=15)
    if abs(residual(root.root)) > 5e-7:
        raise RuntimeError(f"{uid}: purity design root did not converge at reflux {root.root}")
    return root.root


def price(column, qc, qr, ct, rt):
    if min(-qc, qr, ct + 273.15 - 315, 160 - rt) <= 0:
        raise ValueError("invalid duty sign or utility approach")
    length = .73152 * (float(column["N"]) - 1)
    condenser_area = -qc / (.852 * (ct + 273.15 - 315))
    reboiler_area = qr / (.568 * (160 - rt))
    capital = (17640 * float(column["diameter"])**1.066 * length**.802
               + 7296 * (condenser_area**.65 + reboiler_area**.65))
    return capital, 28.8 * (-qc * .354 + qr * 7.78)


def rounding(reference):
    return float(Decimal(".5").scaleb(reference.as_tuple().exponent))


def margin(direct, indirect):
    return .04 * float(direct + indirect) + rounding(direct) + rounding(indirect)


def matched_gap(source, predicted, allowance):
    return abs(source) > allowance and abs(predicted) > allowance and source * predicted > 0

def compare_rows(case, order, mode, doc, result):
    """Yield individual checks, with separate quantity and ranking thresholds."""
    _, refs = references(case, order)
    units, streams = result["units"], result["streams"]
    columns = []
    rows = []

    def add(scope, name, value, reference, limit=None, investigate=None, must=False, sign=False):
        delta = value - reference
        sign_ok = not sign or value * reference > 0
        ok = isfinite(value) and sign_ok and (limit is None or abs(delta) <= limit)
        block = (must and not ok) or not sign_ok or not isfinite(value)
        block |= investigate is not None and abs(delta) > investigate
        rows.append(dict(case=case, order=order, mode=mode, scope=scope, quantity=name,
                         value=value, reference=reference, delta=delta, limit=limit,
                         investigation=investigate, status=("diagnostic" if limit is None else
                                                            "pass" if ok else "gap"), block=block))

    def agreement(scope, name, value, reference, normal, severe, *, absolute=False, sign=False):
        bound = 1. if absolute else abs(float(reference))
        add(scope, name, value, float(reference), normal * bound + rounding(reference),
            severe * bound + rounding(reference), sign=sign)

    def flow(stream):
        return stream["molar_flow"]["value"] * 3.6

    def balance(scope, inlet, outputs):
        add(scope, "molar_closure_kmol_h", sum(map(flow, outputs)) - flow(inlet), 0., 1e-5, must=True)
        for component in COMPONENTS:
            def component_rate(stream):
                return flow(stream) * stream["mole_fractions"][component]
            error = sum(map(component_rate, outputs)) - component_rate(inlet)
            add(scope, f"{component}_closure_kmol_h", error, 0., 1e-5, must=True)

    for index, ref in enumerate(refs, 1):
        uid = f"T-{index}"
        unit = units[uid]
        spec = next(u["specs"] for u in doc["units"] if u["id"] == uid)
        ports = {port: streams[sid] for port, sid in outlets(doc, uid).items()}
        inlet = streams[next(s["id"] for s in doc["streams"] if s["to"]["unit"] == uid)]
        profile = result["profiles"][uid]["series"]["pressure"]["values"]
        add(uid, "stages", len(profile), float(ref["N"]) + 2 * (mode == "tray-count"), 0., must=True)
        add(uid, "feed_stage", spec["feed_stage"]["value"], float(ref["FS"]) + (mode == "tray-count"),
            0., must=True)
        pressure_error = max(abs(p - (float(ref["P"]) * 101325 + j * DROP)) for j, p in enumerate(profile))
        add(uid, "pressure_profile_error_Pa", pressure_error, 0., .01, must=True)
        add(uid, "imposed_top_kmol_h", flow(ports["top"]), spec["top_rate"]["value"] * 3.6, 1e-5, must=True)
        for name, port in (("D", "top"), ("B", "bottom")):
            add(uid, f"{name}_source_kmol_h", flow(ports[port]), float(ref[name]),
                .01 + rounding(ref[name]), must=True)
        balance(uid, inlet, list(ports.values()))

        port, component = targets(order)[index - 1]
        add(uid, "target_purity", ports[port]["mole_fractions"][component], TARGET, 5e-7, must=True)
        agreement(uid, "reflux_ratio", unit["reflux_ratio"]["value"], ref["reflux"], .10, .50)
        add(uid, "boilup_ratio", unit["boilup_ratio"]["value"], float(ref["boilup"]))
        qc, qr = (unit[key]["value"] / 1000 for key in ("condenser_duty", "reboiler_duty"))
        ct, rt = (unit[key]["value"] - 273.15 for key in ("top_temperature", "bottom_temperature"))
        for key, value in (("QC", qc), ("QR", qr)):
            agreement(uid, key + "_kW", value, ref[key], .04, .15, sign=True)
        for key, value in (("CT", ct), ("RT", rt)):
            agreement(uid, key + "_C", value, ref[key], 1., 5., absolute=True)
        capital, operating = price(ref, qc, qr, ct, rt)
        for key, value in (("capital", capital), ("operating", operating)):
            agreement(uid, key + "_USD", value, ref[key], .04, .15)
        columns.append((qc, qr, capital / 3 + operating))

    products = [streams[next(s["id"] for s in doc["streams"] if s["to"]["unit"] == f"PROD-{i}")]
                for i in (1, 2, 3)]
    balance("sequence", streams[doc["streams"][0]["id"]], products)
    for i, (stream, component, rate, fraction) in enumerate(
        zip(products, COMPONENTS, rates(case), FEEDS[case], strict=True)
    ):
        x = stream["mole_fractions"][component]
        recovery = x * flow(stream) / (300 * fraction)
        recovery_min = .99 * rate / (300 * fraction)
        add(component, "product_rate_kmol_h", flow(stream), rate, 1e-5, must=True)
        add(component, "purity_balance_check" if i == 1 else "purity", x, .99)
        rows[-1].update(status="pass" if x >= .99 else "gap", block=x < .99)
        add(component, "recovery", recovery, recovery_min)
        ok = recovery >= recovery_min - .99e-5 / (300 * fraction)
        rows[-1].update(status="pass" if ok else "gap", block=not ok)

    for uid, entries in result["balance"]["units"].items():
        add(uid, "energy_closure", entries["energy_error"]["value"], 0., .001, must=True)
    add("sequence", "energy_closure", result["balance"]["overall"]["energy_error"]["value"], 0., .001,
        must=True)
    for key, values in zip(("QC", "QR"), zip(*(col[:2] for col in columns)), strict=True):
        ref = sum(col[key] for col in refs)
        h = sum(rounding(col[key]) for col in refs)
        add("sequence", key + "_kW", sum(values), float(ref), .04 * abs(float(ref)) + h,
            .15 * abs(float(ref)) + h, sign=True)
    tac = sum(col[2] for col in columns)
    agreement("sequence", "TAC_USD_per_year", tac, references(case, order)[0], .04, .15)
    return rows, tac


def replay(case, mode):
    rows = []
    costs = []
    for order in ORDERS:
        start = perf_counter()
        doc = document(case, order, mode)
        try:
            if mode != "fixed-reflux":
                for index, target in enumerate(targets(order), 1):
                    uid = f"T-{index}"
                    local = first_column(doc) if index == 1 else doc
                    solve_reflux(local, uid, target)
            sequence_rows, tac = compare_rows(case, order, mode, doc, solve(doc))
        except (RuntimeError, ValueError) as exc:
            sequence_rows = [dict(case=case, order=order, mode=mode, scope="sequence",
                                  quantity="failure", status="unresolved", block=True, detail=str(exc))]
            tac = None
        rows.extend(sequence_rows)
        rows.append(dict(case=case, order=order, mode=mode, scope="sequence", quantity="runtime_s",
                         value=round(perf_counter() - start, 3)))
        costs.append(tac)
    direct, indirect = (references(case, order)[0] for order in ORDERS)
    allowance = margin(direct, indirect)
    gap = costs[0] - costs[1] if None not in costs else None
    source = float(direct - indirect)
    ranking = gap is not None and matched_gap(source, gap, allowance) and not any(
        row.get("block") for row in rows
    )
    rows.append(dict(case=case, order="pair", mode=mode, scope="sequence", quantity="TAC_gap_USD_per_year",
                     value=gap, reference=source, limit=allowance,
                     status="diagnostic" if mode != "primary" else "reproduced" if ranking else "unresolved"))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=FEEDS, required=True)
    parser.add_argument("--mode", choices=("primary", "fixed-reflux", "tray-count", "ideal-pairs"), default="primary")
    args = parser.parse_args()
    writer = csv.DictWriter(sys.stdout, fieldnames=(
        "case", "order", "mode", "scope", "quantity", "value", "reference", "delta", "limit",
        "investigation", "status", "block", "detail"), lineterminator="\n")
    writer.writeheader()
    writer.writerows(replay(args.case, args.mode))


if __name__ == "__main__":
    main()
