"""rate_based_column: absorber, stripper or distillation column from transfer rates (T379, T380, T381, T384, T385, T387).

The unit takes the feeds, condenser, reboiler and specifications of `stage_column` (`stage_columns.py`), but its stages are real trays or
slices of packing, solved by `rate_stage.py` with film equations for mass and heat. `internals`:

trays
    Transfer units of the AIChE method for sieve trays (`mass_transfer.sieve_tray`). The liquid of a tray is mixed, the vapour rises
    through it in plug flow: a gas film with N_G units over the height transfers V(e^N_G − 1)(y_out − y^I).
random
    Onda, Takeuchi and Okumoto (`mass_transfer.onda`), from the nominal size and the critical surface tension of the material.
structured
    Bravo, Rocha and Fair (`mass_transfer.structured`), from the geometry of the corrugations.

`number_of_stages` counts the trays or the slices, each `stage_packing_height` high, plus condenser and reboiler. Take slices
low enough that twice as many change little; the packed height is their sum.
Heat transfer follows from mass transfer by the Chilton–Colburn analogy in the vapour (h = k c C_p Le^⅔) and by penetration
theory in the liquid (Le^½). With `pressure_profile` = calculated the pressure drop of `hydraulics.py` is included.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ..calc.core import Problem
from ..hydraulics import phase_row, weir_length
from ..mass_transfer import _ASSOCIATION, diffusion_volume, gas_diffusion, liquid_diffusion, onda, sheet_wetted_share, sieve_tray, structured
from ..rate_stage import Transfer, solve_rates
from .stage_columns import _solve

_NEEDED = {"trays": (), "random": ("stage_packing_height", "packing_area", "packing_size"),
           "structured": ("stage_packing_height", "packing_area", "voidage", "corrugation_height", "corrugation_base")}
_DROP = ("voidage", "packing_area", "packing_c1", "packing_c2", "packing_c3")


def verify(u: Any, ins: dict[str, str], outs: dict[str, str]) -> list[tuple[str, dict[str, Any]]]:
    kind = u.options.get("internals", "trays")
    needed = [*_NEEDED.get(kind, ()), *(_DROP if kind != "trays" and u.options.get("pressure_profile") == "calculated" else ())]
    return [("missing_spec", {"spec": n}) for n in dict.fromkeys(needed) if n not in u.specs]


def _components(fs: Any, th: Any) -> list[dict[str, float]]:
    out = []
    for i in range(len(th.ids)):
        volume = diffusion_volume(str(th.cas[i]), th.constants.atomss[i], th.constants.smiless[i])
        if volume is None or not th.constants.Vcs[i]:
            raise Problem("rate_diffusion", component=fs.components[i].name)
        out.append({"mass": th.constants.MWs[i] / 1000, "volume": volume, "critical_volume": th.constants.Vcs[i],
                    "association": _ASSOCIATION.get(str(th.cas[i]), 1.0)})
    return out


def _mean(values: Any, z: Any) -> float:
    """Mean over the pairs of components, each weighted with the product of its mole fractions."""
    weights = np.outer(z, z) + 1e-12
    np.fill_diagonal(weights, 0.0)
    return float((weights * values).sum() / weights.sum())


def transfer_model(fs: Any, th: Any, v: dict[str, Any], pressures: list[float]) -> Any:
    data, c = _components(fs, th), len(th.ids)
    section = math.pi / 4 * v["column_diameter"] ** 2
    active = section * (1 - 2 * v["downcomer_area_fraction"])
    weir = weir_length(v["downcomer_area_fraction"])
    path = v["column_diameter"] * math.sqrt(1 - weir**2)
    kind = v["internals"]
    masses = np.array([d["mass"] for d in data])

    def transfer(j: int, T_gas: float, T_liquid: float, x: Any, y: Any, L: float, V: float) -> Transfer:
        P, xs, ys = pressures[j], [float(a) for a in x], [float(a) for a in y]
        T = 0.5 * (T_gas + T_liquid)
        try:
            row = phase_row(fs, th, T, P, xs, ys, L, V)
            wx, wy = ([float(a) for a in z * masses / (z @ masses)] for z in (x, y))
            conduct_l = th.props.ThermalConductivityLiquidMixture.mixture_property(T, P, xs, wx)
            conduct_v = th.props.ThermalConductivityGasMixture.mixture_property(T, P, ys, wy)
            heat_l, heat_v = (float(phase.to(T=T + 0.5, P=P, zs=z).H() - phase.to(T=T - 0.5, P=P, zs=z).H())
                              for phase, z in ((th.flasher.liquid, xs), (th.flasher.gas, ys)))
            if not min(conduct_l, conduct_v, heat_l, heat_v) > 0:
                raise ValueError("invalid property")
        except Exception as exc:  # noqa: BLE001 - any missing property stops the calculation
            raise Problem("hydraulics_properties", stage=j + 1) from exc
        c_v, c_l = row["rho_v"] / row["mass_v"], row["rho_l"] / row["mass_l"]
        G, F = row["vapor"] / section, row["liquid"] / section
        gas, liquid, D_v, D_l = (np.ones((c, c)) for _ in range(4))
        for i in range(c):
            for k in range(i + 1, c):
                a, b = data[i], data[k]
                share = (x[i] + 1e-15) / (x[i] + x[k] + 2e-15)
                D_v[i, k] = D_v[k, i] = gas_diffusion(T, P, a["mass"], b["mass"], a["volume"], b["volume"])
                D_l[i, k] = D_l[k, i] = (liquid_diffusion(T, row["mu_l"], b["mass"], b["association"], a["critical_volume"]) ** (1 - share)
                                        * liquid_diffusion(T, row["mu_l"], a["mass"], a["association"], b["critical_volume"]) ** share)
                properties = row["rho_v"], row["mu_v"], D_v[i, k]
                if kind == "trays":
                    n_v, n_l = sieve_tray(row["vapor"] / row["rho_v"] / active, row["liquid"] / row["rho_l"], active / path, path, v["weir_height"], *properties, D_l[i, k])
                    if min(n_v, n_l) <= 0:
                        raise Problem("rate_transfer_range", stage=j + 1)
                    gas[i, k], liquid[i, k] = n_v, n_l
                else:
                    if kind == "random":
                        wetted, k_l, k_v = onda(F, G, row["rho_l"], row["mu_l"], row["sigma"], D_l[i, k], *properties, v["packing_area"], v["packing_size"], v["critical_tension"])
                    else:
                        effective = v["wetted_share"]
                        if effective is None and v["packing_surface"] != "gauze":
                            effective = sheet_wetted_share(F / row["rho_l"], row["rho_l"], row["sigma"], v["packing_area"], v["packing_surface"] == "plastic")
                        wetted, k_l, k_v = structured(F, G, row["rho_l"], row["mu_l"], D_l[i, k], *properties, v["corrugation_height"], v["corrugation_base"],
                                                      v["corrugation_angle"], v["voidage"], v["packing_area"], effective)
                    if wetted <= 0:
                        raise Problem("rate_transfer_range", stage=j + 1)
                    surface = wetted * section * v["stage_packing_height"]
                    gas[i, k], liquid[i, k] = k_v * c_v * surface, k_l * c_l * surface
                gas[k, i], liquid[k, i] = gas[i, k], liquid[i, k]
        lewis_v, lewis_l = conduct_v / (c_v * heat_v * _mean(D_v, y)), conduct_l / (c_l * heat_l * _mean(D_l, x))
        h_v, h_l = _mean(gas, y) * lewis_v ** (2 / 3), _mean(liquid, x) * math.sqrt(lewis_l)
        if kind == "trays":
            gas, liquid, h_v, h_l = V * np.expm1(np.minimum(gas, 12.0)), L * liquid, V * math.expm1(min(h_v, 12.0)), L * h_l
        return Transfer(gas, liquid, h_v * heat_v, h_l * heat_l)

    return transfer


def rate_based_column(u, v, inlets, outs, th, fs):
    trays = v["internals"] == "trays"
    v = {**v, "pressure_profile": "given" if v["pressure_profile"] == "given" else "trays" if trays else "packing"}

    def solver(th, feeds, pressures, specs, *, react=None, nu=None, start=None):
        return solve_rates(th, feeds, pressures, specs, transfer_model(fs, th, v, pressures), plug=0.0 if trays else 0.5, start=start)

    states, results, _ = _solve(u, v, inlets, th, fs, solver=solver)
    return states, results
