"""Relief devices and the header behind them (T491, T496 to T499). SI units, pressures absolute; per cent of a set pressure are of the gauge pressure.

`relief_flow`    orifice for gas, liquid, flashing or two-phase flow of a stream by direct integration of the isentropic nozzle.
`relief_rating`  capacity of an installed valve with its inlet and outlet line, whose pressure losses act back on the flow.
`rupture_disk`   capacity of a bursting disc by the discharge coefficient and by the flow resistance.
`flare_header`   pressures and Mach numbers in a tree of pipes that ends in one flare tip or vent.

Preliminary design only. Reacting contents, two-phase flow in the lines behind a device and the choice of the relief case are not covered.

Sources: the equations of API 520 Part 1 as coded in `fluids`; Fike Technical Bulletins TB8100 and TB8102 (overpressure, burst tolerance, limits of the
two methods for bursting discs); PetroWiki, "Relief valves and relief systems" (3 % inlet loss, 10 % built-up back pressure); flow in `expansion.py`.
"""

from __future__ import annotations

import math
from typing import Any

from .core import Problem, answer, choice, known, note, number, optional, q, warning
from .expansion import Line, Medium, Point, Throat, friction, nozzle, omega_flux
from .solved import mole_fractions, thermo_of

ATM = 101325.0
R = 8.314462618
PSI = 6894.757293168
FLUID = ("stream", "temperature")


def _stream(doc: dict[str, Any], request: dict[str, Any]) -> tuple[Medium, dict[str, Any]]:
    state = ((doc.get("results") or {}).get("streams") or {}).get(request.get("stream"))
    if not state or not state.get("mole_fractions") or "mass_flow" not in state:
        raise Problem("solve_first")
    th = thermo_of(doc)
    return Medium(th, mole_fractions(th, state)), state


def _viscosity(m: Medium, at: Point) -> float:
    ws = [z * w / m.M / 1000 for z, w in zip(m.zs, m.th.constants.MWs)]
    table = m.th.props.ViscosityGasMixture if at.x > 0.5 else m.th.props.ViscosityLiquidMixture
    try:
        value = table.mixture_property(at.T, at.P, m.zs, ws)
    except Exception as exc:  # noqa: BLE001
        raise Problem("missing_transport_properties", target="") from exc
    if not value or not math.isfinite(value) or value <= 0:
        raise Problem("missing_transport_properties", target="")
    return float(value)


def _one_phase(m: Medium, start: Point, low: float) -> bool:
    """Whether the fluid stays a gas or stays a liquid between the vessel and the pressure `low`."""
    return start.x in (0.0, 1.0) and m.point(P=low, H=start.h).x == start.x and m.expand(start, low).x == start.x


