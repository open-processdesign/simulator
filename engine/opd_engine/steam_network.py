"""Steady steam and condensate balances and least-cost dispatch on fixed headers.

First-law balances use IF97 (IAPWS R7-97, via adapters.steam). Pressures are
absolute Pa, temperatures K, flows kg/s, specific energies J/kg and duties W.
Neglect heat loss in lines, kinetic/potential energy and liquid pumping work.

Request collections are lists of objects with unique string ids:
* headers: pressure, temperature (omit for dry saturated steam), and balance
  (id of a boiler, letdown or vent at this header, required in simulation).
* boilers: header, efficiency, heating_value and optional blowdown_share
  (fraction of feed, discharged as saturated liquid).
* users: header, duty, condensate_temperature, optional return_share (default
  zero) and flash_drum. All extracted steam condenses to the given state.
* turbines: from_header, either to_header or condenser_pressure,
  isentropic_efficiency, mechanical_efficiency, optional condenser_return_share
  (default zero, at saturated liquid enthalpy), and optional power or flow.
* letdowns: from_header, to_header. Both turbines to headers and letdowns accept
  spray_temperature for fresh liquid water. Throttling preserves enthalpy;
  spray fixes a hot inlet at the receiving header state by adiabatic mixing.
* flash_drums: header for recovered dry steam, which enters at saturation
  enthalpy. Incoming condensate throttles and separates in equilibrium; liquid
  continues to the deaerator. Each drum may collect several user returns.
* vents: header. All boiler, turbine, letdown and vent flows may specify
  min_flow and max_flow (inlet steam flow). Provide flow for non-balancing
  equipment in simulation (or turbine power). Dispatch varies unspecified
  boiler, turbine and letdown flows and treats an unspecified vent as closed.

The deaerator object specifies pressure, temperature (liquid feedwater state),
makeup_temperature, optional steam_header for direct steam injection, and
optional fixed external heat_duty (signed, positive into the water). It mixes
all returns, with no purge. The fixed feedwater state lets its steam and makeup
requirements be eliminated algebraically. No flow-dependent temperatures are
solved; incompatible header specifications give an open balance.

Dispatch uses SciPy HiGHS linear programming. Prices are fuel (currency/J of
fuel input), buy_power and sell_power (currency/J), and water (currency/kg of
fresh makeup plus spray). Supply all four prices and optionally power_demand
(W, default zero). Power is shaft output valued as electricity; mechanical
losses are counted separately. Fixed deaerator duty has no dispatch cost.
Results report energy rates (including fuel_energy and return_energy) in W,
operating_cost in currency/s, and desuperheated on delivery with spray control.
"""

import json
import math

import numpy as np

from .adapters.steam import SteamFlasher, _MW
from .diagrams import DiagramError


def _range(target, spec, minimum=0.0, maximum=None):
    return DiagramError("out_of_range", target=target, spec=spec, min=minimum, max=maximum)


def _option(target, field):
    return DiagramError("invalid_option", target=target, option=field)


def _number(row, target, field, low=0.0, high=None, *, default=None, strict=False):
    value = row.get(field, default)
    if value is None:
        raise DiagramError("missing_spec", target=target, spec=field)
    if (type(value) not in (int, float) or not math.isfinite(value)
            or (low is not None and (value < low or (strict and value == low)))
            or (high is not None and value > high)):
        raise _range(target, field, low, high)
    return float(value)


def _rows(request, field):
    rows = request.get(field, [])
    if not isinstance(rows, list):
        raise _option("steam_network", field)
    by_id = {}
    for row in rows:
        key = row.get("id") if isinstance(row, dict) else None
        if not isinstance(key, str) or not key.strip() or key in by_id:
            raise _option(field, "id")
        by_id[key] = row
    return by_id


def _ref(row, target, field, choices):
    key = row.get(field)
    if not isinstance(key, str) or key not in choices:
        raise _option(target, field)
    return key


