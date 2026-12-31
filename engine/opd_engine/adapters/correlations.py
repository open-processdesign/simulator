"""Pure-component property correlations of database components (T186).

`thermo` picks one correlation per property from a fixed list. These choices are corrected:

- choices that contradict other data or the normal boiling point (`data/correlation_methods.py`);
- estimated vapour pressures: the Ambrose–Walton equation (Pure Appl. Chem. 61 (1989) 1395) with an
  acentric factor that gives 1 atm at the normal boiling point;
- vapour pressures measured only far below the boiling point: one DIPPR 101 equation through the
  data, the boiling point and the critical point, because extrapolation can be wrong by a factor;
- heat capacities of gases above the range of their equation of state (`_hot_gas_heat_capacity`);
- the estimating methods below. Compared with data for the components that have both, the new ones
  have a clearly smaller median error.

Measurements of the NIST ThermoML archive come before these (`data/property_fits.py`, T371-T376): a
vapour pressure equation fitted to them, or for the other liquid properties the method above times
a ratio that depends on temperature.

A document can also bring its own equation for a property (`Component.correlations`), which comes
before everything else. The equations are the common ones of handbooks: DIPPR 100 to 127, Antoine
and Wagner. `overview` lists what is used, for display.
"""

from __future__ import annotations

import math
from typing import Any

from chemicals.elements import simple_formula_parser
from thermo import ChemicalConstantsPackage, chemical_package

from ..data.correlation_methods import AMBROSE_WALTON_OMEGA, DIPPR101, METHODS
from ..data.critical_points import BOILING, CRITICAL
from ..data.gas_heat_capacity import NASA_GAS
from ..data.property_fits import RATIOS, VAPOR_PRESSURES
from ..models import Component, PropertyCorrelation
from .petroleum import component_packages

MEASURED = "THERMOML"
# property: (first choice of thermo, better estimate), median errors against data from 0.7 Tb to 0.8 Tc
_ESTIMATES = {
    "HeatCapacityLiquids": ("DADGOSTAR_SHAW", "ROWLINSON_POLING"),  # 10 % → 2 %
    "ThermalConductivityGases": ("GHARAGHEIZI_G", "DIPPR_9B"),  # 11 % → 5 %
    "EnthalpyVaporizations": ("MORGAN_KOBAYASHI", "RIEDEL"),  # 2.7 % → 1.6 %
}
_R_NASA = 8.314510  # J/(mol K), the gas constant of NASA TM-4513
# Ambrose–Walton: ln(P/Pc) = Σ (a + ω b + ω² c) τ^n / Tr with n = 1, 1.5, 2.5, 5, a Wagner equation.
_AMBROSE_WALTON = ((-5.97616, -5.03365, -0.64771), (1.29874, 1.11505, 2.41539),
                   (-0.60394, -5.41217, -4.26979), (-1.06841, -7.46628, 3.25259))


def _critical_points() -> None:
    """Let `thermo` read the corrected critical and boiling points, from which it builds everything else."""
    boiling = chemical_package.Tb
    chemical_package.Tb = lambda cas, **options: BOILING[cas] if cas in BOILING and not options else boiling(cas, **options)
    for place, name in enumerate(("Tc", "Pc", "omega")):
        original = getattr(chemical_package, name)

        def lookup(cas: str, _original: Any = original, _place: int = place, **options: Any) -> Any:
            return CRITICAL[cas][_place] if cas in CRITICAL and not options else _original(cas, **options)

        setattr(chemical_package, name, lookup)


_critical_points()


def property_data(components: list[Component], measured: bool = True) -> tuple[Any, Any]:
    """Constants and correlations of the components of a document; without `measured`, as before the
    corrections to the ThermoML measurements (for the script that fits these)."""
    cas = [c.cas for c in components]
    if None in cas:
        constants, props = component_packages(components)
    else:
        constants, props = ChemicalConstantsPackage.from_IDs(cas)
    correct(constants, props, cas, measured)
    apply_entered(components, constants, props)
    for cas_number, pressure in zip(cas, props.VaporPressures):
        if cas_number == "106-98-9" and pressure.method == "HEOS_FIT":
            # The default upper extrapolation turns downward past the 1-butene
            # critical point and introduces a spurious liquid in Raoult flashes.
            # Continue with the library's endpoint value and slope (Antoine AB).
            pressure.extrapolation = "AntoineAB|AntoineAB"
    return constants, props