# ---- T491
def relief_flow(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from fluids.safety_valve import API526_A, API526_letters

    known(request, (*FLUID, "set_pressure", "overpressure", "back_pressure", "condition", "quality", "mass_flow", "discharge_coefficient", "combination"))
    m, state = _stream(doc, request)
    P0 = ATM + (number(request, "set_pressure", low=ATM) - ATM) * (1 + number(request, "overpressure", 0.1, high=0.5, closed=True))
    behind = number(request, "back_pressure", ATM)
    if behind >= P0:
        raise Problem("relief_back_pressure")
    if choice(request, "condition", ("temperature", "quality"), "temperature") == "quality":
        start = m.point(P=P0, VF=number(request, "quality", high=1.0, closed=True))
        start.x = number(request, "quality", high=1.0, closed=True)
    else:
        start = m.point(P=P0, T=number(request, "temperature", state["temperature"]["value"]))
    flow = number(request, "mass_flow", state["mass_flow"]["value"])
    t = nozzle(m, start, behind)
    flashing = 0 < start.x < 1 or t.point.x not in (0.0, 1.0) or min(t.qualities) != max(t.qualities)
    boils_after = start.x == 0 and flashing and t.point.P < start.P and t.point.x < 1e-3
    # What happens behind the throat does not count for a vapour; API 520 takes saturated and superheated steam as a gas.
    dry = start.x == 1 and (not flashing or t.point.x == 1.0 or m.th.package == "IAPWS97")
    usual = 0.975 if dry else 0.65 if start.x == 0 and (not flashing or boils_after) else 0.85
    Kd = number(request, "discharge_coefficient", usual, high=1.0) * (0.9 if request.get("combination") else 1.0)
    area = flow / (Kd * t.flux)
    count = math.ceil(area / API526_A[-1])
    size = next(i for i, a in enumerate(API526_A) if a * count >= area * (1 - 1e-12))
    issues = [warning("relief_preliminary")]
    values = {"area": q(area, "m2"), "orifice_area": q(API526_A[size] * count, "m2"), "relief_load": q(flow, "kg/s"), "capacity": q(Kd * t.flux * API526_A[size] * count, "kg/s"),
              "mass_flux": q(t.flux, "kg/m2/s"), "discharge_coefficient": q(Kd, "1"), "relieving_pressure": q(P0, "Pa"), "relieving_temperature": q(start.T, "K"), "inlet_vapour": q(start.x, "1"),
              "throat_pressure": q(t.point.P, "Pa"), "throat_temperature": q(t.point.T, "K"), "throat_vapour": q(t.point.x, "1")}
    if 0 < start.x < 1 or (start.x == 0 and abs(m.point(P=P0, VF=0.0).T - start.T) < 1e-3):
        flux, omega, _ = omega_flux(P0, start.v, m.expand(start, 0.9 * P0).v, behind)
        values |= {"omega": q(omega, "1"), "omega_area": q(flow / (Kd * flux), "m2")}
    issues.append(note("relief_choked" if t.choked else "relief_not_choked", pressure=round(t.point.P / 1e5, 3)))
    if flashing and not (start.x == 1):
        issues.append(note("relief_equilibrium"))
    rows = [[API526_letters[i], count, API526_A[i] * count, Kd * t.flux * API526_A[i] * count, flow / (Kd * t.flux * API526_A[i] * count)] for i in range(max(size - 1, 0), min(size + 2, len(API526_A)))]
    keep = [i for i, g in enumerate(t.fluxes)]
    return answer(values, issues,
                  columns={"pressure": {"unit": "Pa", "values": [t.pressures[i] for i in keep]}, "flux": {"unit": "kg/m2/s", "values": [t.fluxes[i] for i in keep]},
                           "vapour": {"unit": "1", "values": [t.qualities[i] for i in keep]}},
                  tables={"sizes": {"columns": [{"key": "letter", "unit": "name"}, {"key": "count", "unit": "1"}, {"key": "orifice_area", "unit": "m2"}, {"key": "capacity", "unit": "kg/s"}, {"key": "load_share", "unit": "1"}], "rows": rows}})


# ---- T496, T497
_BACK = {"conventional": None, "balanced": 0.5, "pilot": None}


def relief_rating(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from fluids.safety_valve import API520_B, API520_W, API526_A, API526_letters

    lines = tuple(f"{side}_{what}" for side in ("inlet", "outlet") for what in ("length", "diameter", "losses"))
    known(request, (*FLUID, "set_pressure", "overpressure", "back_pressure", "mass_flow", "valve", "orifice", "orifice_area", "discharge_coefficient", "roughness", *lines))
    m, state = _stream(doc, request)
    kind = choice(request, "valve", tuple(_BACK), "conventional")
    letter = choice(request, "orifice", tuple(API526_letters))
    A = number(request, "orifice_area", API526_A[API526_letters.index(letter)])
    P_set, over = number(request, "set_pressure", low=ATM), number(request, "overpressure", 0.1, high=0.5)
    gauge, P0 = P_set - ATM, ATM + (P_set - ATM) * (1 + over)
    beyond = number(request, "back_pressure", ATM)
    if beyond >= P0:
        raise Problem("relief_back_pressure")
    start = m.point(P=P0, T=number(request, "temperature", state["temperature"]["value"]))
    if not _one_phase(m, start, beyond):
        raise Problem("relief_two_phase_line")
    gas = start.x == 1
    Kd = number(request, "discharge_coefficient", 0.975 if gas else 0.65, high=1.0)
    rough = number(request, "roughness", 4.5e-5, closed=True)
    pipes = {side: (number(request, f"{side}_length", closed=True), number(request, f"{side}_diameter"), number(request, f"{side}_losses", 0.0, closed=True)) for side in ("inlet", "outlet")}
    mu = _viscosity(m, start)
    line = Line(m, start.h, 0.8 * beyond, P0) if gas else None

    def resistance(side: str, w: float) -> tuple[float, float]:
        length, D, K = pipes[side]
        G = w / (math.pi / 4 * D * D)
        return G, friction(G, D, mu, rough) * length / D + K

    def lost(w: float) -> float:
        G, N = resistance("inlet", w)
        return N * G * G * start.v / 2

    def behind(w: float) -> tuple[float, float, bool]:
        """(at the valve, at the end of the line, choked)"""
        G, N = resistance("outlet", w)
        if line:
            return line.inlet(G, beyond, N)
        return beyond + N * G * G * start.v / 2, beyond, False

    throats: dict[float, Throat] = {}

    def capacity(w: float) -> float:
        P1 = P0 - lost(w)
        try:
            back = behind(w)[0]
        except Problem as exc:
            if exc.code == "relief_line_small":
                return 0.0
            raise
        if P1 <= max(back, beyond) * (1 + 1e-9):
            return 0.0
        at = m.point(P=P1, H=start.h)
        if kind == "balanced":  # capacity by the generic curves of the standard, which hold up to half the set pressure
            share = (back - ATM) / gauge
            if share > 0.5:
                return 0.0
            if gas:
                return Kd * A * API520_B(P_set, max(back, ATM), over) * nozzle(m, at, max(0.1 * P1, 1e3), 24).flux
            return Kd * A * float(API520_W(P_set, max(back, ATM))) * nozzle(m, at, back, 12).flux
        throats[w] = nozzle(m, at, back, 24)
        return Kd * A * throats[w].flux

    if kind == "balanced" and gas and over not in (0.1, 0.16, 0.21):
        raise Problem("relief_balanced_overpressure")
    from scipy.optimize import brentq

    free = Kd * A * nozzle(m, start, beyond, 24).flux
    w = float(brentq(lambda x: capacity(x) - x, 1e-3 * free, free * (1 + 1e-9), xtol=1e-5 * free)) if capacity(free) < free * (1 - 1e-6) else free
    loss, (back, end, choked) = lost(w), behind(w)
    built = back - beyond
    needed = number(request, "mass_flow", state["mass_flow"]["value"])
    issues = [warning("relief_preliminary")]
    if w < needed:
        issues.append(warning("relief_too_small", share=round(100 * needed / w)))
    if loss > 0.03 * gauge:
        issues.append(warning("relief_inlet_loss", share=round(100 * loss / gauge, 1)))
    if kind == "conventional" and back - ATM > over * gauge and built > over * gauge:
        issues.append(warning("relief_built_up", share=round(100 * built / gauge, 1), limit=round(100 * over)))
    if kind == "balanced" and back - ATM > 0.3 * gauge:
        issues.append(warning("relief_balanced_share", share=round(100 * (back - ATM) / gauge, 1)))
    if kind == "conventional" and beyond > ATM * 1.001:
        issues.append(note("relief_superimposed"))
    if choked:
        issues.append(warning("relief_outlet_choked"))
    G, _ = resistance("outlet", w)
    exit_ = m.point(P=end, H=start.h - (0.5 * (G * line.volume(end, G)) ** 2 if line else 0.0))
    near = m.expand(exit_, end * 0.999)
    mach = G / math.sqrt(1e-3 * end / max(near.v - exit_.v, 1e-300))
    if mach > 0.5 and gas:
        issues.append(warning("relief_outlet_mach", mach=round(mach, 2)))
    return answer({"capacity": q(w, "kg/s"), "capacity_free": q(free, "kg/s"), "load_share": q(needed / w, "1"), "relief_load": q(needed, "kg/s"), "orifice_area": q(A, "m2"),
                   "relieving_pressure": q(P0, "Pa"), "inlet_loss": q(loss, "Pa"), "inlet_loss_share": q(loss / gauge, "1"),
                   "outlet_pressure": q(back, "Pa"), "built_up": q(built, "Pa"), "built_up_share": q(built / gauge, "1"),
                   "outlet_velocity": q(G * exit_.v, "m/s"), "outlet_mach": q(mach, "1"), "outlet_temperature": q(exit_.T, "K"), "roughness": q(rough, "m")}, issues)


# ---- T498
_SERVICE = {"sole": (0.10, 3 * PSI, 1.0), "secondary": (0.16, 4 * PSI, 1.05), "fire": (0.21, 0.0, 1.10)}  # overpressure, at least, marked pressure / MAWP


def rupture_disk(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, (*FLUID, "service", "design_pressure", "burst_pressure", "back_pressure", "mass_flow", "diameter", "disk_resistance", "inlet_length", "outlet_length", "losses", "entrance", "roughness"))
    m, state = _stream(doc, request)
    over, least, limit = _SERVICE[choice(request, "service", tuple(_SERVICE), "sole")]
    design = number(request, "design_pressure", low=ATM) - ATM
    marked = number(request, "burst_pressure", design + ATM, low=ATM) - ATM
    P0 = ATM + design + max(over * design, least)
    behind = number(request, "back_pressure", ATM)
    if behind >= P0:
        raise Problem("relief_back_pressure")
    start = m.point(P=P0, T=number(request, "temperature", state["temperature"]["value"]))
    if not _one_phase(m, start, behind):
        raise Problem("relief_two_phase_line")
    needed = number(request, "mass_flow", state["mass_flow"]["value"])
    D0, KR = number(request, "diameter"), number(request, "disk_resistance", 2.4)
    before, after = number(request, "inlet_length", closed=True), number(request, "outlet_length", closed=True)
    losses, rough = number(request, "losses", 0.0, closed=True) + number(request, "entrance", 0.5, closed=True), number(request, "roughness", 4.5e-5, closed=True)
    t, mu = nozzle(m, start, behind), _viscosity(m, start)
    line = Line(m, start.h, 0.8 * behind, P0) if start.x == 1 else None
    from scipy.interpolate import PchipInterpolator
    from scipy.optimize import brentq

    low = next((i for i, g in enumerate(t.fluxes) if i and g <= t.fluxes[i - 1]), len(t.fluxes))
    static = PchipInterpolator(t.fluxes[:low], t.pressures[:low])  # after the isentropic entrance

    def by_resistance(D: float) -> float:
        def rest(G: float) -> float:
            N = friction(G, D, mu, rough) * (before + after) / D + losses + KR
            if line is None:
                return G * G * start.v / 2 * (1 + N) - (P0 - behind)
            P1, end = float(static(G)), max(line.choke(G), behind)
            return N - (line.resistance(P1, end, G) if P1 > end else 0.0)

        top = min(t.flux, t.fluxes[low - 1]) * (1 - 1e-9)
        return 0.9 * math.pi / 4 * D * D * float(brentq(rest, 1e-3 * t.flux, top, xtol=1e-7 * t.flux))

    def by_coefficient(D: float) -> float:
        return 0.62 * math.pi / 4 * D * D * t.flux

    def short(D: float) -> bool:
        return before <= 8 * D and after <= 5 * D and behind <= 1.01 * ATM

    issues = [warning("relief_preliminary")]
    use = by_coefficient if short(D0) else by_resistance
    capacity = use(D0)
    issues.append(note("disk_short" if short(D0) else "disk_long"))
    if marked > limit * design * (1 + 1e-9):
        issues.append(warning("disk_marked_high", limit=round((limit * design + ATM) / 1e5, 3)))
    if capacity < needed:
        issues.append(warning("disk_too_small", share=round(100 * needed / capacity)))
    try:
        least_D = float(brentq(lambda D: use(D) - needed, 1e-3, 5.0, xtol=1e-6))
    except ValueError:
        least_D = None
    spread = 2 * PSI if marked <= 40 * PSI else 0.05 * marked
    sizes = [D0 * f for f in (0.5, 0.65, 0.8, 1.0, 1.25, 1.5, 2.0)]
    values = {"capacity": q(capacity, "kg/s"), "load_share": q(needed / capacity, "1"), "relief_load": q(needed, "kg/s"), "coefficient_capacity": q(by_coefficient(D0), "kg/s"), "resistance_capacity": q(by_resistance(D0), "kg/s"),
              "relieving_pressure": q(P0, "Pa"), "burst_low": q(ATM + marked - spread, "Pa"), "burst_high": q(ATM + marked + spread, "Pa"), "marked_limit": q(ATM + limit * design, "Pa"), "roughness": q(rough, "m")}
    if least_D:
        values["least_diameter"] = q(least_D, "m")
    return answer(values, issues, columns={"bore": {"unit": "m", "values": sizes}, "by_coefficient": {"unit": "kg/s", "values": [by_coefficient(D) for D in sizes]},
                                           "by_resistance": {"unit": "kg/s", "values": [by_resistance(D) for D in sizes]}})


# ---- T499
def fanno(M: float, k: float) -> float:
    """f L/D from Mach number M to the sonic point."""
    a = (k + 1) * M * M / (2 + (k - 1) * M * M)
    return (1 - M * M) / (k * M * M) + (k + 1) / (2 * k) * math.log(a)


def _mach(flux: float, P: float, k: float) -> float:
    """Mach number at the static pressure P; `flux` is G sqrt(R T0/(k M))."""
    a = flux / P
    return math.sqrt(2 * a * a / (1 + math.sqrt(1 + 2 * (k - 1) * a * a)))


def fanno_inlet(G: float, T0: float, M: float, k: float, behind: float, N: float) -> tuple[float, float, float, float]:
    """(P1, Mach 1, P2, Mach 2) of an adiabatic pipe with f L/D + K = N for an ideal gas of constant heat capacity."""
    from scipy.optimize import brentq

    flux = G * math.sqrt(R * T0 / (k * M))
    sonic = flux / math.sqrt((k + 1) / 2)  # P at Mach 1
    P2 = max(behind, sonic)
    M2 = min(_mach(flux, P2, k), 1.0)
    if N <= 0:
        return P2, M2, P2, M2
    target = fanno(M2, k) + N
    M1 = float(brentq(lambda x: fanno(math.exp(x), k) - target, math.log(1e-7), math.log(M2), xtol=1e-13))
    M1 = math.exp(M1)
    return flux / (M1 * math.sqrt(1 + (k - 1) / 2 * M1 * M1)), M1, P2, M2


def flare_header(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """A tree: every pipe leads from its own node to the start of another pipe or to "tip". Sources enter at the start of a pipe. Pressure is equal at a
    junction, where the velocity is not recovered; streams mix as ideal gases by moles, heat capacity and temperature."""
    known(request, ("pipes", "sources", "end_pressure", "viscosity", "roughness", "mach_limit"))
    outside, mu = number(request, "end_pressure", ATM), number(request, "viscosity", 1.2e-5)
    rough, limit = number(request, "roughness", 4.5e-5, closed=True), number(request, "mach_limit", 0.5, high=1.0)
    pipes, sources = request.get("pipes"), request.get("sources")
    if not isinstance(pipes, list) or not pipes or len(pipes) > 200:
        raise Problem("missing_spec", spec="pipes")
    if not isinstance(sources, list) or not sources or len(sources) > 200:
        raise Problem("missing_spec", spec="sources")
    tree: dict[str, dict[str, Any]] = {}
    for p in pipes:
        known(p, ("name", "to", "length", "diameter", "losses"))
        name = str(p.get("name") or "").strip()
        if not name or name in tree or name == "tip":
            raise Problem("header_name", name=name)
        tree[name] = {"to": str(p.get("to") or "tip").strip(), "L": number(p, "length", closed=True), "D": number(p, "diameter"), "K": number(p, "losses", 0.0, closed=True), "in": []}
    for p in tree.values():
        if p["to"] != "tip" and p["to"] not in tree:
            raise Problem("header_unknown_pipe", name=p["to"])
    for name in tree:  # every pipe must reach the tip
        at, seen = name, set()
        while at != "tip":
            if at in seen:
                raise Problem("header_loop", name=name)
            seen.add(at)
            at = tree[at]["to"]
    ends = [name for name, p in tree.items() if p["to"] == "tip"]
    if len(ends) != 1:
        raise Problem("header_one_end", count=len(ends))
    devices = []
    for s in sources:
        known(s, ("name", "pipe", "mass_flow", "molar_mass", "temperature", "heat_capacity_ratio", "allowed"))
        at = str(s.get("pipe") or "").strip()
        if at not in tree:
            raise Problem("header_unknown_pipe", name=at)
        k = number(s, "heat_capacity_ratio", low=1.0, high=1.7)
        M = number(s, "molar_mass", low=1e-3, high=1.0)
        w = number(s, "mass_flow", closed=True)
        cp = R * k / (k - 1)
        tree[at]["in"].append((w, w / M, cp, number(s, "temperature")))
        devices.append((str(s.get("name") or at), at, w, optional(s, "allowed")))

    order: list[str] = []  # from the tip outwards

    def visit(name: str) -> None:
        order.append(name)
        for other, p in tree.items():
            if p["to"] == name:
                visit(other)

    visit(ends[0])
    for name in reversed(order):
        p = tree[name]
        w, n = sum(i[0] for i in p["in"]), sum(i[1] for i in p["in"])
        if n > 0:
            C = sum(i[1] * i[2] for i in p["in"])
            T, cp = sum(i[1] * i[2] * i[3] for i in p["in"]) / C, C / n
            p.update(w=w, M=w / n, T0=T, k=cp / (cp - R))
            if p["to"] != "tip":
                tree[p["to"]]["in"].append((w, n, cp, T))
        else:
            p.update(w=0.0)
    if tree[ends[0]]["w"] <= 0:
        raise Problem("header_no_flow")
    issues, rows = [warning("relief_preliminary")], []
    fast = []
    for name in order:
        p = tree[name]
        behind = outside if p["to"] == "tip" else tree[p["to"]]["P1"]
        if p["w"] <= 0:
            p.update(P1=behind)
            rows.append([name, 0.0, behind, behind, 0.0, 0.0, 0.0])
            continue
        G = p["w"] / (math.pi / 4 * p["D"] ** 2)
        N = friction(G, p["D"], mu, rough) * p["L"] / p["D"] + p["K"]
        P1, M1, P2, M2 = fanno_inlet(G, p["T0"], p["M"], p["k"], behind, N)
        p.update(P1=P1)
        T2 = p["T0"] / (1 + (p["k"] - 1) / 2 * M2 * M2)
        rows.append([name, p["w"], P1, P2, M1, M2, M2 * math.sqrt(p["k"] * R * T2 / p["M"])])
        if M2 > limit * (1 + 1e-9):
            fast.append((M2, name))
        if P2 > behind * (1 + 1e-9):
            issues.append(warning("header_choked", name=name))
    if fast:
        issues.append(warning("header_fast", name=max(fast)[1], mach=round(max(fast)[0], 2), limit=limit, count=len(fast)))
    out = []
    for name, at, w, allowed in devices:
        P = tree[at]["P1"]
        out.append([name, at, w, P, allowed, P / allowed if allowed else None])
        if allowed and P > allowed:
            issues.append(warning("header_back_pressure", name=name))
    tip = tree[ends[0]]
    return answer({"total_flow": q(tip["w"], "kg/s"), "mixed_molar_mass": q(tip["M"], "kg/mol"), "mixed_temperature": q(tip["T0"], "K"), "highest_pressure": q(max(p["P1"] for p in tree.values()), "Pa"),
                   "highest_mach": q(max(r[5] for r in rows), "1"), "tip_mach": q(rows[0][5], "1"), "roughness": q(rough, "m")}, issues,
                  tables={"header_pipes": {"columns": [{"key": "name", "unit": "name"}, {"key": "mass_flow", "unit": "kg/s"}, {"key": "start_pressure", "unit": "Pa"}, {"key": "end_pressure", "unit": "Pa"},
                                                       {"key": "start_mach", "unit": "1"}, {"key": "end_mach", "unit": "1"}, {"key": "end_velocity", "unit": "m/s"}], "rows": rows},
                          "header_sources": {"columns": [{"key": "name", "unit": "name"}, {"key": "pipe", "unit": "name"}, {"key": "mass_flow", "unit": "kg/s"}, {"key": "device_back_pressure", "unit": "Pa"},
                                                         {"key": "allowed", "unit": "Pa"}, {"key": "allowed_share", "unit": "1"}], "rows": out}})
