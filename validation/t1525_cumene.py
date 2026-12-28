"""Reproduce frozen D972 from WVU Unit 800, Tables 1–2 and Appendix 2."""

import json
import math
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq

from opd_engine.adapters import correlations, formation
from opd_engine.adapters.kinetics import R_GAS, parse_rate_laws, rates
from opd_engine.adapters.steam import SteamFlasher
from opd_engine.models import Component
from opd_engine.packed_bed import packed_bed


PROJECT = Path(__file__).resolve().parents[1] / "examples/cumene-unit-800-validation.opd.json"
FEED = np.array([107.89, 8.06, 205.27, 0.94, 0]) / 3.6  # mol/s
LENGTH, VOLUME, DENSITY = 6.0, 6.50, 1000.0
TUBE_VOLUME = 234 * math.pi / 4 * 0.0762**2 * LENGTH
INLET, COOLANT, UA = 623.15, 527.15, 65.0 * 342.0
P_IN, P_OUT = 3_075_000.0, 3_025_000.0
P_MID = (P_IN + P_OUT) / 2
PRINTED = np.array([100 * (107.89 - 8.86) / 107.89, 94.39, 2.79, 350., 9840.])
LIMITS = np.array([2., .04 * 94.39 + .005, .10 * 2.79 + .005, 5., .07 * 9840.])


class Bed:
    def __init__(self):
        project = json.loads(PROJECT.read_text(encoding="utf-8"))
        components = [Component(**row) for row in project["components"]]
        self.ids = [component.id for component in components]
        constants, props = correlations.property_data(components)
        formation.correct(constants, [component.cas for component in components])
        self.heats = np.array(constants.Hfgs, dtype=float)
        self.mass = FEED @ np.array(constants.MWs) / 1000
        self.cp = props.HeatCapacityGases
        self.reactions = [
            {"stoichiometry": {**{key: -1 for key in orders}, product: 1},
             "orders": orders, "per": "catalyst_mass",
             # L²/(g mol s) to m⁶/(kg mol s), kcal/mol to J/mol.
             "k0": k0 * 1e-3, "Ea": energy * 4184}
            for orders, product, k0, energy in [
                ({"propylene": 1, "benzene": 1}, "cumene", 3.5e4, 24.90),
                ({"propylene": 1, "cumene": 1}, "pdipb", 2.9e6, 35.08),
            ]
        ]
        self.laws = parse_rate_laws(self.reactions, self.ids)
        self.nu = np.array([law.stoichiometry for law in self.laws])
        self.fixed_cp = FEED @ self.capacities(650.15) / FEED.sum()
        self.fixed_heats = self.nu @ self.enthalpies(650.15)

    def capacities(self, temperature):
        return np.array([cp.T_dependent_property(temperature) for cp in self.cp])

    def enthalpies(self, temperature):
        return self.heats + np.array([
            cp.T_dependent_property_integral(formation.T_REF, temperature) for cp in self.cp
        ])

    def standalone(self, volume=VOLUME, inlet=INLET, coolant=COOLANT, ua=UA,
                   *, tight=False, constant=False):
        def rhs(position, state):
            extents, temperature = state[:2], state[2]
            flows = FEED + extents @ self.nu
            total = flows.sum()
            pressure = P_MID if constant else P_IN + (P_OUT - P_IN) * position / LENGTH
            extent_rates = volume / LENGTH * np.array(rates(
                self.laws, temperature, pressure, list(flows / total),
                R_GAS * temperature / pressure, DENSITY))
            wall = ua / LENGTH * (temperature - coolant)
            heats = self.fixed_heats if constant else self.nu @ self.enthalpies(temperature)
            capacity = total * self.fixed_cp if constant else flows @ self.capacities(temperature)
            return [*extent_rates, (-heats @ extent_rates - wall) / capacity, wall]

        tol = 1e-11 if tight else 1e-9
        sol = solve_ivp(rhs, (0, LENGTH), [0, 0, inlet, 0], method="DOP853",
                        dense_output=True, rtol=tol, atol=tol / 10,
                        max_step=LENGTH / (160 if tight else 40))
        if not sol.success:
            raise RuntimeError(sol.message)
        candidates = [0., LENGTH]
        slopes = [rhs(x, y)[2] for x, y in zip(sol.t, sol.y.T)]
        for a, b, left, right in zip(sol.t, sol.t[1:], slopes, slopes[1:]):
            if left > 0 >= right:
                candidates.append(brentq(lambda x: rhs(x, sol.sol(x))[2], a, b))
        peak = max(candidates, key=lambda x: sol.sol(x)[2])
        end = sol.y[:, -1]
        return result(FEED + end[:2] @ self.nu, end[2], end[3], peak, sol.sol(peak)[2],
                      coolant, ua)

    def native(self, volume=VOLUME, inlet=INLET, coolant=COOLANT, ua=UA):
        # Aggregate tube area preserves inventory, bed rates and residence time.
        # The required Ergun-only fields are inactive with pressure_drop=False.
        request = {
            "length": LENGTH, "diameter": math.sqrt(4 * volume / (math.pi * LENGTH)),
            "particle_diameter": 0.01, "voidage": 0.5, "viscosity": 1e-5,
            "temperature": inlet, "pressure": P_MID, "pressure_drop": False,
            "mass_flow": self.mass, "molar_cp": self.fixed_cp,
            "inlet_flows": dict(zip(self.ids, map(float, FEED))), "catalyst_density": DENSITY,
            "coolant": {"temperature": coolant, "ua_per_length": ua / LENGTH},
            "reactions": [dict(reaction, heat_of_reaction=float(heat))
                          for reaction, heat in zip(self.reactions, self.fixed_heats)],
        }
        run = packed_bed(request)
        if not run["ok"]:
            raise RuntimeError(run["issues"])
        profile = run["profiles"]
        temperature = profile["temperature"]
        wall = CubicSpline(profile["position"], np.array(temperature) - coolant)
        duty = ua / LENGTH * wall.integrate(0, LENGTH)
        outlet = np.array([profile["flows"][key][-1] for key in self.ids])
        peak = run["hot_spot"]
        return result(outlet, temperature[-1], duty, peak["position"], peak["temperature"],
                      coolant, ua)


