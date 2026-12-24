"""Polymerization kinetics and molecular-weight distribution (T412, T413), all quantities in SI.

    {"service": "radical", "monomer": "own" | name in MONOMERS, "temperature", "time", "monomer_concentration", "initiator_concentration",
     "propagation_factor", "propagation_energy" (own monomer), "decomposition_rate" k_d, "efficiency" f, "termination_rate" k_t,
     "disproportionation" share of the terminations, "transfer_monomer" C_M, "transfer_agent" C_S, "agent_concentration", "molar_mass"}
    {"service": "step", "time", "rate" k, "group_concentration" C0, "molar_mass" of one repeat unit}

Free-radical polymerization in a batch of constant volume and temperature, with the usual mechanism (e.g. Odian,
Principles of Polymerization, ch. 3; IUPAC's convention for k_t):

    I → 2 R·             R_i = 2 f k_d I
    R_n + M → R_(n+1)    k_p
    R_n + R_m → dead     radicals vanish at 2 k_t R², a share δ by disproportionation, the rest by combination
    R_n + M, S → dead    C_M k_p, C_S k_p, and a new radical

Quasi-steady radicals, R = √(f k_d I/k_t); long chains, so that monomer goes into propagation only. The chain grows
with probability α = k_p M/(k_p M + C_M k_p M + C_S k_p S + 2 k_t R). Moments of the live chains:
λ0 = R, λ1 = R/(1 − α), λ2 = R (1 + α)/(1 − α)². The dead chains collect

    dμ0/dt = t_r λ0 + k_t R² (1 + δ),   dμ1/dt = (t_r + 2 k_t R) λ1,
    dμ2/dt = (t_r + 2 k_t R δ) λ2 + 2 k_t (1 − δ)(λ2 λ0 + λ1²),   t_r = C_M k_p M + C_S k_p S

and the distribution is the sum over time of the instantaneous ones: Flory's (1 − α) α^(n−1) for transfer and
disproportionation and (n − 1)(1 − α)² α^(n−2) for combination. The rate constants do not change with conversion: there is no
gel effect, so results above about 20 % conversion in bulk are too low in rate and in molar mass.

Step growth: A–B monomers with equal reactivity of all groups, second order without outside catalyst change:
X_n = 1 + k C0 t = 1/(1 − p), M_w/M_n = 1 + p, weight fraction n p^(n−1) (1 − p)² (Flory, 1936).

k_p of MONOMERS: IUPAC benchmark values from pulsed-laser polymerization as listed in table 1 of D'hooge et al.,
Polymers 7 (2015) 1789–1819 (CC BY), with their temperature range. Other constants are the user's.
"""

from __future__ import annotations

import math
from typing import Any

from .core import Problem, answer, choice, known, note, number, q, warning

R_GAS = 8.314462618
# name: (lg A with A in L/(mol s), Ea in kJ/mol, lowest and highest temperature in °C, molar mass in kg/mol)
MONOMERS = {
    "styrene": (7.63, 32.5, -12, 93, 0.10415), "methyl_methacrylate": (6.43, 22.4, -1, 90, 0.10012), "vinyl_acetate": (7.17, 20.7, 10, 60, 0.08609),
    "methyl_acrylate": (7.15, 17.3, -28, 60, 0.08609), "butyl_acrylate": (7.36, 18.1, 10, 70, 0.12817), "acrylonitrile": (6.25, 15.4, 2, 76, 0.05306),
}
_RADICAL = ("monomer", "temperature", "time", "monomer_concentration", "initiator_concentration", "propagation_factor", "propagation_energy", "decomposition_rate", "efficiency", "termination_rate",
            "disproportionation", "transfer_monomer", "transfer_agent", "agent_concentration", "molar_mass")
_STEP = ("time", "rate", "group_concentration", "molar_mass")
_STEPS = 400
_LENGTHS = 121


def _grid(low: float, high: float, n: int) -> list[float]:
    return [low * (high / low) ** (k / (n - 1)) for k in range(n)]


def moments_of_growth(alpha: float, radicals: float, transfer: float, stop: float, share: float) -> tuple[float, float, float]:
    """Rates of the first three moments of the dead chains; `stop` is 2 k_t R, `transfer` t_r."""
    rest = 1 - alpha
    l0, l1, l2 = radicals, radicals / rest, radicals * (1 + alpha) / rest**2
    kt = stop / (2 * radicals) if radicals else 0.0
    return (transfer * l0 + kt * l0**2 * (1 + share), (transfer + stop) * l1, (transfer + stop * share) * l2 + 2 * kt * (1 - share) * (l2 * l0 + l1**2))