def _flash(target, spec, **state):
    try:
        return SteamFlasher().flash(**state)
    except (ValueError, ArithmeticError, RuntimeError):
        raise _range(target, spec, None) from None


def _liquid(row, target, field, pressure):
    temperature = _number(row, target, field, strict=True)
    state = _flash(target, field, P=pressure, T=temperature)
    if state.VF != 0:
        raise _option(target, field)
    return state.H() / _MW


def _balances(request, dispatch):
    if not isinstance(request, dict):
        raise _option("steam_network", "request")
    headers = _rows(request, "headers")
    if not headers:
        raise DiagramError("missing_spec", target="steam_network", spec="headers")
    units = {}
    for kind in ("boilers", "turbines", "letdowns", "vents", "users", "flash_drums"):
        rows = _rows(request, kind)
        for key, row in rows.items():
            if key in units:
                raise _option(key, "id")
            units[key] = kind, row
    drums = {key: row for key, (kind, row) in units.items() if kind == "flash_drums"}
    flows = [key for key, (kind, _) in units.items() if kind not in ("users", "flash_drums")]
    basis = np.eye(len(flows) + 1)
    columns = dict(zip(flows, basis))
    constant = basis[-1]
    zero = np.zeros_like(constant)
    equipment = {}
    bounds = {}
    owner = {}

    steam = {}
    mass = {}
    energy = {}
    balancing = {}
    for key, row in headers.items():
        pressure = _number(row, key, "pressure", strict=True)
        if "temperature" in row:
            temperature = _number(row, key, "temperature", strict=True)
            state = _flash(key, "temperature", P=pressure, T=temperature)
            if state.VF == 0:
                saturated = _flash(key, "pressure", P=pressure, VF=1.0)
                if abs(temperature - saturated.T) > 1e-5:
                    raise _option(key, "temperature")
                state = saturated
        else:
            state = _flash(key, "pressure", P=pressure, VF=1.0)
        steam[key] = state
        mass[key], energy[key] = zero.copy(), zero.copy()
        if not dispatch:
            balance = _ref(row, key, "balance", units)
            kind, unit = units[balance]
            connected = (unit.get("from_header"), unit.get("to_header")) if kind == "letdowns" else (unit.get("header"),)
            if kind not in ("boilers", "letdowns", "vents") or key not in connected or balance in balancing:
                raise _option(key, "balance")
            balancing[balance] = key

    deaerator = request.get("deaerator")
    if not isinstance(deaerator, dict):
        raise _option("steam_network", "deaerator")
    da = "deaerator"
    pressure = _number(deaerator, da, "pressure", strict=True)
    hf = _liquid(deaerator, da, "temperature", pressure)
    hm = _liquid(deaerator, da, "makeup_temperature", pressure)
    external_heat = _number(deaerator, da, "heat_duty", low=None, default=0)
    steam_header = None
    if "steam_header" in deaerator:
        steam_header = _ref(deaerator, da, "steam_header", steam)
        if steam[steam_header].P < pressure:
            raise _option(da, "steam_header")

    def transfer(header, flow, enthalpy):
        mass[header] += flow
        energy[header] += flow * enthalpy

    feed = zero.copy()
    returns, return_energy = zero.copy(), zero.copy()
    power, fuel, fuel_mass, spray = (zero.copy() for _ in range(4))
    condensate = {key: [] for key in drums}
    for key, (kind, row) in units.items():
        if kind == "flash_drums":
            continue
        if kind in ("turbines", "letdowns"):
            source = _ref(row, key, "from_header", steam)
        else:
            source = _ref(row, key, "header", steam)
        state = steam[source]
        pin, hin = state.P, state.H() / _MW
        values = {"kind": kind, "inlet_enthalpy": hin}
        values["from_header" if kind in ("turbines", "letdowns") else "header"] = source
        if kind == "users":
            share = _number(row, key, "return_share", high=1, default=0)
            hret = _liquid(row, key, "condensate_temperature", pin)
            if hin <= hret:
                raise _option(key, "condensate_temperature")
            duty = _number(row, key, "duty")
            flow = duty / (hin - hret) * constant
            returned = flow * share
            transfer(source, -flow, hin)
            if "flash_drum" in row:
                condensate[_ref(row, key, "flash_drum", drums)].append((returned, hret, pin))
            else:
                returns += returned
                return_energy += returned * hret
            values.update(duty=duty, condensate_enthalpy=hret, return_flow=returned)
        else:
            flow = columns[key]
        shaft = None
        if kind == "boilers":
            efficiency = _number(row, key, "efficiency", high=1, strict=True)
            hv = _number(row, key, "heating_value", strict=True)
            blowdown = _number(row, key, "blowdown_share", high=1, default=0)
            if blowdown == 1:
                raise _option(key, "blowdown_share")
            hbd = _flash(key, "blowdown_share", P=pin, VF=0.0).H() / _MW if blowdown else hf
            bd_flow = flow * (blowdown / (1.0 - blowdown))
            specific_heat = hin - hf + blowdown / (1.0 - blowdown) * (hbd - hf)
            if specific_heat <= 0:
                raise _option(key, "feedwater_enthalpy")
            firing = flow * (specific_heat / efficiency)
            feed += flow + bd_flow
            fuel += firing
            fuel_mass += firing / hv
            transfer(source, flow, hin)
            values.update(feed_flow=flow + bd_flow, feed_enthalpy=hf, blowdown_flow=bd_flow,
                          blowdown_enthalpy=hbd if blowdown else None, fuel_energy=firing, fuel_flow=firing / hv)
        elif kind == "vents":
            transfer(source, -flow, hin)
        elif kind in ("turbines", "letdowns"):
            destination = None
            if kind == "letdowns" or "to_header" in row:
                destination = _ref(row, key, "to_header", steam)
                if "condenser_pressure" in row or "condenser_return_share" in row:
                    raise _option(key, "condenser_pressure")
                pout = steam[destination].P
            else:
                pout = _number(row, key, "condenser_pressure", strict=True)
            if pout >= pin:
                raise _range(key, "outlet_pressure", 0, pin)
            values["outlet_pressure"] = pout
            transfer(source, -flow, hin)
            hout = hin
            if kind == "turbines":
                eta = _number(row, key, "isentropic_efficiency", high=1, strict=True)
                mechanical = _number(row, key, "mechanical_efficiency", high=1, strict=True)
                his = _flash(key, "condenser_pressure" if destination is None else "to_header",
                             P=pout, S=state.S()).H() / _MW
                drop = eta * (hin - his)
                if drop <= 0:
                    raise _option(key, "outlet_pressure")
                hout -= drop
                shaft = mechanical * drop
                power += flow * shaft
                values.update(isentropic_enthalpy=his, power=flow * shaft,
                              mechanical_loss=flow * (drop - shaft))
            values["outlet_enthalpy"] = hout
            if destination is None:
                if "spray_temperature" in row:
                    raise _option(key, "spray_temperature")
                hc = _flash(key, "condenser_pressure", P=pout, VF=0.0).H() / _MW
                if hout < hc:
                    raise _option(key, "condenser_pressure")
                returned = flow * _number(row, key, "condenser_return_share", high=1, default=0)
                returns += returned
                return_energy += returned * hc
                values.update(condenser_duty=flow * (hout - hc), condensate_enthalpy=hc, return_flow=returned)
            else:
                values["to_header"] = destination
                ratio = 0.0
                delivery = hout
                if "spray_temperature" in row:
                    hw = _liquid(row, key, "spray_temperature", pin)
                    hd = steam[destination].H() / _MW
                    if hw >= hd:
                        raise _option(key, "spray_temperature")
                    if hout > hd:
                        ratio = (hout - hd) / (hd - hw)
                        delivery = hd
                    values.update(spray_flow=flow * ratio, spray_enthalpy=hw)
                spray += flow * ratio
                outlet = flow * (1 + ratio)
                transfer(destination, outlet, delivery)
                values.update(delivered_flow=outlet, delivered_enthalpy=delivery)
        if kind != "users":
            owner[key] = balancing.get(key, source)
            lower = _number(row, key, "min_flow", default=0)
            upper = _number(row, key, "max_flow", low=lower) if "max_flow" in row else None
            fixed = None
            if "power" in row:
                if shaft is None or "flow" in row:
                    raise _option(key, "power")
                fixed = _number(row, key, "power") / shaft
            elif "flow" in row:
                fixed = _number(row, key, "flow")
            elif dispatch and kind == "vents":
                fixed = 0.0
            elif not dispatch and key not in balancing:
                raise DiagramError("missing_spec", target=key, spec="flow")
            if fixed is not None:
                if key in balancing:
                    raise _option(owner[key], "balance")
                if not lower <= fixed or (upper is not None and fixed > upper):
                    raise _range(owner[key], key, lower, upper)
            bounds[key] = lower, upper, fixed
        equipment[key] = dict(values, flow=flow)

    for key, row in drums.items():
        destination = _ref(row, key, "header", steam)
        pout = steam[destination].P
        hg = _flash(key, "header", P=pout, VF=1.0).H() / _MW
        hl = _flash(key, "header", P=pout, VF=0.0).H() / _MW
        inlet, inlet_energy = zero.copy(), zero.copy()
        for flow, h, pin in condensate[key]:
            if pout > pin:
                raise _option(key, "header")
            inlet += flow
            inlet_energy += flow * h
        # User returns are fixed. Mix all returns before flashing so cold
        # condensate absorbs part of the hotter returns' sensible heat.
        if inlet_energy[-1] > inlet[-1] * hg:
            raise _option(key, "header")
        vapour = constant * (max(0.0, inlet_energy[-1] - inlet[-1] * hl) / (hg - hl))
        liquid = inlet - vapour
        liquid_energy = inlet_energy - vapour * hg
        transfer(destination, vapour, hg)
        returns += liquid
        return_energy += liquid_energy
        equipment[key] = {"kind": "flash_drums", "header": destination, "flow": inlet, "inlet_energy": inlet_energy,
                          "steam_flow": vapour, "steam_enthalpy": hg, "return_flow": liquid,
                          "return_energy": liquid_energy}

    heating_steam = zero.copy()
    thermal_load = feed * (hf - hm) - (return_energy - returns * hm) - external_heat * constant
    if steam_header is not None:
        heating_enthalpy = steam[steam_header].H() / _MW
        if heating_enthalpy <= hm:
            raise _option(da, "steam_header")
        heating_steam = thermal_load / (heating_enthalpy - hm)
        transfer(steam_header, -heating_steam, heating_enthalpy)
    else:
        heating_enthalpy = 0.0
    makeup = feed - returns - heating_steam
    da_mass = makeup + returns + heating_steam - feed
    da_energy = makeup * hm + return_energy + heating_steam * heating_enthalpy + external_heat * constant - feed * hf
    equations = [(key, "mass", mass[key]) for key in headers]
    equations += [(key, "energy", (energy[key] - mass[key] * (steam[key].H() / _MW)) / 1e6)
                  for key in headers]
    if steam_header is None:
        equations.append((da, "energy", da_energy / 1e6))
    restrictions = [(da, "makeup_flow", makeup), (da, "steam_flow", heating_steam)]
    totals = {"power": power, "fuel_energy": fuel, "fuel_flow": fuel_mass, "makeup_flow": makeup + spray,
              "spray_flow": spray}
    solution, active, cost = _solve(request, dispatch, flows, bounds, owner, equations, restrictions, totals)

    def evaluate(form):
        return float(form @ solution) if isinstance(form, np.ndarray) else form

    result = {"ok": True, "issues": [], "equipment": {
        key: {field: evaluate(form) for field, form in values.items()} for key, values in equipment.items()
    }, "totals": {field: evaluate(form) for field, form in totals.items()}}
    for values in result["equipment"].values():
        if "spray_flow" in values:
            values["desuperheated"] = values["spray_flow"] > 0
        if values["kind"] == "flash_drums" and values["flow"] > 0:
            values["inlet_enthalpy"] = values["inlet_energy"] / values["flow"]
        if values["kind"] == "flash_drums" and values["return_flow"] > 0:
            values["condensate_enthalpy"] = values["return_energy"] / values["return_flow"]
    result["headers"] = {
        key: {"pressure": state.P, "temperature": state.T, "enthalpy": state.H() / _MW,
              "mass_residual": evaluate(mass[key]), "energy_residual": evaluate(energy[key])}
        for key, state in steam.items()
    }
    result["deaerator"] = {"feed_flow": evaluate(feed), "feed_enthalpy": hf, "makeup_enthalpy": hm,
                           "makeup_flow": evaluate(makeup), "return_flow": evaluate(returns),
                           "return_energy": evaluate(return_energy), "steam_flow": evaluate(heating_steam),
                           "steam_header": steam_header, "steam_enthalpy": heating_enthalpy if steam_header else None,
                           "heat_duty": external_heat, "mass_residual": evaluate(da_mass),
                           "energy_residual": evaluate(da_energy)}
    if dispatch:
        result.update(active_limits=active, **cost)
    return result