def correct(constants: Any, props: Any, cas_numbers: list[str | None], measured: bool = True) -> None:
    """Set the methods of a `PropertyCorrelationsPackage`."""
    for k, cas in enumerate(cas_numbers):
        if not cas:
            continue
        organic = {"C", "H"} <= set(simple_formula_parser(constants.formulas[k] or ""))
        gas, liquid = props.HeatCapacityGases[k], props.HeatCapacityLiquids[k]
        if not organic and gas.method == "LASTOVKA_SHAW" and "CRCSTD" in gas.all_methods:
            gas.method = "CRCSTD"  # the estimate is for organic compounds: 2 to 4 times too high for halides
        _hot_gas_heat_capacity(gas, cas)
        if cas in AMBROSE_WALTON_OMEGA:
            w, Tc = AMBROSE_WALTON_OMEGA[cas], constants.Tcs[k]
            a, b, c, d = (p0 + w * p1 + w * w * p2 for p0, p1, p2 in _AMBROSE_WALTON)
            props.VaporPressures[k].add_correlation(name="AMBROSE_WALTON_TB", model="Wagner2,5", Tmin=0.4 * Tc, Tmax=Tc,
                                                    Tc=Tc, Pc=constants.Pcs[k], a=a, b=b, c=c, d=d)
            props.VaporPressures[k].method = "AMBROSE_WALTON_TB"
        elif cas in DIPPR101:
            T_min, T_max, A, B, C, D = DIPPR101[cas]
            props.VaporPressures[k].add_correlation(name="DIPPR101_JOINED", model="DIPPR101", Tmin=T_min, Tmax=T_max,
                                                    A=A, B=B, C=C, D=D, E=6.0)
            props.VaporPressures[k].method = "DIPPR101_JOINED"
        for name in {*METHODS, *_ESTIMATES}:
            correlation = getattr(props, name)[k]
            method = METHODS.get(name, {}).get(cas)
            if method is None and name == "HeatCapacityLiquids" and not organic and correlation.method == "DADGOSTAR_SHAW":
                method = _other_liquid_heat_capacity(gas, liquid)
            elif method is None and organic and name in _ESTIMATES and correlation.method == _ESTIMATES[name][0]:
                method = _ESTIMATES[name][1]
            if method in correlation.all_methods:
                correlation.method = method
        if measured:
            _measured(props, k, cas)


def _measured(props: Any, k: int, cas: str) -> None:
    if cas in VAPOR_PRESSURES:
        T_min, T_max, A, B, C, D = VAPOR_PRESSURES[cas][0]
        props.VaporPressures[k].add_correlation(name=MEASURED, model="DIPPR101", Tmin=T_min, Tmax=T_max, A=A, B=B, C=C, D=D, E=6.0)
        props.VaporPressures[k].method = MEASURED
    for name, fits in RATIOS.items():
        if cas in fits:
            target = getattr(props, name)[k]
            low, high = target.T_limits[target.method]
            T_min, T_max = fits[cas][0][:2]
            target.add_method(_scaled(target, target.method, fits[cas][0]), Tmin=min(low, T_min), Tmax=max(high, T_max), name=MEASURED)
            target.method = MEASURED


def _scaled(target: Any, method: str, fit: tuple[float, ...]) -> Any:
    """The method times exp(a + b x + c x²), x = (T - T_min) / 100 with T kept in the measured range."""
    T_min, T_max, *coefficients = fit
    low, high = target.T_limits[method]

    def value(T: float) -> float:
        x = (min(max(T, T_min), T_max) - T_min) / 100
        old = target.calculate(T, method) if low <= T <= high else target.extrapolate(T, method)
        return old * math.exp(sum(a * x**n for n, a in enumerate(coefficients)))

    return value