def _radical(request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np
    from scipy.integrate import solve_ivp

    g = {name: number(request, name) for name in ("temperature", "time", "monomer_concentration", "initiator_concentration", "decomposition_rate", "termination_rate")}
    g.update({name: number(request, name, 0.0, closed=True) for name in ("transfer_monomer", "transfer_agent", "agent_concentration")},
             efficiency=number(request, "efficiency", 0.6, high=1.0), disproportionation=number(request, "disproportionation", 0.0, high=1.0, closed=True))
    issues, name = [], choice(request, "monomer", ("own", *MONOMERS), "own")
    if name == "own":
        kp = number(request, "propagation_factor") * math.exp(-number(request, "propagation_energy", 0.0, closed=True) / (R_GAS * g["temperature"]))
        unit_mass = number(request, "molar_mass")
    else:
        lg, energy, low, high, unit_mass = MONOMERS[name]
        kp = 10**lg / 1000 * math.exp(-energy * 1000 / (R_GAS * g["temperature"]))
        if not low <= g["temperature"] - 273.15 <= high:
            issues.append(warning("polymer_temperature_range", low=low + 273.15, high=high + 273.15))
    f, kd, kt, share, M0, I0 = g["efficiency"], g["decomposition_rate"], g["termination_rate"], g["disproportionation"], g["monomer_concentration"], g["initiator_concentration"]

    def state(M: float, initiator: float, agent: float) -> tuple[float, float, float, float]:
        radicals = math.sqrt(f * kd * max(initiator, 0.0) / kt)
        transfer = kp * (g["transfer_monomer"] * M + g["transfer_agent"] * agent)
        stop = 2 * kt * radicals
        return kp * M / (kp * M + transfer + stop), radicals, transfer, stop

    def rhs(_: float, y: Any) -> list[float]:
        M, agent = max(y[0], 0.0), max(y[1], 0.0)
        alpha, radicals, transfer, stop = state(M, I0 * math.exp(-kd * _), agent)
        return [-kp * M * radicals, -g["transfer_agent"] * kp * agent * radicals, *moments_of_growth(alpha, radicals, transfer, stop, share)]

    # equal steps in the initiator's own time, so that the sums also hold for long times
    ends = [-math.log1p(-(1 - math.exp(-kd * g["time"])) * k / _STEPS) / kd for k in range(_STEPS + 1)]
    sol = solve_ivp(rhs, (0.0, ends[-1]), [M0, g["agent_concentration"], 0.0, 0.0, 0.0], method="LSODA", t_eval=ends, rtol=1e-9, atol=[1e-9 * M0, 1e-9, 1e-14 * M0, 1e-10 * M0, 1e-8 * M0])
    if not sol.success:
        raise Problem("calculation_failed", detail=str(sol.message))
    M, agent, mu0, mu1, mu2 = sol.y
    conversion = 1 - float(M[-1]) / M0
    if mu0[-1] <= 0 or conversion <= 0:
        raise Problem("polymer_none")
    number_length, weight_length = float(mu1[-1] / mu0[-1]), float(mu2[-1] / mu1[-1])
    if number_length < 20:
        issues.append(warning("polymer_short_chains", length=round(number_length, 1)))
    if conversion > 0.2:
        issues.append(warning("polymer_gel_effect", percent=round(100 * conversion)))
    lengths = np.array(_grid(1.0, max(30 * weight_length, 100.0), _LENGTHS))
    weight = np.zeros(_LENGTHS)
    for k in range(_STEPS):  # middle of each step
        t = (ends[k] + ends[k + 1]) / 2
        alpha, radicals, transfer, stop = state(float(M[k] + M[k + 1]) / 2, I0 * math.exp(-kd * t), float(agent[k] + agent[k + 1]) / 2)
        rest, log_a = 1 - alpha, math.log(alpha)
        single = (transfer + stop * share) * radicals * rest * np.exp((lengths - 1) * log_a)
        double = stop / 2 * (1 - share) * radicals * rest**2 * np.maximum(lengths - 1, 0) * np.exp((lengths - 2) * log_a)
        weight += lengths * (single + double) * (ends[k + 1] - ends[k])
    values = {
        "conversion": q(conversion, "1"), "number_average_mass": q(number_length * unit_mass, "kg/mol"), "weight_average_mass": q(weight_length * unit_mass, "kg/mol"),
        "dispersity": q(weight_length / number_length, "1"), "number_length": q(number_length, "1"), "weight_length": q(weight_length, "1"),
        "propagation_rate": q(kp, "m3/mol/s"), "radical_concentration": q(state(M0, I0, g["agent_concentration"])[1], "mol/m3"), "initiator_left": q(math.exp(-kd * g["time"]), "1"),
        "polymer_mass": q((M0 - float(M[-1])) * unit_mass, "kg/m3")}
    return _shape(values, issues, lengths, weight / float(mu1[-1]), unit_mass, {
        "time": {"unit": "s", "values": [float(t) for t in ends[::10]]}, "conversion_curve": {"unit": "1", "values": [1 - float(m) / M0 for m in M[::10]]}})


def _step(request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np

    time, rate, groups, unit_mass = (number(request, name) for name in _STEP)
    p = rate * groups * time / (1 + rate * groups * time)
    length, weight_length = 1 / (1 - p), (1 + p) / (1 - p)
    lengths = np.array(_grid(1.0, max(30 * weight_length, 100.0), _LENGTHS))
    issues = [note("polymer_short_chains", length=round(length, 1))] if length < 20 else []
    times = [time * k / 40 for k in range(41)]
    return _shape({
        "conversion": q(p, "1"), "number_average_mass": q(length * unit_mass, "kg/mol"), "weight_average_mass": q(weight_length * unit_mass, "kg/mol"),
        "dispersity": q(1 + p, "1"), "number_length": q(length, "1"), "weight_length": q(weight_length, "1")}, issues, lengths, lengths * np.exp((lengths - 1) * math.log(p)) * (1 - p) ** 2, unit_mass, {
        "time": {"unit": "s", "values": times}, "conversion_curve": {"unit": "1", "values": [rate * groups * t / (1 + rate * groups * t) for t in times]}})


def _shape(values, issues, lengths, weight, unit_mass, columns) -> dict[str, Any]:
    """`weight` is the weight fraction per unit of chain length; the curve is dw/d(log10 M), as size-exclusion chromatography shows it."""
    return answer(values, issues, {**columns, "chain_log_mass": {"unit": "1", "values": [math.log10(n * unit_mass * 1000) for n in lengths]},
                                   "distribution": {"unit": "1", "values": [float(n * w * math.log(10)) for n, w in zip(lengths, weight)]}})


def polymerization(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    service = choice(request, "service", ("radical", "step"))
    known(request, ["service", *(_RADICAL if service == "radical" else _STEP)])
    return _radical(request) if service == "radical" else _step(request)