def _check_balances(equations, restrictions, solution):
    for target, kind, form in equations:
        residual = float(form @ solution)
        scale = max(1.0, float(np.abs(form) @ np.abs(solution)))
        if abs(residual) > 1e-8 * scale:
            raise DiagramError(f"{kind}_balance_open", target=target, percent=100 * abs(residual) / scale)
    for target, label, form in restrictions:
        if form @ solution < -1e-8:
            raise _range(target, label)


def _dispatch(request, seed, free, limits, equations, restrictions, totals):
    from scipy.optimize import linprog

    prices = request.get("prices")
    if not isinstance(prices, dict):
        raise _option("steam_network", "prices")
    fuel = _number(prices, "prices", "fuel")
    water = _number(prices, "prices", "water")
    buy = _number(prices, "prices", "buy_power")
    sell = _number(prices, "prices", "sell_power")
    demand = _number(request, "steam_network", "power_demand", default=0)
    fixed_cost = fuel * totals["fuel_energy"] + water * totals["makeup_flow"]
    net = -totals["power"].copy()
    net[-1] += demand
    best, cost = None, None
    if free:
        forms = np.array([form for _, _, form in equations])
        a_eq, b_eq = forms[:, free], -(forms @ seed)
        nonnegative = np.array([form for _, _, form in restrictions])
        # Purchase and sale occupy disjoint half-spaces with a common zero.
        # Two LPs also handle a sell price above the buy price without arbitrage.
        for sign, price in ((1, buy), (-1, sell)):
            objective = (fixed_cost + price * net)[free]
            objective /= max(np.max(np.abs(objective)), 1e-30)
            inequalities = np.vstack((nonnegative, sign * net / 1e6))
            lp = linprog(objective, A_eq=a_eq, b_eq=b_eq, A_ub=-inequalities[:, free],
                         b_ub=inequalities @ seed, bounds=limits, method="highs",
                         options={"primal_feasibility_tolerance": 1e-9})
            if lp.status == 2:
                continue
            if lp.status == 3:
                raise DiagramError("invalid_study", detail="steam dispatch cost is unbounded")
            if not lp.success:
                raise DiagramError("network_not_converged", iterations=int(lp.nit or 0))
            candidate = seed.copy()
            candidate[free] = lp.x
            candidate_cost = float(fixed_cost @ candidate + price * (net @ candidate))
            if best is None or candidate_cost < cost:
                best, cost = candidate, candidate_cost
        if best is None:
            # Minimise absolute balance violations to name an affected header
            # or deaerator even when equipment bounds prevent closure.
            identity = np.eye(len(b_eq))
            diagnosis = linprog(
                np.r_[np.zeros(len(free)), np.ones(2 * len(b_eq))],
                A_eq=np.column_stack((a_eq, identity, -identity)), b_eq=b_eq,
                A_ub=np.column_stack((-nonnegative[:, free], np.zeros((len(nonnegative), 2 * len(b_eq))))),
                b_ub=nonnegative @ seed, bounds=limits + [(0, None)] * (2 * len(b_eq)), method="highs",
            )
            if diagnosis.success:
                candidate = seed.copy()
                candidate[free] = diagnosis.x[:len(free)]
                _check_balances(equations, restrictions, candidate)
            else:
                candidate = seed.copy()
                candidate[free] = np.linalg.lstsq(a_eq, b_eq, rcond=None)[0]
                _check_balances(equations, restrictions, candidate)
            raise DiagramError("invalid_study", detail="steam dispatch has no feasible flow within its limits")
    else:
        best = seed
    exchange = float(net @ best)
    bought, sold = max(0.0, exchange), max(0.0, -exchange)
    return best, {"operating_cost": float(fixed_cost @ best) + buy * bought - sell * sold,
                  "bought_power": bought, "sold_power": sold}