def _hot_gas_heat_capacity(gas: Any, cas: str) -> None:
    """Continue the heat capacity of a reference equation of state above its last temperature (T1320).

    Those polynomials end between 300 and 825 K for most substances, and `thermo` goes on along the last slope: ethylene was
    17 % too high at 1000 K and acetylene 45 %. TRC's or Shomate's equation follows, whichever is closer at the join. Below
    the join nothing changes; the enthalpy is continuous there.
    """
    name, limits = gas.method, gas.T_limits
    if name != "HEOS_FIT" or limits[name][1] >= 1500.0:
        return
    low, join = limits[name]
    if cas in NASA_GAS:
        parts = []
        for part, (T_min, T_max, a) in zip(("NASA_LOW", "NASA_HIGH"), NASA_GAS[cas]):
            gas.add_correlation(name=part, model="DIPPR100", Tmin=T_min, Tmax=T_max, select=False, **{k: _R_NASA * v for k, v in zip("ABCDE", a)})
            parts.append(part)
        gas.add_piecewise_method("HEOS_FIT_NASA", [name, *parts], [low, join, *(row[1] for row in NASA_GAS[cas])])
        return
    others = [m for m in ("TRCIG", "WEBBOOK_SHOMATE") if m in gas.all_methods and limits[m][1] > join]
    if others:
        end = gas.calculate(join, name)
        best = min(others, key=lambda m: abs(gas.calculate(join, m) - end))
        gas.add_piecewise_method(f"{name}_{best}", [name, best], [low, join, limits[best][1]])


def _other_liquid_heat_capacity(gas: Any, liquid: Any) -> str | None:
    """Method for a liquid without hydrogen and carbon together. The equation of Dadgostar and Shaw is for organic liquids;
    against data of 33 others it is 57 % too low (median), Rowlinson and Poling 2 %. That one adds to the heat capacity of the gas,
    so it needs a good one; a constant measured at 298.15 K comes first where the two are far apart, as for nitric acid."""
    measured = liquid.calculate(298.15, "CRCSTD") if "CRCSTD" in liquid.all_methods else None
    estimate = liquid.calculate(298.15, "ROWLINSON_POLING") if "ROWLINSON_POLING" in liquid.all_methods else None
    usable = isinstance(estimate, float) and estimate > 0 and gas.method != "LASTOVKA_SHAW"
    if measured and measured > gas.T_dependent_property(298.15) and not (usable and abs(estimate / measured - 1) < 0.25):
        return "CRCSTD"
    return "ROWLINSON_POLING" if usable else None


# OPD property: (attribute of the correlations package, SI unit)
PROPERTIES = {
    "vapor_pressure": ("VaporPressures", "Pa"), "heat_of_vaporization": ("EnthalpyVaporizations", "J/mol"),
    "gas_heat_capacity": ("HeatCapacityGases", "J/(mol*K)"), "liquid_heat_capacity": ("HeatCapacityLiquids", "J/(mol*K)"),
    "liquid_density": ("VolumeLiquids", "mol/m3"), "liquid_viscosity": ("ViscosityLiquids", "Pa*s"),
    "gas_viscosity": ("ViscosityGases", "Pa*s"), "liquid_conductivity": ("ThermalConductivityLiquids", "W/(m*K)"),
    "gas_conductivity": ("ThermalConductivityGases", "W/(m*K)"), "surface_tension": ("SurfaceTensions", "N/m"),
}
# equation: (model of thermo, least and greatest number of coefficients)
_EQUATIONS = {
    "DIPPR100": ("DIPPR100", 1, 7), "DIPPR101": ("DIPPR101", 2, 5), "DIPPR102": ("DIPPR102", 2, 4),
    "DIPPR104": ("DIPPR104", 2, 5), "DIPPR105": ("DIPPR105", 4, 4), "DIPPR106": ("DIPPR106", 2, 5),
    "DIPPR107": ("DIPPR107", 5, 5), "DIPPR114": ("DIPPR114", 4, 4), "DIPPR116": ("DIPPR116", 2, 5),
    "DIPPR127": ("DIPPR127", 7, 7), "ANTOINE": ("Antoine", 3, 3), "WAGNER25": ("Wagner2,5", 4, 4),
    "WAGNER36": ("Wagner3,6", 4, 4),
}
_NEEDS_TC = {"DIPPR106", "DIPPR114", "DIPPR116", "WAGNER25", "WAGNER36"}
_ONLY_PRESSURE = {"ANTOINE", "WAGNER25", "WAGNER36"}
# Coefficients that a factor f on the property multiplies: by f, or by √f in the squared DIPPR 114.
_LINEAR = {"DIPPR100": "ABCDEFG", "DIPPR102": "A", "DIPPR104": "ABCDE", "DIPPR105": "A", "DIPPR106": "A",
           "DIPPR107": "ABD", "DIPPR116": "ABCDE", "DIPPR127": "ABDF"}