def result(flows, temperature, heat, peak, peak_temperature, coolant, ua):
    return {
        "values": [100 * (1 - flows[0] / FEED[0]), flows[3] * 3.6, flows[4] * 3.6,
                   temperature - 273.15, heat * .0036],
        "outlet_kmol_h": list(flows * 3.6),
        "peak_m": peak, "peak_C": peak_temperature - 273.15,
        "mean_C": coolant + heat / ua - 273.15,
    }


def condenser_checks():
    steam = SteamFlasher()
    inlet = steam.flash(T=303.15, P=516_000).liquid0.enthalpy_mass
    outlet = steam.flash(T=318.15, P=496_000).liquid0.enthalpy_mass
    return [(outlet - inlet) * flow / 1000 for flow in (85.88, 87.50)]


def main():
    bed = Bed()
    report = {}
    for name, run in [("standalone", bed.standalone), ("native", bed.native)]:
        base = run()
        values = np.array(base["values"])
        report[name] = {**base, "passes": list(map(bool, abs(values - PRINTED) <= LIMITS)),
                        "sensitivities": {}}
        for label, inputs in [
            ("tube volume", {"volume": TUBE_VOLUME}),
            ("inlet -1 K", {"inlet": INLET - 1}), ("inlet +1 K", {"inlet": INLET + 1}),
            ("coolant -1 K", {"coolant": COOLANT - 1}), ("coolant +1 K", {"coolant": COOLANT + 1}),
            ("UA -5%", {"ua": UA * .95}), ("UA +5%", {"ua": UA * 1.05}),
        ]:
            try:
                trial = run(**inputs)
                trial["delta"] = list(np.array(trial["values"]) - values)
            except RuntimeError as error:
                trial = {"error": str(error)}
            report[name]["sensitivities"][label] = trial
    report["tight_standalone"] = bed.standalone(tight=True)
    report["tight_native_equations"] = bed.standalone(tight=True, constant=True)
    report["condensers_MJ_h"] = condenser_checks()
    steam = SteamFlasher()
    feedwater = steam.flash(T=363.15, P=4_237_000).liquid0.enthalpy_mass
    saturated = steam.flash(P=4_237_000, VF=1)
    report["reactor_saturated_steam_diagnostic_MJ_h"] = (
        (saturated.gas.enthalpy_mass - feedwater) * 4.06 / 1000)
    report["fixed_native_properties"] = [bed.fixed_cp, *bed.fixed_heats]
    printed_outlet = np.array([8.86, 8.06, 108.96, 94.39, 2.79]) / 3.6
    report["printed_endpoints_ideal_gas_heat_removed_MJ_h"] = (
        (FEED - printed_outlet) @ bed.enthalpies(INLET) * .0036)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