def _solve(request, dispatch, flows, bounds, owner, equations, restrictions, totals):
    solution = np.zeros(len(flows) + 1)
    solution[-1] = 1.0
    free, limits = [], []
    for i, key in enumerate(flows):
        low, high, fixed = bounds[key]
        if fixed is not None or low == high:
            solution[i] = fixed if fixed is not None else low
        else:
            free.append(i)
            limits.append((low, high))
    cost = {}
    if dispatch:
        solution, cost = _dispatch(request, solution, free, limits, equations, restrictions, totals)
    elif free:
        # A choice of balancing elements normally determines the flows by
        # mass alone. Use energy rows too if the mass equations are dependent.
        for rows in ([form for _, kind, form in equations if kind == "mass"],
                     [form for _, _, form in equations]):
            matrix = np.array(rows)
            candidate, _, rank, _ = np.linalg.lstsq(matrix[:, free], -(matrix @ solution), rcond=None)
            if rank == len(free):
                break
        if rank != len(free):
            raise _option(owner[flows[free[0]]], "balance")
        solution[free] = candidate
    active = {}
    for i, key in enumerate(flows):
        low, high, fixed = bounds[key]
        value = solution[i]
        if value < low - 1e-8 or (high is not None and value > high + 1e-8):
            raise _range(owner[key], key, low, high)
        solution[i] = np.clip(value, low, high if high is not None else np.inf)
        labels = []
        if fixed is not None:
            labels.append("fixed")
        if math.isclose(value, low, rel_tol=1e-8, abs_tol=1e-8):
            labels.append("min_flow")
        if high is not None and math.isclose(value, high, rel_tol=1e-8, abs_tol=1e-8):
            labels.append("max_flow")
        if labels:
            active[key] = labels
    _check_balances(equations, restrictions, solution)
    return solution, active, cost


def _run(request, dispatch):
    try:
        result = _balances(request, dispatch)
        json.dumps(result, allow_nan=False)
        return result
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except (ArithmeticError, ValueError, np.linalg.LinAlgError):
        code, params = "out_of_range", {"target": "steam_network", "spec": "numerical range",
                                        "min": None, "max": None}
    return {"ok": False, "issues": [{"severity": "error", "code": code, "message_key": f"issues.{code}",
                                     "target": {"kind": "thermo", "id": None}, "params": params}]}


def steam_network(request: dict) -> dict:
    """Balance specified steam equipment and the selected element on each header."""
    return _run(request, dispatch=False)


def optimise_steam_network(request: dict) -> dict:
    """Find the lowest-cost feasible dispatch and report active equipment limits."""
    return _run(request, dispatch=True)