class CorrelationError(ValueError):
    pass


def apply_entered(components: list[Component], constants: Any, props: Any) -> None:
    """Use the equations of the document; raises `CorrelationError` for one that cannot be used."""
    for k, component in enumerate(components):
        for entry in component.correlations:
            try:
                _apply(entry, getattr(props, PROPERTIES[entry.property][0])[k], constants.Tcs[k], constants.Pcs[k])
            except (ArithmeticError, TypeError, ValueError) as exc:
                raise CorrelationError(f"{component.name}, {entry.property.replace('_', ' ')}: {exc}") from exc


def _apply(entry: PropertyCorrelation, target: Any, Tc: float, Pc: float) -> None:
    model, least, most = _EQUATIONS[entry.equation]
    given = len(entry.coefficients)
    if not least <= given <= most:
        raise ValueError(f"{entry.equation} takes {least if least == most else f'{least} to {most}'} coefficients, not {given}")
    if entry.equation in _ONLY_PRESSURE and entry.property != "vapor_pressure":
        raise ValueError(f"{entry.equation} is an equation for the vapour pressure")
    f = entry.factor
    values = dict.fromkeys("ABCDEFG"[:most], 0.0) | dict(zip("ABCDEFG", entry.coefficients))
    if entry.equation in _LINEAR:
        for name in _LINEAR[entry.equation]:
            if name in values:
                values[name] *= f
    elif entry.equation == "DIPPR101":
        values["A"] += math.log(f)
    elif entry.equation == "ANTOINE":
        values["A"] += math.log10(f)
    elif entry.equation == "DIPPR114":
        values |= {"A": values["A"] * math.sqrt(f), "B": values["B"] * f, "C": values["C"] * math.sqrt(f), "D": values["D"] * math.sqrt(f)}
    elif f != 1:
        raise ValueError("the Wagner equation has no unit: its factor must be 1")
    if entry.equation in _NEEDS_TC:
        if entry.T_max > Tc + 0.01:
            raise ValueError(f"the equation ends at the critical temperature, {Tc:.2f} K")
        values["Tc"] = Tc
    if entry.equation in ("WAGNER25", "WAGNER36"):
        values = {"abcd"["ABCD".index(k)] if k in "ABCD" else k: v for k, v in values.items()} | {"Pc": Pc}
    span = [entry.T_min + (entry.T_max - entry.T_min) * x for x in (0, 0.25, 0.5, 0.75, 0.999)]
    if entry.property == "liquid_density":  # thermo works with the molar volume
        density = target.correlation_models[model][2]["f"]
        _positive([density(T, **values) for T in span])
        target.add_method(lambda T: 1 / density(min(max(T, entry.T_min), entry.T_max), **values), Tmin=entry.T_min,
                          Tmax=entry.T_max, name="USER")
    else:
        if "USER" in target.all_methods:  # an own component's Antoine equation or heat capacity
            target.all_methods.remove("USER")
        target.add_correlation(name="USER", model=model, Tmin=entry.T_min, Tmax=entry.T_max, **values)
        _positive([target.calculate(T, "USER") for T in span])
    target.method = "USER"
    if None in [target.T_dependent_property(T) for T in span]:
        raise ValueError("the values are far from any real substance; check the unit factor")


def _positive(values: list[float]) -> None:
    if not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in values):
        raise ValueError("the equation gives no positive value over its temperature range")
