"""Reference adapter: a small sequential-modular engine built on MIT-licensed `thermo`.

Purpose (DECISIONS.md D005, D011): tests and local development without DWSIM, the
December demo engine (it runs in the browser through Pyodide, see T03), and the seed of
own modules. All property and phase-equilibrium numbers come from `thermo`
(Caleb Bell et al., https://github.com/CalebBell/thermo, MIT); this module only does
bookkeeping: port conventions, material and energy balances, and the solve order.

Scope: units feed, product, mixer, splitter, heater, valve, flash, pump, compressor,
heat exchanger, conversion reactor, shortcut column (T09); property packages
IDEAL (Raoult), PR, SRK, NRTL (T12) and UNIQUAC (T21); recycle loops through tear streams converged with bounded
Wegstein or successive substitution (see `recycle.py`, T08).

Port and spec conventions (all values SI, see DECISIONS.md D007 and D013):

=========  =====================  ==========================================================
unit       ports                  specs
=========  =====================  ==========================================================
feed       out                    on the outgoing stream ``state``: pressure, molar_flow,
                                  mole_fractions, and temperature *or* vapor_fraction
product    in                     –
mixer      in*, out               optional pressure (default: lowest pressure of the
                                  inlets that carry flow); adiabatic
splitter   in, any outlets        ``split_<port>``, ``molar_flow_<port>`` or
                                  ``mass_flow_<port>`` for all but one outlet, one basis
heater     in, out                one of temperature, duty, vapor_fraction, subcooling,
                                  superheat or temperature_change;
                                  optional pressure *or* pressure_drop (default: none)
valve      in, out                pressure *or* pressure_drop; isenthalpic
flash      in, vapor, liquid      pressure *or* pressure_drop, and exactly one of
                                  temperature, duty, vapor_fraction
pump       in, out                one of pressure, pressure_increase, pressure_ratio or
                                  shaft_power; optional efficiency (default 0.75);
                                  options.switched_off (the liquid passes unchanged),
                                  options.npsh (NPSH available at the inlet)
compressor in, out                pressure *or* pressure_increase; optional isentropic
                                  efficiency (default 0.75)
heat_      hot_in, hot_out,       exactly one of hot_outlet_temperature,
exchanger  cold_in, cold_out      cold_outlet_temperature, duty, ua (W/K) or
                                  u_overall (W/m²K) + area (m²) for rating; optional
                                  hot_pressure_drop, cold_pressure_drop; options.flow =
                                  counter_current (default) or co_current
conversion in, out                options.reactions = [{stoichiometry: {component: ν},
_reactor                          key: component, conversion: 0…1}, …] applied in order;
                                  exactly one of temperature, duty; optional pressure
                                  *or* pressure_drop
shortcut_  in, distillate,        options.light_key, options.heavy_key; specs
column     bottoms                lk_recovery (to distillate), hk_recovery (to bottoms),
                                  reflux_ratio_factor (R/Rmin); optional pressure;
                                  total condenser
distill-   in, in2*, in3*,        number_of_stages (incl. condenser and reboiler),
ation_     distillate, bottoms   feed_stage (from the top), feed_stage_in2 / feed_stage_in3
column                            for connected optional inlets; reflux_ratio, distillate_rate;
                                  optional pressure; rigorous MESH (column.py, T15)
cstr, pfr  in, out                volume (m³); exactly one of temperature, duty;
                                  optional pressure *or* pressure_drop; options.phase
                                  ("gas" | "liquid"), options.reactions = [{stoichiometry,
                                  k0, Ea (J/mol), orders: {component: n}}] (kinetics.py)
equilib-   in, out                exactly one of temperature, duty; optional pressure *or*
rium_                             pressure_drop; options.reactions = [{stoichiometry}];
reactor                           gas-phase chemical equilibrium (equilibrium.py, T18)
=========  =====================  ==========================================================

Duty is heat added to the process stream (W): positive for heating, negative for cooling.
"""

from __future__ import annotations

import copy
import json
import math
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Callable

import thermo
from pydantic import ValidationError
from thermo import (
    NRTL,
    UNIFAC,
    UNIQUAC,
    CEOSGas,
    ChemicalConstantsPackage,
    FlashPureVLS,
    FlashVLN,
    GibbsExcessLiquid,
    IdealGas,
    PRMIX,
    RKMIX,
    SRKMIX,
    IdealSolution,
    Wilson,
)
from thermo.interaction_parameters import IPDB
from thermo.unifac import UNIFAC_RQ

from .. import adapter as _adapter, flowsheet_solids as slurry, own_units, property_traces as _pt, solver_traces as _st, unit_models, unit_traces as _ut
from ..solve_monitor import recycle
from ..calc import exchanger_types
from ..adapter import Capabilities, Issue, OPDDocument, Severity, SimulationResult, Target
from ..models import Flowsheet, Stream, Unit, check_references, load
from ..liquid_stability import one_liquid_splits, two_liquids
from ..data import wilson_pairs
from . import freezing, near_critical, pressure_search
from .dense_phases import as_gas, two_liquids as two_dense_liquids
from .column import ColumnDraw, ColumnError, ColumnFeed, solve_column
from . import activity_estimates, classic_activity, correlations, cubic_kij, formation, gerg_mixture, group_models, k_models, liquid_enthalpy, mixture_rules, prsv_mix, psrk, saft, translated_pr, transport, vle_data
from . import hx_geometry
from . import trace as _tr
from .association_eos import BubbleDewFlash, HelmholtzPhase
from .checked_flash import CheckedFlash
from .phase_split import SplitFlash, closes
from .quick_phases import QuickFlash, QuickGas, QuickLiquid
from .equilibrium import EquilibriumError, ln_k, phase_ln_k, solve_adiabatic, solve_equilibrium
from .gibbs import equilibrium_flows
from .group_models import groups
from .henry import HENRY, NAMES as HENRY_NAMES, _ln as log_henry_pressure, henry, sander_in_water
from .kinetics import KineticsError, _eley_rideal_terms, check_feed, molar_volume, parse_rate_laws, solve_cstr, solve_pfr
from .recycle import METHODS as RECYCLE_METHODS, Accelerator, Block, Edge, falling, newton_step, solve_plan, with_start
from .balance import METHOD_CHANGE, balance_issues as _balance_issues, flowsheet_balance
from .pressure_equipment import polytropic_enthalpy
from .study import StudyError, StudyRunner
from .steam import SteamFlasher
from .vessel_sizing import vertical_separator

UNIT_TYPES = frozenset({"feed", "product", "mixer", "splitter", "heater", "valve", "flash", "filter",
                        "pump", "compressor", "heat_exchanger", "conversion_reactor",
                        "shortcut_column", "distillation_column", "cstr", "pfr",
                        "equilibrium_reactor", "expander", "polytropic_compressor",
                        "multistage_compressor", "pipe", "gibbs_reactor",
                        "component_splitter", "yield_reactor", "air_cooler"})
_YIELD_TOLERANCE = 1e-4  # rounding allowed in the sum of mass yields
_GROUP_ACTIVITY_PACKAGES = frozenset({"UNIFAC", "UNIFAC_DORTMUND"})
# Packages in which dissolved gases can follow Henry's law (`thermo.henry_components`, T147).
_HENRY_PACKAGES = frozenset({"NRTL", "WILSON"})
# Wilson is left out: the equation cannot describe two liquid phases (Wilson, 1964).
_MULTIPHASE_PACKAGES = _GROUP_ACTIVITY_PACKAGES | {"NRTL", "UNIQUAC"}
_MULTIPHASE_PORTS = {"decanter": ("light_liquid", "heavy_liquid"),
                     "three_phase_flash": ("vapor", "light_liquid", "heavy_liquid")}
_GAS_LIQUID_PORTS = (("gas_in", "liquid_in"), ("vapor", "liquid"))
_CONTACT_COLUMNS = {
    "absorber": _GAS_LIQUID_PORTS,
    "stripper": _GAS_LIQUID_PORTS,
    "liquid_liquid_extractor": (("light_liquid_in", "heavy_liquid_in"), ("light_liquid", "heavy_liquid")),
}
UNIT_TYPES = UNIT_TYPES.union(_MULTIPHASE_PORTS, _CONTACT_COLUMNS)
THERMO_PACKAGES = frozenset({"IDEAL", "PR", "PRSV", "TCPR", "SRK", "NRTL", "WILSON", "UNIQUAC", "IAPWS97", "KVALUE", "GRAYSON"}) | saft.HELMHOLTZ_PACKAGES | _GROUP_ACTIVITY_PACKAGES | classic_activity.PACKAGES

# Equations of state for both phases, with one k_ij per pair.
EOS_PACKAGES = frozenset({"PR", "PRSV", "TCPR", "SRK"}) | saft.HELMHOLTZ_PACKAGES
# Methods chosen for their liquid volumes, which then replace the liquid-volume correlations.
_OWN_VOLUME = frozenset({"TCPR", "BWRS", "GERG2008"})

# Units whose products follow from phase equilibrium, and the mole fraction below which a pair is not looked at there.
_EQUILIBRIUM_UNITS = frozenset({"flash", "shortcut_column", "distillation_column", *_MULTIPHASE_PORTS, *_CONTACT_COLUMNS})
_PAIR_AMOUNT = 1e-3

_WATER = "7732-18-5"
# Heat to warm liquid water from 300 to 400 K against IF97, % too much (T1260): a property of these equations, whose α(T)
# was fitted to vapour pressures only. The other packages stay within 8 % (CPA and PC-SAFT are 7 % low, PRSV 1.5 %).
_WATER_HEAT_ERROR = {"PR": 8, "SRK": 15, "TCPR": 25, "PSRK": 8}

# SI unit strings accepted per spec name (v0.1 stores SI only).
_SI = {
    "column_vapor_velocity": {"m/s"},
    "column_tray_spacing": {"m"},
    "column_tray_efficiency": {"1", "-", ""},
    "column_hetp": {"m"},
    "vessel_k_factor": {"m/s"},
    "vessel_retention_time": {"s"},
    "vessel_height_ratio": {"1", "-", ""},
    "vessel_liquid_level": {"1", "-", ""},
    "temperature": {"K"},
    "temperature_change": {"K"},
    "subcooling": {"K"},
    "superheat": {"K"},
    "condenser_subcooling": {"K"},
    "condenser_pressure_drop": {"Pa"},
    "reflux_pump_pressure": {"Pa"},
    "bottoms_pump_pressure": {"Pa"},
    "heat_loss_area": {"m2"},
    "heat_loss_coefficient": {"W/m2/K", "W/(m2·K)", "W/m²K"},
    "ambient_temperature": {"K"},
    "pressure": {"Pa"},
    "pressure_drop": {"Pa"},
    "duty": {"W"},
    "molar_flow": {"mol/s"},
    "vapor_fraction": {"1", "-", ""},
    "pressure_increase": {"Pa"},
    "pressure_ratio": {"1", "-", ""},
    "shaft_power": {"W"},
    "efficiency": {"1", "-", ""},
    "shaft_design_factor": {"1", "-", ""},
    "driver_efficiency": {"1", "-", ""},
    "valve_diameter": {"m"},
    "valve_fl": {"1", "-", ""},
    "valve_fd": {"1", "-", ""},
    "valve_xt": {"1", "-", ""},
    "hot_outlet_temperature": {"K"},
    "cold_outlet_temperature": {"K"},
    "hot_pressure_drop": {"Pa"},
    "cold_pressure_drop": {"Pa"},
    "lk_recovery": {"1", "-", ""},
    "hk_recovery": {"1", "-", ""},
    "reflux_ratio_factor": {"1", "-", ""},
    "number_of_stages": {"1", "-", ""},
    "reflux_ratio": {"1", "-", ""},
    "distillate_rate": {"mol/s"},
    "target_distillate_min": {"mol/s"},
    "target_distillate_max": {"mol/s"},
    "column_target_fraction": {"1", "-", ""},
    "target_reflux_min": {"1", "-", ""},
    "target_reflux_max": {"1", "-", ""},
    "liquid_side_draw_rate": {"mol/s"},
    "vapor_side_draw_rate": {"mol/s"},
    "volume": {"m3", "m³"},
    "catalyst_mass": {"kg"},
    "intercool_temperature": {"K"},
    "pipe_length": {"m"},
    "pipe_diameter": {"m"},
    "pipe_roughness": {"m"},
    "pipe_elevation": {"m"},
    "ua": {"W/K"},
    "u_overall": {"W/m2/K", "W/(m2·K)", "W/m²K"},
    "area": {"m2", "m²"},
}
_FRACTION_UNITS = {"1", "-", ""}
_THERMAL_SPECS = ("temperature", "duty", "vapor_fraction")
_HEATER_OFFSETS = ("subcooling", "superheat", "temperature_change")
_SPLITTER_RATES = {"molar_flow_": "mol/s", "mass_flow_": "kg/s"}
_COLUMN_FEED_SPECS = {"in": "feed_stage", "in2": "feed_stage_in2", "in3": "feed_stage_in3"}
_COLUMN_DRAW_PORTS = ("liquid_side_draw", "vapor_side_draw")
_COLUMN_DRAW_STAGES = tuple(f"{port}_stage" for port in _COLUMN_DRAW_PORTS)
_COLUMN_TARGET_BOUNDS = {"purity": ("target_reflux_min", "target_reflux_max"),
                         "recovery": ("target_distillate_min", "target_distillate_max")}
_TRACE_X = 1e-10  # mole fraction; the least amount that a repeated flash works with
_VESSEL_SIZING = ("vessel_k_factor", "vessel_retention_time", "vessel_height_ratio", "vessel_liquid_level")
_COLUMN_SIZING = {"trays": ("column_vapor_velocity", "column_tray_spacing", "column_tray_efficiency"),
                  "packing": ("column_vapor_velocity", "column_hetp")}
UNIT_TYPES |= frozenset(unit_models.MODELS)  # units described as data
_DRIVER_UNITS = ("pump", "compressor", "polytropic_compressor", "multistage_compressor")
_DRIVER_SPECS = ("shaft_design_factor", "driver_efficiency")
_VALVE_SPECS = ("valve_diameter", "valve_fl", "valve_fd")

# Key a unit solver may add to its results to return a profile (moved to results.profiles).
_PROFILE = "__profile__"
# Key a unit solver may add with a list of warning issues (the last solve of a unit wins).
_WARNINGS = "__warnings__"
# Key a unit solver may add with its solution trace (moved to results.traces, T130).
_TRACE = "__trace__"

# Flow below this is treated as an empty stream (mol/s).
_ZERO_FLOW = 1e-12


class _InputError(Exception):
    """Raised during the solve when an input problem is found; carries the issue."""

    def __init__(self, issue: Issue, trace: Any = None) -> None:
        super().__init__(issue.code)
        self.issue = issue
        self.trace = trace  # steps of the solver that failed (T1408)


@dataclass
class _State:
    """Internal stream state. `zs` and `H` are None for an empty stream."""

    T: float
    P: float
    F: float
    zs: list[float] | None
    H: float | None  # molar enthalpy, J/mol (thermo reference state)
    VF: float | None


def _issue(severity: Severity, code: str, kind: str, id_: str | None, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target(kind, id_), params)


def _error(code: str, kind: str, id_: str | None, **params: Any) -> Issue:
    return _issue(Severity.ERROR, code, kind, id_, **params)


class _Thermo:
    """Builds a `thermo` flasher for the document's components and property package."""

    def __init__(self, fs: Flowsheet) -> None:
        self.ids = [c.id for c in fs.components]
        self.cas = [c.cas for c in fs.components]
        self.package = fs.thermo.package
        self.issues: list[Issue] = []
        self._searched = False  # see below
        self.k_curves: list[k_models.KCurve | None] = []
        self._last_T = 300.0  # of the last P–H flash, see _flash_energy
        self._boiling: dict[float, tuple[float, tuple[float, float], tuple[float, float]] | None] = {}  # see _flash_pure
        self.two_liquids: list[_State] = []  # streams seen by `stream_properties` whose liquid is two liquids
        self.in_loop = False  # set while a recycle loop iterates (see ReferenceAdapter._converge)
        self.enthalpy_package = fs.thermo.enthalpy or {"KVALUE": "IDEAL", "GRAYSON": "SRK"}.get(self.package, self.package)
        self.liquid_volume_from = "method"  # or "correlation": what `liquid_molar_volume` took last
        self._fs = fs
        self._pure: dict[int, _Thermo] = {}
        self._vln: FlashVLN | None = None
        solutes = henry_solutes(fs)
        self._henry = [c.id in solutes for c in fs.components]
        self._gases: _Thermo | None = None  # for streams of Henry solutes without any solvent
        self.constants, self.props = correlations.property_data(fs.components)
        formation.correct(self.constants, self.cas)
        transport.install(self.constants, self.props)
        mixture_rules.install(self.props, self.cas)
        n = len(self.cas)

        if self.package == "IAPWS97":
            self.flasher = SteamFlasher()
            return

        if self.package in ("KVALUE", "GRAYSON"):
            gas, liquid = self._k_phases(fs)
        elif self.package == "IDEAL":
            # Raoult's law: ideal gas + ideal liquid with pure-component vapour pressures.
            gas = IdealGas(HeatCapacityGases=self.props.HeatCapacityGases)
            liquid = liquid_enthalpy.activity_liquid(self.constants, self.props)  # K_i = Psat_i / P
        elif self.package == "NRTL":
            # Modified Raoult: ideal gas + NRTL liquid, τ_ij = a_ij + b_ij / T (Renon & Prausnitz,
            # AIChE J. 14 (1968) 135). Parameters: see `_nrtl_rows`.
            tau_as, tau_bs, alphas = self._nrtl(fs, n)
            gas = IdealGas(HeatCapacityGases=self.props.HeatCapacityGases)
            model = NRTL(T=298.15, xs=[1.0 / n] * n, tau_as=tau_as, tau_bs=tau_bs, alpha_cs=alphas)
            liquid = self._activity_liquid(model)
        elif self.package == "WILSON":
            # Modified Raoult with Wilson (J. Am. Chem. Soc. 86 (1964) 127),
            # Λ_ij = exp(a_ij + b_ij / T); a_ij holds the liquid-volume ratio.
            lambda_as, lambda_bs = self._wilson(fs, n)
            gas = IdealGas(HeatCapacityGases=self.props.HeatCapacityGases)
            model = Wilson(T=298.15, xs=[1.0 / n] * n, lambda_as=lambda_as, lambda_bs=lambda_bs)
            liquid = self._activity_liquid(model)
        elif self.package == "UNIQUAC":
            # Modified Raoult with UNIQUAC (Abrams & Prausnitz, AIChE J. 21 (1975) 116),
            # τ_ij = exp(b_ij / T) in thermo's sign convention (checked against methanol–water
            # VLE); r and q from UNIFAC group contributions, except for the alcohols below.
            sizes = [_uniquac_size(c.cas) for c in fs.components]
            missing = [cid for cid, size in zip(self.ids, sizes) if size is None]
            if missing:
                raise ValueError(f"no UNIQUAC r/q (UNIFAC groups) for {', '.join(missing)}")
            rs, qs = zip(*sizes)
            tau_bs = self._activity_b(fs, n)
            gas = IdealGas(HeatCapacityGases=self.props.HeatCapacityGases)
            model = UNIQUAC(T=298.15, xs=[1.0 / n] * n, rs=list(rs), qs=list(qs), tau_bs=tau_bs)
            liquid = self._activity_liquid(model)
            self._compare_uniquac(fs, model)
        elif self.package in _GROUP_ACTIVITY_PACKAGES:
            gas = IdealGas(HeatCapacityGases=self.props.HeatCapacityGases)
            liquid = self._activity_liquid(self._unifac_model())
        elif self.package in classic_activity.PACKAGES:
            gas = IdealGas(HeatCapacityGases=self.props.HeatCapacityGases)
            liquid = self._activity_liquid(self._classic_model(fs, n))
        elif self.package in saft.HELMHOLTZ_PACKAGES:
            unknown = _without_saft(fs)
            if unknown:
                raise ValueError(f"no PC-SAFT parameters for {', '.join(c.name for c in unknown)}")
            plain = [c.name for c in fs.components if self.package == "CPA" and saft.lacks_bonding(c.cas)]
            if plain:
                self.issues.append(_issue(Severity.WARNING, "cpa_without_bonding", "thermo", None, components=", ".join(plain)))
            if self.package == "PSRK":
                equation = self._psrk()
                gas, liquid = (HelmholtzPhase(equation, self.props.HeatCapacityGases, liquid=k == 1) for k in range(2))
            else:
                gas, liquid = saft.phases(self.package, self.cas, self.constants, self.props.HeatCapacityGases, self._kijs(fs, n))
        else:
            kijs = self._kijs(fs, n)
            eos = {"PR": PRMIX, "PRSV": prsv_mix.PRSVMIX, "TCPR": translated_pr.PRMIXTranslatedConsistent,
                   "SRK": SRKMIX}[self.package]
            kwargs = dict(Tcs=self.constants.Tcs, Pcs=self.constants.Pcs,
                          omegas=self.constants.omegas, kijs=kijs)
            if self.package == "PRSV":
                kwargs["kappa1s"] = prsv_mix.kappa1s(self.constants, self.props)
            elif self.package == "TCPR":
                kwargs.update(translated_pr.options(self.constants, self.props))
            gas = QuickGas(eos, kwargs, HeatCapacityGases=self.props.HeatCapacityGases)
            liquid = QuickLiquid(eos, kwargs, HeatCapacityGases=self.props.HeatCapacityGases)

        if self.package in ("NRTL", "WILSON", "UNIQUAC", *classic_activity.BINARY):
            self._report_estimates(fs)
        activity = isinstance(liquid, GibbsExcessLiquid) and self.package != "IDEAL"
        if self.package not in ("KVALUE", "GRAYSON") and fs.thermo.enthalpy not in (None, self.package):
            gas, liquid = self._split(fs.thermo.enthalpy, k_models.of_phase(gas), k_models.of_phase(liquid),
                                      self.package in EOS_PACKAGES)
        # These need the searches of `_flash_energy`: `thermo` solves P–H only for phases of its own.
        self._searched = self.package in saft.HELMHOLTZ_PACKAGES or isinstance(liquid, k_models.SplitPhase)
        if n == 1:
            self.flasher = FlashPureVLS(self.constants, self.props, gas=gas,
                                        liquids=[liquid], solids=[])
        else:
            flasher = CheckedFlash if activity else BubbleDewFlash if self._searched else QuickFlash
            self.flasher = flasher(self.constants, self.props, liquid=liquid, gas=gas)
            # GERG-2008 is fitted to gases: at high pressure its dense side can have a second root without meaning.
            if self.package not in ("IDEAL", "KVALUE", "GRAYSON", "GERG2008"):
                self._look_for_two_liquids()

    def _look_for_two_liquids(self) -> None:
        """Streams that hold components whose liquids do not mix get the search for both liquids (T514)."""
        usual = self.flasher
        self.flasher = SplitFlash(self.constants, self.props, liquid=usual.liquid, gas=usual.gas)
        self.flasher.usual, self.flasher.skip = usual, self._henry

    def one_liquid(self) -> "_Thermo":
        """The same without that search, for curves and fits that are defined with one liquid."""
        if isinstance(self.flasher, SplitFlash):
            self.flasher = self.flasher.usual
        return self

    def _split(self, package: str, gas: Any, liquid: Any, one_equation: bool = False) -> tuple[Any, Any]:
        """Phases with the fugacities `gas` and `liquid` and the enthalpy, entropy and volume of `package`."""
        flasher = _Thermo(self._fs.model_copy(update={"thermo": self._fs.thermo.model_copy(update={
            "package": package, "enthalpy": None, "k_values": [], "binary_parameters": [], "henry_components": []})})).flasher
        parts = flasher.gas, flasher.liquids[0] if len(self.ids) == 1 else flasher.liquid
        split = tuple(k_models.SplitPhase(logs, part, self.props.HeatCapacityGases, liquid=k == 1, one_equation=one_equation)
                      for k, (logs, part) in enumerate(zip((gas, liquid), parts)))
        if one_equation and None not in (*self.constants.Tcs, *self.constants.Vcs):
            for phase in split:
                phase.twins = k_models.single_root(gas, liquid, parts, self.constants.Tcs, self.constants.Vcs)
        return split

    def _k_phases(self, fs: Flowsheet) -> tuple[Any, Any]:
        """K-values of the user, or Grayson–Streed with the gas of Redlich and Kwong."""
        n = len(self.ids)
        if self.package == "GRAYSON":
            logs = k_models.grayson_streed(self.constants, k_models.solubility(self.constants, self.props))
            vapor = CEOSGas(RKMIX, dict(Tcs=self.constants.Tcs, Pcs=self.constants.Pcs, omegas=self.constants.omegas),
                            HeatCapacityGases=self.props.HeatCapacityGases)
            return self._split(fs.thermo.enthalpy or "SRK", k_models.of_phase(vapor), logs)
        given = {row.component: k_models.KCurve(row) for row in fs.thermo.k_values}
        self.k_curves = [given.get(cid) for cid in self.ids]
        return self._split(fs.thermo.enthalpy or "IDEAL", lambda T, P, zs: [0.0] * n,
                           k_models.given_k(self.k_curves, self.props.VaporPressures))

    def _report_estimates(self, fs: Flowsheet) -> None:
        """One note that names the pairs whose activity-model parameters are estimates."""
        order = {cid: k for k, cid in enumerate(self.ids)}
        pairs = list(dict.fromkeys(tuple(sorted((r["i"], r["j"]), key=order.__getitem__))
                                   for r in binary_parameter_table(fs) if r["source"] == "estimated"))
        if pairs:
            shown = ", ".join(f"{i}–{j}" for i, j in pairs[:5]) + (", …" if len(pairs) > 5 else "")
            self.issues.append(_issue(Severity.INFO, "estimated_binary_parameters", "thermo", None,
                                      count=len(pairs), pairs=shown))

    def _kijs(self, fs: Flowsheet, n: int) -> list[list[float]]:
        """k_ij matrix from `binary_parameter_table`; missing pairs get 0 and a warning."""
        index = {cid: k for k, cid in enumerate(self.ids)}
        kij = [[0.0] * n for _ in range(n)]
        for row in binary_parameter_table(fs):
            i, j = index[row["i"]], index[row["j"]]
            kij[i][j] = kij[j][i] = row["value"]
            if row["source"] == "missing":
                self.issues.append(_issue(Severity.WARNING, "missing_binary_parameter",
                                          "thermo", None, i=row["i"], j=row["j"]))
        return kij

    def _nrtl(self, fs: Flowsheet, n: int) -> tuple[list[list[float]], ...]:
        """NRTL a_ij, b_ij (K) and α_ij matrices, τ_ij = a_ij + b_ij/T; a pair without data is treated as ideal (warning)."""
        index = {cid: k for k, cid in enumerate(self.ids)}
        a, b, alpha = ([[0.0] * n for _ in range(n)] for _ in range(3))
        missing: set[frozenset[str]] = set()
        for row in binary_parameter_table(fs):
            i, j = index[row["i"]], index[row["j"]]
            if row["name"] == "nrtl_b":
                b[i][j] = row["value"]
            elif row["name"] == "nrtl_a":
                a[i][j] = row["value"]
            elif row["name"] == "nrtl_alpha":
                alpha[i][j] = alpha[j][i] = row["value"]
            else:  # Henry's law row
                continue
            if row["source"] == "missing":
                missing.add(frozenset((row["i"], row["j"])))
        for pair in sorted(missing, key=lambda p: sorted(index[x] for x in p)):
            i, j = sorted(pair, key=index.__getitem__)
            self.issues.append(_issue(Severity.WARNING, "missing_binary_parameter", "thermo", None,
                                      i=i, j=j))
        return a, b, alpha

    def _wilson(self, fs: Flowsheet, n: int) -> tuple[list[list[float]], list[list[float]]]:
        """Wilson a_ij and b_ij (K) matrices; a pair without data is treated as ideal (warning)."""
        index = {cid: k for k, cid in enumerate(self.ids)}
        a, b = ([[0.0] * n for _ in range(n)] for _ in range(2))
        missing: dict[tuple[int, int], None] = {}
        for row in binary_parameter_table(fs):
            i, j = index[row["i"]], index[row["j"]]
            if row["name"] in ("wilson_a", "wilson_b"):
                (a if row["name"] == "wilson_a" else b)[i][j] = row["value"]
                if row["source"] == "missing":
                    missing[(min(i, j), max(i, j))] = None
        for i, j in missing:
            self.issues.append(_issue(Severity.WARNING, "missing_binary_parameter", "thermo", None,
                                      i=self.ids[i], j=self.ids[j]))
        return a, b

    def _henry_options(self) -> dict[str, Any]:
        """Henry's law for the solutes: ln(H_ij / Pa) = a + b/T + c ln T + d T, solute i in
        solvent j, averaged over the solvents with x_j as weights. K_i = γ_i H_i / P."""
        if not any(self._henry):
            return {}
        n = len(self.ids)
        index = {cid: k for k, cid in enumerate(self.ids)}
        coeffs = {name: [[0.0] * n for _ in range(n)] for name in HENRY_NAMES}
        missing: dict[tuple[str, str], None] = {}
        for row in _henry_rows(self._fs):
            coeffs[row["name"]][index[row["i"]]][index[row["j"]]] = row["value"]
            if row["source"] == "missing":
                missing[(row["i"], row["j"])] = None
        for i, j in missing:
            self.issues.append(_issue(Severity.WARNING, "missing_henry_constant", "thermo", None, i=i, j=j))
        return {"henry_components": self._henry, "henry_mode": "solvents_with_parameters",
                **{f"{name}s": matrix for name, matrix in coeffs.items()}}

    def _activity_b(self, fs: Flowsheet, n: int) -> list[list[float]]:
        """b_ij matrix (K) for UNIQUAC; a pair without data gets b = 0 and a warning."""
        index = {cid: k for k, cid in enumerate(self.ids)}
        b = [[0.0] * n for _ in range(n)]
        missing: list[tuple[str, str]] = []
        for row in binary_parameter_table(fs):
            i, j = index[row["i"]], index[row["j"]]
            b[i][j] = row["value"]
            if row["source"] == "missing" and index[row["i"]] < index[row["j"]]:
                missing.append((row["i"], row["j"]))
        for i, j in missing:
            self.issues.append(_issue(Severity.WARNING, "missing_binary_parameter", "thermo", None, i=i, j=j))
        return b

    def _compare_uniquac(self, fs: Flowsheet, model: UNIQUAC) -> None:
        """Warn where the database UNIQUAC and NRTL parameters of a pair describe different mixtures.

        Both tables were fitted to measurements, so a large difference means that one is wrong."""
        comps = fs.components
        source = {(r["i"], r["j"]): r["source"] for r in binary_parameter_table(fs)}
        for a in range(len(comps)):
            for b in range(a + 1, len(comps)):
                pair = [comps[a].cas, comps[b].cas]
                if (source.get((comps[a].id, comps[b].id)) != "database" or source.get((comps[b].id, comps[a].id)) != "database"
                        or not _in_database(_NRTL_TABLE, pair, "bij") or any(vle_data.activity(m, *pair) for m in ("NRTL", "UNIQUAC"))):
                    continue
                bs = IPDB.get_ip_asymmetric_matrix(_NRTL_TABLE, pair, "bij")
                alphas = IPDB.get_ip_asymmetric_matrix(_NRTL_TABLE, pair, "alphaij")
                nrtl = NRTL(T=_COMPARE_T, xs=[0.5, 0.5], tau_bs=bs, alpha_cs=alphas)
                squares = []
                for x in (0.05, 0.25, 0.5, 0.75, 0.95):
                    xs = [1e-12] * len(comps)
                    xs[a], xs[b] = x, 1 - x
                    ours = model.to_T_xs(_COMPARE_T, xs).gammas()
                    squares += [math.log(ours[k] / g) ** 2
                                for k, g in zip((a, b), nrtl.to_T_xs(_COMPARE_T, [x, 1 - x]).gammas())]
                if math.sqrt(sum(squares) / len(squares)) > _COMPARE_LIMIT:
                    self.issues.append(_issue(Severity.WARNING, "uniquac_disagrees", "thermo", None,
                                              i=comps[a].id, j=comps[b].id))

    def Hf(self, zs: list[float]) -> float:
        """Σ z_i ΔHf_i (ideal gas, 298.15 K), J/mol: shifts thermo's H to a reaction basis."""
        if any(z > 0 and hf is None for z, hf in zip(zs, self.constants.Hfgs)):
            raise EquilibriumError("missing_formation_data")
        return sum(z * hf for z, hf in zip(zs, self.constants.Hfgs) if hf is not None)

    def liquid_volume(self, zs: list[float], T: float, P: float) -> float:
        """Liquid molar volume, m³/mol."""
        if self.package == "IAPWS97":
            liquid = self.flasher.flash(T=T, P=P).liquid0
            if liquid is None:
                raise ValueError("IF97 liquid volume requires liquid water")
            return liquid.V()
        if self.package in _OWN_VOLUME:
            liquid = self.flasher.liquids[0] if len(self.ids) == 1 else self.flasher.liquid
            volume = liquid.to(T=T, P=P, zs=zs).V()
            if math.isfinite(volume) and volume > 0:
                return float(volume)
        c = self.constants
        return sum(z * near_critical.molar_volume(vl, T, c.Tcs[i], c.Vcs[i]) * transport.compression(T, P, c.Tcs[i], c.Pcs[i], c.omegas[i], self.props.VaporPressures[i])
                   for i, (z, vl) in enumerate(zip(zs, self.props.VolumeLiquids)) if z > 0)

    def liquid_molar_volume(self, zs: list[float], T: float, P: float, phase: Any = None) -> float:
        """Molar volume of a liquid, m³/mol, as the stream table gives it and as every calculation should take it (D830): the liquid-volume
        correlations below every critical temperature, because cubic equations of state are poor there (Peng–Robinson makes water at 25 °C
        15 % too light), and the property method above. `phase` is the liquid of the property method, where the caller has it."""
        if self.package != "IAPWS97" and all(z <= 1e-9 or T < tc for z, tc in zip(zs, self.constants.Tcs)):
            try:
                V = self.liquid_volume(zs, T, P)
                if math.isfinite(V) and V > 0:
                    self.liquid_volume_from = "correlation"
                    return V
            except Exception:  # noqa: BLE001 — no correlation: use the property method
                pass
        self.liquid_volume_from = "method"
        if phase is None:
            phase = self.flasher.liquid.to(T=T, P=P, zs=zs) if hasattr(self.flasher, "liquid") else self.flash_raw(zs, T=T, P=P).liquid0
        return float(phase.V())

    def _activity_liquid(self, model: Any) -> GibbsExcessLiquid:
        return liquid_enthalpy.activity_liquid(self.constants, self.props, GibbsExcessModel=model,  # K_i = γ_i Psat_i / P
                                               **self._henry_options())

    def _classic_model(self, fs: Flowsheet, n: int) -> Any:
        """Margules, van Laar (one pair) or regular solutions; see `classic_activity`."""
        if n == 1:
            return IdealSolution(T=298.15, xs=[1.0])
        if self.package in classic_activity.SOLUBILITY:
            return classic_activity.regular_model(self.ids, self.props, self.package)
        if n > 2:
            raise ValueError(f"{self.package} holds for two components; choose NRTL, Wilson or UNIQUAC for more")
        rows = binary_parameter_table(fs)
        if any(row["source"] == "missing" for row in rows):
            self.issues.append(_issue(Severity.WARNING, "missing_binary_parameter", "thermo", None, i=self.ids[0], j=self.ids[1]))
        return classic_activity.binary_model(self.package, rows)

    def _unifac_model(self) -> UNIFAC:
        """Original UNIFAC (Fredenslund et al., 1975) or modified Dortmund (Weidlich and Gmehling, 1987)."""
        dortmund = self.package == "UNIFAC_DORTMUND"
        assigned = [groups(cas, dortmund) for cas in self.cas]
        missing = [cid for cid, found in zip(self.ids, assigned) if not found]
        if missing:
            raise ValueError(f"no {self.package} group assignment for {', '.join(missing)}")
        unpublished = group_models.gaps(assigned, dortmund)
        if unpublished:
            self.issues.append(_issue(Severity.INFO, "unifac_completed", "thermo", None,
                                      groups=", ".join(f"{a}–{b}" for a, b in unpublished[:5]) + (", …" if len(unpublished) > 5 else "")))
        doubtful = [] if unpublished else group_models.contradicted(assigned, dortmund)
        if doubtful:
            self.issues.append(_issue(Severity.INFO, "unifac_contradicted", "thermo", None, groups=", ".join(f"{a}–{b}" for a, b in doubtful)))
        return group_models.model(assigned, dortmund, 298.15, bool(unpublished or doubtful))

    def _psrk(self) -> psrk.Psrk:
        missing = [cid for cid, cas in zip(self.ids, self.cas) if not psrk.groups(cas)]
        if missing:
            raise ValueError(f"no PSRK group assignment for {', '.join(missing)}")
        unknown = psrk.gaps([psrk.groups(cas) for cas in self.cas])
        if unknown:
            self.issues.append(_issue(Severity.WARNING, "psrk_gaps", "thermo", None,
                                      groups=", ".join(f"{a}–{b}" for a, b in unknown[:5]) + (", …" if len(unknown) > 5 else "")))
        return psrk.Psrk(self.cas, self.constants.Tcs, self.constants.Pcs, psrk.constants_of(self.constants, self.props))

    def entropy(self, zs: list[float], T: float, P: float, gas: bool = False) -> float:
        """`gas`: the stream is known to be a vapour. A flash at the temperature of a saturated vapour can condense
        some of it when the composition has moved by as little as a rounding error."""
        nonzero = [k for k, z in enumerate(zs) if z > 0]
        phase = getattr(self.flasher, "gas", None)
        if gas and phase is not None and len(nonzero) > 1 and not (any(self._henry) and all(self._henry[k] for k in nonzero)):
            return float(phase.to(T=T, P=P, zs=list(zs)).S())
        return self.flash_raw(zs, T=T, P=P).S()

    def column_bubble_candidate(self) -> Any:
        """Candidate flasher for the bubble-point column's inner iteration."""
        flasher = self.flasher
        if self._searched or any(self._henry) or not isinstance(flasher, SplitFlash):
            return None
        if flasher.concerns([1.0] * len(self.ids)) or flasher.cold_below([1.0] * len(self.ids)):
            return None
        if type(flasher.usual) not in (CheckedFlash, QuickFlash):
            return None
        return flasher.usual.provisional_bubbles()

    def flash_raw(self, zs: list[float], **spec: float) -> Any:
        """Run a `thermo` flash for composition `zs` (pure components need no `zs`).

        A stream with a single non-zero component is flashed with that component's own
        pure flasher: `thermo` 0.6.1's mixture flasher fails (P–H) or returns a wrong
        phase (P–VF with PR) for such two-phase states. Phase compositions are mapped back."""
        if len(zs) > 1 and min(zs) < 0:  # round-off negatives from upstream arithmetic
            zs = [max(z, 0.0) for z in zs]
            total = sum(zs)
            zs = [z / total for z in zs]
        if len(zs) > 1:
            nonzero = [k for k, z in enumerate(zs) if z > 0]
            if len(nonzero) == 1:
                return _PureResult(self._pure_thermo(nonzero[0]).flash_raw([1.0], **spec),
                                   nonzero[0], len(zs))
            if any(self._henry) and all(self._henry[k] for k in nonzero):
                return self._gas_thermo().flash_raw(zs, **spec)
            if self.package == "UNIQUAC" and len(nonzero) < len(zs):
                # thermo's UNIQUAC divides by x_i: absent components get a trace (1e-12).
                zs = [max(z, 1e-12) for z in zs]
                total = sum(zs)
                zs = [z / total for z in zs]
        both_liquids = len(zs) > 1 and isinstance(self.flasher, SplitFlash) and self.flasher.concerns(zs)
        if self._searched and not both_liquids and set(spec) in ({"P", "H"}, {"P", "S"}):
            name = "H" if "H" in spec else "S"
            return (self._flash_pure if len(zs) == 1 else self._flash_energy)(zs, spec["P"], name, float(spec[name]))
        kwargs = dict(spec) if len(zs) == 1 else dict(spec, zs=zs)
        try:
            state = as_gas(self.flasher.flash(**kwargs))
            if self._searched and len(zs) > 1 and spec.get("VF") in (0.0, 1.0) and not pressure_search.in_equilibrium(state, zs, spec["VF"]):
                raise ValueError("no bubble or dew point")  # above the critical point (T1295)
            if len(zs) > 1 and 0 < spec.get("VF", 0) < 1 and not closes(state):
                raise ValueError("phases that do not add up to the mixture")  # `thermo` 0.6.1 at high pressure (T1070)
            return state
        except Exception:
            if set(spec) == {"P", "VF"} and 0 < spec["VF"] < 1 and len(zs) > 1:
                if self._searched:
                    return self._flash_energy(zs, spec["P"], "VF", spec["VF"])
                return self._flash_PVF_bisect(zs, spec["P"], spec["VF"])
            if set(spec) == {"P", "VF"} and spec["VF"] in (0.0, 1.0) and len(zs) > 1:
                return self._flash_PVF_edge(zs, spec["P"], spec["VF"])
            if set(spec) == {"T", "VF"} and len(zs) > 1 and self._searched and spec["VF"] in (0.0, 1.0) and not both_liquids and isinstance(self.flasher.gas, HelmholtzPhase):
                return pressure_search.saturation(self.flasher, zs, spec["T"], float(spec["VF"]))
            if set(spec) == {"T", "VF"} and len(zs) > 1:
                return pressure_search.at_temperature(self.flash_raw, zs, spec["T"], spec["VF"])
            if set(spec) == {"P", "H"} and len(zs) > 1:
                return self._flash_PH_bisect(zs, spec["P"], spec["H"])
            if set(spec) == {"P", "S"} and len(zs) > 1:
                return self._flash_energy(zs, spec["P"], "S", float(spec["S"]))
            if set(spec) == {"T", "P"} and any(0 < z < _TRACE_X for z in zs):
                # The substitution of `thermo` 0.6.1 can run in a circle when a component is only there as the rounding of a loop, 6e-17 say (T1452).
                raised = [max(z, _TRACE_X) if z > 0 else 0.0 for z in zs]
                total = sum(raised)
                return as_gas(self.flasher.flash(**{**kwargs, "zs": [z / total for z in raised]}))
            raise

    def _flash_energy(self, zs: list[float], P: float, name: str, value: float) -> Any:
        """P–H, P–S or P–VF flash of a mixture for the slower equations of state: these rise with T without
        a step, and the search starts at the temperature of the last such flash, which is often near."""
        from scipy.optimize import brentq

        def rest(T: float) -> float:
            state = as_gas(self.flasher.flash(T=T, P=P, zs=zs))
            off = (_vapor_fraction(state) if name == "VF" else float(getattr(state, name)())) - value
            return off if abs(off) > 1e-8 * max(1.0, abs(value)) else 0.0

        low = high = self._last_T
        f_low = f_high = rest(low)
        factor = 1.02
        while f_low > 0 or f_high < 0:
            if f_low > 0:
                high, f_high, low = low, f_low, low / factor
                f_low = rest(low)
            else:
                low, f_low, high = high, f_high, high * factor
                f_high = rest(high)
            factor = min(factor**2, 1.5)
            if not 30.0 < low < 5000.0:
                raise ValueError(f"P–{name} flash: no temperature found")
        T = low if f_low == 0 else high if f_high == 0 else float(brentq(rest, low, high, xtol=1e-9, rtol=1e-12))
        self._last_T = T
        return as_gas(self.flasher.flash(T=T, P=P, zs=zs))

    def _flash_pure(self, zs: list[float], P: float, name: str, value: float) -> Any:
        """P–H or P–S flash of a pure component: `thermo` 0.6.1 does not find these for
        equations of state other than its own. Both properties rise with T, with a step at the boiling point."""
        from scipy.optimize import brentq

        if P not in self._boiling:
            try:
                edges = [self.flasher.flash(P=P, VF=VF) for VF in (0.0, 1.0)]
                self._boiling[P] = (edges[0].T, *((e.H(), e.S()) for e in edges))
            except Exception:  # noqa: BLE001 — above the critical pressure
                self._boiling[P] = None
        low, high, phase = 0.3 * self.constants.Tcs[0], 3000.0, self.flasher.gas
        if self._boiling[P]:
            T, liquid, gas = self._boiling[P]
            lower, upper = (x["HS".index(name)] for x in (liquid, gas))
            # A value at an edge, to round-off of the saturation flash, is that saturated phase:
            # a P–T flash at the boiling point itself may return either phase.
            near = 1e-9 * max(1.0, abs(lower), abs(upper))
            if lower - near <= value <= upper + near:
                return self.flasher.flash(P=P, VF=min(1.0, max(0.0, (value - lower) / (upper - lower))))
            low, high, phase = (low, T, self.flasher.liquids[0]) if value < lower else (T, high, phase)

        def rest(T: float) -> float:
            return float(getattr(phase.to_TP_zs(T, P, zs), name)()) - value

        state = self.flasher.flash(T=float(brentq(rest, low, high, xtol=1e-9, rtol=1e-12)), P=P)
        if self._boiling[P] and _vapor_fraction(state) != (0.0 if phase is not self.flasher.gas else 1.0):
            # Within xtol of the boiling point the P–T flash can land on the other phase.
            state = self.flasher.flash(P=P, VF=0.0 if phase is not self.flasher.gas else 1.0)
        return state

    def _flash_PH_bisect(self, zs: list[float], P: float, H: float) -> Any:
        """P–H flash by bisection on T with P–T flashes (H rises with T at fixed P and z).
        Fallback for `thermo` 0.6.1 two-phase P–H failures near phase boundaries."""
        def h(T: float) -> float:
            return as_gas(self.flasher.flash(T=T, P=P, zs=zs)).H()

        lo, hi = 300.0, 300.0
        while h(lo) > H:
            lo *= 0.8
            if lo < 30.0:
                raise ValueError("P–H flash: enthalpy below the temperature range")
        while h(hi) < H:
            hi *= 1.25
            if hi > 6000.0:
                raise ValueError("P–H flash: enthalpy above the temperature range")
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if h(mid) < H:
                lo = mid
            else:
                hi = mid
            if hi - lo < 1e-10 * mid:
                break
        return self.flasher.flash(T=0.5 * (lo + hi), P=P, zs=zs)

    def _flash_PVF_edge(self, zs: list[float], P: float, VF: float) -> Any:
        """Bubble (VF = 0) or dew (VF = 1) point by bisection on T with P–T flashes.

        Fallback for `thermo` 0.6.1 failures with dissolved light gases (H2, CH4). Brackets
        between a single-phase and a two-phase temperature found by scanning; returns the P–T
        state just inside the two-phase region (vapour fraction within 1e-9 of the edge)."""
        def vf(T: float) -> float:
            return _vapor_fraction(as_gas(self.flasher.flash(T=T, P=P, zs=zs)))

        def outside(v: float) -> bool:  # on the single-phase side of the edge
            return v <= 0.0 if VF == 0.0 else v >= 1.0

        def divide(a: float, b: float) -> tuple[float, float] | None:
            """The middle and its vapour fraction, or a point near it when `thermo` finds no phase split there; None when none works (T1321)."""
            for part in (0.5, 0.45, 0.55, 0.35, 0.65):
                try:
                    return (T := a + part * (b - a)), vf(T)
                except Exception:  # noqa: BLE001 — thermo raises many kinds
                    continue
            return None

        grid = [300.0 * 1.15 ** k for k in range(-12, 13)]  # ≈ 56 K … 1.6e3 K
        values = []
        for T in grid:
            try:
                values.append((T, vf(T)))
            except Exception:  # noqa: BLE001 — skip temperatures thermo cannot flash
                continue
        pair = None
        for (t1, v1), (t2, v2) in zip(values, values[1:]):
            if outside(v1) != outside(v2):
                pair = (t1, t2) if outside(v1) else (t2, t1)  # (single-phase T, two-phase T)
                break
        if pair is None:
            raise ValueError(f"no {'bubble' if VF == 0.0 else 'dew'} point at P = {P:.0f} Pa")
        single, two = pair
        for _ in range(100):
            found = divide(single, two)
            if found is None:
                if abs(two - single) > 1e-5 * two:
                    raise ValueError(f"no {'bubble' if VF == 0.0 else 'dew'} point at P = {P:.0f} Pa")
                break  # the second phase is too small for `thermo` here: `two` is the edge to 0.004 K
            mid, share = found
            if outside(share):
                single = mid
            else:
                two = mid
            if abs(two - single) < 1e-9 * mid:
                break
        return self.flasher.flash(T=two, P=P, zs=zs)

    def _pure_thermo(self, k: int) -> "_Thermo":
        if k not in self._pure:
            fs = self._fs
            self._pure[k] = _Thermo(fs.model_copy(update={
                "components": [fs.components[k]],
                "thermo": fs.thermo.model_copy(update={"binary_parameters": [], "henry_components": []}),
            }))
        return self._pure[k]

    def _gas_thermo(self) -> "_Thermo":
        """Raoult's law for a mixture of Henry solutes only: there is no solvent to dissolve in.
        Ideal gas on the same reference state, so enthalpies stay comparable."""
        if self._gases is None:
            self._gases = _Thermo(self._fs.model_copy(update={"thermo": self._fs.thermo.model_copy(
                update={"package": "IDEAL", "binary_parameters": [], "henry_components": []})}))
        return self._gases

    def _flash_PVF_bisect(self, zs: list[float], P: float, VF: float) -> Any:
        """P–VF flash by bisection on T between the bubble and dew points (PT flashes).

        Fallback for `thermo` 0.6.1, whose two-phase P–VF solver can fail with activity
        models; vapour fraction rises monotonically with T at fixed P and composition.
        """
        lo = self.flasher.flash(P=P, VF=0.0, zs=zs).T
        hi = self.flasher.flash(P=P, VF=1.0, zs=zs).T
        res = None
        for _ in range(100):
            T = 0.5 * (lo + hi)
            res = as_gas(self.flasher.flash(T=T, P=P, zs=zs))
            if _vapor_fraction(res) < VF:
                lo = T
            else:
                hi = T
            if hi - lo < 1e-9 * T:
                break
        if abs(_vapor_fraction(res) - VF) > 1e-4:  # a dense gas has no bubble point to start from
            try:
                return self._flash_energy(zs, P, "VF", VF)
            except ValueError:
                pass
        return res

    def flash(self, zs: list[float], **spec: float) -> _State:
        """Overall state per mole (F = 1); the caller rescales F."""
        res = self.flash_raw(zs, **spec)
        return _State(T=res.T, P=res.P, F=1.0, zs=list(zs), H=res.H(), VF=_vapor_fraction(res))

    def multiphase_flash(self, zs: list[float], T: float, P: float) -> Any:
        if sum(z > 0 for z in zs) == 1:
            return self.flash_raw(zs, T=T, P=P)
        if isinstance(self.flasher, SplitFlash) and self.flasher.concerns(zs, T):
            both = self.flasher.flash(T=T, P=P, zs=zs)
            if both.liquids:
                both.liquid0 = both.liquids[0]
            return both
        if self._vln is None:
            liquid = self.flasher.liquid
            self._vln = FlashVLN(self.constants, self.props, gas=self.flasher.gas,
                                 liquids=[liquid, liquid])
            self._vln.FULL_STABILITY_TEST = True
        return self._vln.flash(T=T, P=P, zs=zs)

    @staticmethod
    def split_phases(res: Any) -> tuple[_State | None, _State | None]:
        """(vapour, liquid) states per mole of feed from a flash result; None if absent."""
        vf = _vapor_fraction(res)
        gas = (res.liquid0 if _supercritical(res) else res.gas) if vf > 0 else None
        T, P = res.T, res.P
        if two_dense_liquids(res):  # both leave together; a decanter separates them
            return None, _State(T, P, 1.0, list(res.zs), res.H(), 0.0)
        liq = res.liquid0 if vf < 1 else None
        vap_state = _State(T, P, vf, list(gas.zs), gas.H(), 1.0) if gas is not None else None
        liq_state = _State(T, P, 1 - vf, list(liq.zs), liq.H(), 0.0) if liq is not None else None
        return vap_state, liq_state


_NRTL_TABLE = "ChemSep NRTL"
_NRTL_DEFAULT_ALPHA = 0.3


def _in_database(table: str, cas: list[str | None], key: str) -> bool:
    """False for user components, which have no CAS number to look up."""
    return all(cas) and IPDB.has_ip_specific(table, cas, key)


def _estimate(model: str, ci: Any, cj: Any) -> activity_estimates.Estimate | None:
    if not (ci.cas and cj.cas):
        return None
    size = volumes = None
    if model == "UNIQUAC":
        rq = [_uniquac_size(c.cas) for c in (ci, cj)]
        if None in rq:
            return None
        size = tuple(zip(*rq))
    elif model == "WILSON":
        volumes = _liquid_volumes(ci.cas, cj.cas)
    return activity_estimates.estimate({"WILSON": "Wilson"}.get(model, model), ci.cas, cj.cas, size, volumes)


def _uniquac_size(cas: str) -> tuple[float, float] | None:
    if cas in _UNIQUAC_ALCOHOLS:
        return _UNIQUAC_ALCOHOLS[cas]
    found = groups(cas, dortmund=False)
    return UNIFAC_RQ(found) if found else None


@lru_cache(maxsize=1024)
def _liquid_volumes(*cas: str) -> tuple[float, ...] | None:
    """Liquid molar volumes at 25 °C for Wilson's a_ij; None if one is unknown."""
    _, props = ChemicalConstantsPackage.from_IDs(list(cas))
    volumes = tuple(v.T_dependent_property(298.15) for v in props.VolumeLiquids)
    return None if None in volumes else volumes


def _row(i: str, j: str, name: str, value: float, source: str,
         guess: activity_estimates.Estimate | None, measured: vle_data.Measured | None = None) -> dict[str, Any]:
    row = {"i": i, "j": j, "name": name, "value": value, "source": source}
    if source == "estimated" and guess:
        row["reference"] = guess.reference
    elif source == "database" and measured:
        row["reference"] = measured.reference
    return row


def _square(pair: tuple[float, float]) -> list[list[float]]:
    return [[0.0, pair[0]], [pair[1], 0.0]]


def _nrtl_rows(fs: Flowsheet) -> list[dict[str, Any]]:
    """Per pair a < b: rows nrtl_b (a→b), nrtl_b (b→a), nrtl_a in both directions and nrtl_alpha, with sources.

    τ_ij = a_ij + b_ij/T. A pair takes document values first; otherwise a fit to measurements that
    contradict ChemSep or give a_ij too (`vle_data`); otherwise the ChemSep NRTL table (a_ij = 0);
    otherwise an estimate (see `activity_estimates`); otherwise b = 0 (ideal pair) and α = 0.3,
    marked "missing". A document that gives b_ij but no a_ij means τ_ij = b_ij/T: the pair then has
    a_ij = 0 and takes the values it does not give from the parameters without a_ij.
    """
    given: dict[tuple[str, str, str], tuple[float, str]] = {}
    for p in fs.thermo.binary_parameters:
        name = p.name.lower()
        if name in ("nrtl_a", "nrtl_b"):
            given[(name, p.i, p.j)] = (p.value, p.source)
        elif name == "nrtl_alpha":
            given[("nrtl_alpha", p.i, p.j)] = given[("nrtl_alpha", p.j, p.i)] = (p.value, p.source)
    rows = []
    comps = fs.components
    for a in range(len(comps)):
        for c in range(a + 1, len(comps)):
            ci, cj = comps[a], comps[c]
            pair = [ci.cas, cj.cas]
            both = ((ci.id, cj.id), (cj.id, ci.id))
            plain = any(("nrtl_b", *p) in given for p in both) and not any(("nrtl_a", *p) in given for p in both)
            measured = vle_data.activity("NRTL", *pair, wide=not plain)
            in_db = _in_database(_NRTL_TABLE, pair, "bij") and not measured
            db_b = IPDB.get_ip_asymmetric_matrix(_NRTL_TABLE, pair, "bij") if in_db else _square(measured.b) if measured else None
            db_alpha = IPDB.get_ip_specific(_NRTL_TABLE, pair, "alphaij") if in_db else measured.alpha if measured else None
            guess = None if in_db or measured else _estimate("NRTL", ci, cj)
            for (x, y, k, m) in ((ci, cj, 0, 1), (cj, ci, 1, 0)):
                if ("nrtl_b", x.id, y.id) in given:
                    value, source = given[("nrtl_b", x.id, y.id)]
                elif db_b is not None:
                    value, source = float(db_b[k][m]), "database"
                elif guess:
                    value, source = guess.b[k], "estimated"
                else:
                    value, source = 0.0, "missing"
                rows.append(_row(x.id, y.id, "nrtl_b", value, source, guess, measured))
            sources = [row["source"] for row in rows[-2:]]
            for (x, y, k) in ((ci, cj, 0), (cj, ci, 1)):
                value, source = given.get(("nrtl_a", x.id, y.id), (measured.a[k] if measured else 0.0, sources[k]))
                rows.append(_row(x.id, y.id, "nrtl_a", value, source, guess, measured))
            if ("nrtl_alpha", ci.id, cj.id) in given:
                value, source = given[("nrtl_alpha", ci.id, cj.id)]
            elif db_alpha is not None:
                value, source = float(db_alpha), "database"
            elif guess:
                value, source = guess.alpha, "estimated"
            else:
                value, source = _NRTL_DEFAULT_ALPHA, "missing"
            rows.append(_row(ci.id, cj.id, "nrtl_alpha", value, source, guess, measured))
    return rows


_UNIQUAC_TABLE = "ChemSep UNIQUAC"


def _uniquac_rows(fs: Flowsheet) -> list[dict[str, Any]]:
    """Per pair a < b: uniquac_b (a→b) and (b→a) in K; document → ChemSep → measurements → estimate → 0 ("missing")."""
    given = {(p.i, p.j): (p.value, p.source) for p in fs.thermo.binary_parameters
             if p.name.lower() == "uniquac_b"}
    rows = []
    comps = fs.components
    for a in range(len(comps)):
        for c in range(a + 1, len(comps)):
            ci, cj = comps[a], comps[c]
            pair = [ci.cas, cj.cas]
            measured = vle_data.activity("UNIQUAC", *pair)
            db = (_square(measured.b) if measured else IPDB.get_ip_asymmetric_matrix(_UNIQUAC_TABLE, pair, "bij")
                  if _in_database(_UNIQUAC_TABLE, pair, "bij") else None)
            guess = _estimate("UNIQUAC", ci, cj) if db is None else None
            for x, y, k, m in ((ci, cj, 0, 1), (cj, ci, 1, 0)):
                if (x.id, y.id) in given:
                    value, source = given[(x.id, y.id)]
                elif db is not None:
                    value, source = float(db[k][m]), "database"
                elif guess:
                    value, source = guess.b[k], "estimated"
                else:
                    value, source = 0.0, "missing"
                rows.append(_row(x.id, y.id, "uniquac_b", value, source, guess, measured))
    return rows


#: r and q of the alkanols the ChemSep parameters were fitted with: the alcohol groups of the first
#: UNIFAC paper (Fredenslund, Jones & Prausnitz, AIChE J. 21 (1975) 1086), e.g. ethanol 2.1055 and
#: 1.972. ChemSep 8.32, shipped in `chemicals`, lists the same values, rounded for ethanol and the
#: propanols (D088). The later OH group gives 2.5755 and 2.588, and a false liquid split with benzene (T152D).
_UNIQUAC_ALCOHOLS = {
    "64-17-5": (2.1055, 1.972),  # ethanol
    "71-23-8": (2.7799, 2.512),  # 1-propanol
    "67-63-0": (2.7791, 2.508),  # 2-propanol
    "71-36-3": (3.4543, 3.052),  # 1-butanol
    "78-83-1": (3.4535, 3.048),  # isobutanol
    "78-92-2": (3.4535, 3.048),  # 2-butanol
}
_COMPARE_T, _COMPARE_LIMIT = 343.15, 0.2  # K; rms difference of ln γ

_WILSON_TABLE = "ChemSep Wilson"


def _wilson_rows(fs: Flowsheet) -> list[dict[str, Any]]:
    """Per pair: wilson_a and wilson_b (K) in both directions, Λ_ij = exp(a_ij + b_ij / T);
    document → own fit → measurements → ChemSep → estimate → 0 ("missing")."""
    given = {(p.name.lower(), p.i, p.j): (p.value, p.source) for p in fs.thermo.binary_parameters
             if p.name.lower() in ("wilson_a", "wilson_b")}
    rows = []
    comps = fs.components
    for m in range(len(comps)):
        for n in range(m + 1, len(comps)):
            pair = [comps[m], comps[n]]
            cas = [c.cas for c in pair]
            # own values of a pair belong to the table that they were entered against, with the ratio of the volumes in a_ij
            own = any((name, pair[k].id, pair[1 - k].id) in given for name in ("wilson_a", "wilson_b") for k in (0, 1))
            fitted = None if own else wilson_pairs.find(*cas)
            measured = None if fitted else vle_data.activity("Wilson", *cas)
            in_db = not fitted and not measured and _in_database(_WILSON_TABLE, cas, "bij")
            guess = None if in_db or fitted or measured else _estimate("WILSON", *pair)
            for name, key in (("wilson_a", "aij"), ("wilson_b", "bij")):
                db = IPDB.get_ip_asymmetric_matrix(_WILSON_TABLE, cas, key) if in_db else None
                if measured:
                    db = _square(measured.a if key == "aij" else measured.b)
                for k, l in ((0, 1), (1, 0)):
                    i, j = pair[k].id, pair[l].id
                    if (name, i, j) in given:
                        value, source = given[(name, i, j)]
                    elif fitted:
                        value, source = fitted[name][k], "database"
                    elif db is not None:
                        value, source = float(db[k][l]), "database"
                    elif guess:
                        value, source = (guess.a if key == "aij" else guess.b)[k], "estimated"
                    else:
                        value, source = 0.0, "missing"
                    rows.append(_row(i, j, name, value, source, guess, measured))
    return rows


def _estimated_formation(fs: Flowsheet) -> list[Issue]:
    """A note if a reactor uses estimated formation data."""
    if any(u.type == "gibbs_reactor" for u in fs.units):
        used = {c.id for c in fs.components}
    else:
        used = {cid for u in fs.units for r in u.options.get("reactions") or [] if isinstance(r, dict)
                for cid, n in (r.get("stoichiometry") or {}).items() if n}
    names = [c.name for c in fs.components if c.id in used and formation.estimated(c.cas)]
    return [_issue(Severity.WARNING, "estimated_formation_data", "thermo", None, components=", ".join(names))] if names else []


def _without_saft(fs: Flowsheet) -> list[Any]:
    """Components that PC-SAFT has no parameters for."""
    return [c for c in fs.components if saft.pcsaft_component(c.cas) is None] if fs.thermo.package == "PCSAFT" else []


def henry_solutes(fs: Flowsheet) -> set[str]:
    return set(fs.thermo.henry_components) if fs.thermo.package in _HENRY_PACKAGES else set()


def _henry_rows(fs: Flowsheet) -> list[dict[str, Any]]:
    """Per solute i and solvent j: henry_a … henry_d of ln(H_ij / Pa) = a + b/T + c ln T + d T.
    Document values replace the whole correlation of the pair (coefficients not given are 0)."""
    solutes = henry_solutes(fs)
    given: dict[tuple[str, str], dict[str, tuple[float, str]]] = {}
    for p in fs.thermo.binary_parameters:
        if p.name.lower() in HENRY_NAMES:
            given.setdefault((p.i, p.j), {})[p.name.lower()] = (p.value, p.source)
    rows = []
    for ci in (c for c in fs.components if c.id in solutes):
        for cj in (c for c in fs.components if c.id not in solutes):
            found = henry(ci.cas, cj.cas)
            user = given.get((ci.id, cj.id))
            for k, name in enumerate(HENRY_NAMES):
                row = {"i": ci.id, "j": cj.id, "name": name, "value": 0.0, "source": "missing"}
                if user is not None:
                    row["value"], row["source"] = user.get(name, (0.0, next(iter(user.values()))[1]))
                elif found is not None:
                    row |= {"value": found.coefficients[k], "source": found.source, "reference": found.reference}
                rows.append(row)
    return rows


def _with_henry(fs: Flowsheet, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Activity rows without the solutes' pairs (their γ is taken relative to Henry's law),
    followed by the Henry rows."""
    solutes = henry_solutes(fs)
    return [r for r in rows if r["i"] not in solutes and r["j"] not in solutes] + _henry_rows(fs)


def binary_parameter_table(fs: Flowsheet) -> list[dict[str, Any]]:
    """Binary parameters the engine will use, with where each comes from.

    PR/SRK/PCSAFT/CPA: one k_ij row per pair, "estimated" where it comes from groups or from PC-SAFT (see `cubic_kij`, `saft`);
    NRTL: b_ij, b_ji and α_ij rows per pair (see `_nrtl_rows`);
    WILSON: a_ij and b_ij in both directions; Henry's law coefficients per solute and solvent.
    MARGULES/VANLAAR: A_ij and A_ji, the logarithms of the activity coefficients at infinite dilution.
    Order of precedence: a value in the document (its own `source`: user, literature, …),
    then the database, else a neutral value with source "missing". Empty for IDEAL.
    """
    if fs.thermo.package in ("NRTL", "WILSON", "UNIQUAC", *classic_activity.BINARY) and any(c.petroleum is not None for c in fs.components):
        return []
    if fs.thermo.package == "NRTL":
        return _with_henry(fs, _nrtl_rows(fs))
    if fs.thermo.package == "WILSON":
        return _with_henry(fs, _wilson_rows(fs))
    if fs.thermo.package == "UNIQUAC":
        return _uniquac_rows(fs)
    if fs.thermo.package in classic_activity.BINARY:
        return classic_activity.rows(fs, _uniquac_size)
    if fs.thermo.package not in EOS_PACKAGES or fs.thermo.package in ("GERG2008", "PSRK"):  # their pairs are part of the method
        return []
    given = {}
    for p in fs.thermo.binary_parameters:
        if p.name.lower() == "kij":
            given[frozenset((p.i, p.j))] = (p.value, p.source, p.reference)
    comps = fs.components
    rows = []
    for a in range(len(comps)):
        for b in range(a + 1, len(comps)):
            ci, cj = comps[a], comps[b]
            if frozenset((ci.id, cj.id)) in given:
                value, source, reference = given[frozenset((ci.id, cj.id))]
            else:
                lookup = saft.interaction if fs.thermo.package in saft.HELMHOLTZ_PACKAGES else cubic_kij.kij
                found = lookup({"PRSV": "PR", "TCPR": "PR"}.get(fs.thermo.package, fs.thermo.package), ci.cas, cj.cas) if ci.cas and cj.cas else None
                value, source, reference = found or (0.0, "missing", None)
            rows.append({"i": ci.id, "j": cj.id, "name": "kij", "value": value, "source": source,
                         **({"reference": reference} if reference else {})})
    return rows


class _PurePhase:
    """A phase of a pure-component flash, with mole fractions over all components."""

    def __init__(self, phase: Any, k: int, n: int) -> None:
        self._phase = phase
        self.zs = [1.0 if j == k else 0.0 for j in range(n)]

    def __getattr__(self, name: str) -> Any:
        return getattr(self._phase, name)


class _PureResult:
    """Pure-component flash result seen as a result for the full component list."""

    def __init__(self, res: Any, k: int, n: int) -> None:
        self._res = res
        self.zs = [1.0 if j == k else 0.0 for j in range(n)]
        gas = getattr(res, "gas", None)
        liquids = list(getattr(res, "liquids", None) or [])
        self.gas = _PurePhase(gas, k, n) if gas is not None else None
        self.liquids = [_PurePhase(p, k, n) for p in liquids]
        self.liquid0 = self.liquids[0] if self.liquids else None

    def __getattr__(self, name: str) -> Any:
        return getattr(self._res, name)


def _supercritical(res: Any) -> bool:
    """True for a single phase that `thermo` labels liquid although T is above the mixture's
    pseudo-critical temperature (Kay's rule, T_pc = Σ z_i T_c,i), e.g. H2/CH4 after a
    compressor. Such a fluid is reported as vapour, as commercial simulators do."""
    inner = res._res if isinstance(res, _PureResult) else res
    liquids = list(getattr(res, "liquids", None) or [])
    if getattr(res, "gas", None) is not None or len(liquids) != 1:
        return False
    try:
        tcs, zs = inner.constants.Tcs, inner.zs
        return len(tcs) == len(zs) and res.T > sum(z * tc for z, tc in zip(zs, tcs))
    except (AttributeError, TypeError):
        return False


def _vapor_fraction(res: Any) -> float:
    if _supercritical(res):
        return 1.0
    vf = res.VF
    if vf is None or (isinstance(vf, float) and math.isnan(vf)):
        return 1.0 if res.gas is not None and res.liquid0 is None else 0.0
    return min(1.0, max(0.0, float(vf)))


def _scaled(state: _State, F: float) -> _State:
    return _State(state.T, state.P, F, state.zs, state.H, state.VF)


def _empty(T: float, P: float) -> _State:
    return _State(T, P, 0.0, None, None, None)


def _own_method(fs: Flowsheet, u: Any) -> Flowsheet:
    """The flowsheet as a unit with its own property method sees it (T344)."""
    return fs.model_copy(update={"thermo": u.thermo})


def _in_method(st: _State, old: "_Thermo", new: "_Thermo") -> _State:
    """The same stream at its T and P in another property method. A pure stream on its boiling curve keeps P and
    the vapour fraction, because T and P do not fix it."""
    if st.zs is None or st.F <= _ZERO_FLOW:
        return st
    if sum(z > 0 for z in st.zs) == 1:
        try:
            boiling = old.flash(st.zs, P=st.P, VF=0.5).T
        except Exception:  # above the critical pressure there is no boiling point
            boiling = math.inf
        if abs(boiling - st.T) < 1e-6 * st.T:
            return _scaled(new.flash(st.zs, P=st.P, VF=st.VF), st.F)
    found = _scaled(new.flash(st.zs, T=st.T, P=st.P), st.F)
    if st.VF is not None and abs(found.VF - st.VF) < 1e-6:  # a saturated stream stays one phase in the same method
        found.VF = st.VF
    return found


def _enthalpy_shift(before: dict[str, _State], after: dict[str, _State]) -> float:
    """Σ F (H after − H before), W."""
    return math.fsum(st.F * (st.H - before[port].H) for port, st in after.items() if st.H is not None)


def _range_issues(fs: Flowsheet, th: "_Thermo", states: dict[str, _State], uid: str | None = None) -> list[Issue]:
    """Streams outside the range of the data of the property method."""
    issues = []
    if "GERG2008" in (fs.thermo.package, fs.thermo.enthalpy):
        low, high = gerg_mixture.T_RANGE
        outside = [sid for sid, st in states.items() if st.F > _ZERO_FLOW and not (low <= st.T <= high and st.P <= gerg_mixture.P_MAX)]
        if outside:
            issues.append(_issue(Severity.WARNING, "gerg_range", "thermo", None, streams=", ".join(outside[:5]),
                                 min=low, max=high, pressure=gerg_mixture.P_MAX / 1e6))
    caloric = fs.thermo.enthalpy or fs.thermo.package
    if caloric in _WATER_HEAT_ERROR and _WATER in th.cas:
        water = th.cas.index(_WATER)
        wet = {sid: st.T for sid, st in states.items() if st.zs and st.F > _ZERO_FLOW and st.VF == 0 and st.zs[water] > 0.5}
        if wet and max(wet.values()) - min(wet.values()) > 5:  # without heating or cooling the heat capacity does not matter
            issues.append(_issue(Severity.INFO, "liquid_water_heat", "thermo", None, streams=", ".join(list(wet)[:5]) + (", …" if len(wet) > 5 else ""),
                                 method=caloric, percent=_WATER_HEAT_ERROR[caloric]))
    for cid, curve in zip(th.ids, th.k_curves):
        outside = [sid for sid, st in states.items() if curve and st.zs and st.F > _ZERO_FLOW and not curve.covers(st.T)]
        if outside:
            issues.append(_issue(Severity.WARNING, "k_value_range", "thermo", None, component=cid, streams=", ".join(outside[:5]),
                                 min=round(curve.T_min, 2), max=round(curve.T_max, 2) if math.isfinite(curve.T_max) else "∞"))
    return issues + _fit_range_issues(fs, th, states) + _dilute_aqueous_issues(fs, th, states, uid)


def _dilute_aqueous_issues(fs: Flowsheet, th: "_Thermo", states: dict[str, _State],
                          uid: str | None) -> list[Issue]:
    """D1081 compares gamma-infinity times Psat with measured aqueous Henry pressure."""
    package = fs.thermo.package
    if package not in ("NRTL", "WILSON", "UNIQUAC") or _WATER not in th.cas:
        return []
    water = th.cas.index(_WATER)
    candidates = [i for i, cas in enumerate(th.cas) if not th._henry[i]
                  and HENRY.get(cas, (0, 0, ""))[2] in ("M", "L")
                  and "C" in (atoms := th.constants.atomss[i] or {})
                  and atoms.keys() & {"H", "F", "Cl", "Br", "I"} and cas != "74-90-8"]
    if not candidates or th._henry[water]:
        return []

    vapour_equilibrium = (_EQUILIBRIUM_UNITS - {"liquid_liquid_extractor", "decanter"}
                          | {"stage_column", "rate_based_column", "reactive_column"})
    participating = {u.id for u in fs.units if u.type in vapour_equilibrium
                     and (u.id == uid if uid else u.thermo is None)}
    adjacent = {s.id for s in fs.streams if {s.from_.unit, s.to.unit} & participating}
    produced = {s.id for s in fs.streams if s.from_.unit == uid or
                uid is None and fs.unit(s.from_.unit).thermo is None}
    aqueous = []
    for sid, st in states.items():
        if not (st.zs and st.zs[water] > 0 and st.F > _ZERO_FLOW and 293.15 <= st.T <= 303.15):
            continue
        if st.VF == 0 and sid in adjacent and not any(st is liquid for liquid in th.two_liquids):
            compositions = [st.zs]
        elif st.VF is not None and st.VF < 1 and (sid in adjacent or sid in produced and st.VF > 0):
            phases = _stream_phases(th, st)
            compositions = [phase.zs for phase in phases.liquids] if phases is not None else []
        else:
            continue
        aqueous.extend((sid, st.T, xs) for xs in compositions if xs[water] >= 0.98)
    if not aqueous:
        return []

    rows = binary_parameter_table(fs)
    entered = {(p.i, p.j, p.name.lower()) for p in fs.thermo.binary_parameters}
    # UNIQUAC's implementation needs positive fractions to evaluate the water endpoint.
    endpoint = [1e-14] * len(th.ids)
    endpoint[water] = 1.0 - (len(th.ids) - 1) * 1e-14
    model = th.flasher.liquid.GibbsExcessModel
    issues = []
    for i in candidates:
        pair = {th.ids[i], th.ids[water]}
        pair_rows = [r for r in rows if {r["i"], r["j"]} == pair]
        names = {r["name"] for r in pair_rows}
        if not names or any(r["source"] != "database" for r in pair_rows):
            continue
        if any({a, b} == pair and name in names for a, b, name in entered):
            continue
        sander = sander_in_water(th.cas[i])
        psat = th.props.VaporPressures[i]
        if sander is None or not (psat(298.15) or 0.0) >= 10.0:
            continue
        worst, stream = math.log(1.5), None
        for sid, T, xs in aqueous:
            if not (0 < xs[i] <= 0.01 and (sander.coefficients[1] or T == 298.15)):
                continue
            try:
                delta = abs(math.log(model.to_T_xs(T, endpoint).gammas()[i] * psat(T))
                            - log_henry_pressure(sander.coefficients, T))
            except (ArithmeticError, TypeError, ValueError):
                continue  # A missing or unusable correlation cannot establish a discrepancy.
            if math.isfinite(delta) and worst < delta:
                worst, stream = delta, sid
        if stream is not None:
            issues.append(_issue(Severity.WARNING, "dilute_aqueous_volatility", "stream", stream,
                                 i=fs.components[i].name, j=fs.components[water].name, method=package,
                                 henry_method=package if package in _HENRY_PACKAGES else "NRTL",
                                 factor=float(f"{math.exp(worst):.3g}")))
    return issues


def _fit_range_issues(fs: Flowsheet, th: "_Thermo", states: dict[str, _State]) -> list[Issue]:
    """Separations far outside the temperatures at which the binary parameters of an activity model were fitted (T1345).

    Only streams whose composition follows from an equilibrium count: two phases, or a product of a separator.
    A cold liquid feed is the same with any parameters, apart from its small heat of mixing."""
    model = {"NRTL": "NRTL", "WILSON": "Wilson", "UNIQUAC": "UNIQUAC"}.get(fs.thermo.package)
    if model is None:
        return []
    products = {s.id for s in fs.streams if fs.unit(s.from_.unit).type in _EQUILIBRIUM_UNITS}
    seen = {sid: st for sid, st in states.items()
            if st.zs and st.F > _ZERO_FLOW and (sid in products or st.VF is not None and 0 < st.VF < 1)}
    issues = []
    used = {(row["i"], row["j"]): row["reference"] for row in binary_parameter_table(fs) if row["source"] == "database" and "reference" in row} if seen else {}
    for (i, j), reference in used.items():
        a, b = th.ids.index(i), th.ids.index(j)
        fits = [f for wide in (True, False) if (f := vle_data.activity(model, th.cas[a], th.cas[b], wide)) and f.reference == reference]
        if a > b or not fits:
            continue
        low, high = fits[0].span
        far = [sid for sid, st in seen.items() if min(st.zs[a], st.zs[b]) > _PAIR_AMOUNT and not low - vle_data.FAR <= st.T <= high + vle_data.FAR]
        if far:
            issues.append(_issue(Severity.WARNING, "fitted_range", "thermo", None, i=i, j=j, min=low, max=high,
                                 streams=", ".join(far[:5]) + (", …" if len(far) > 5 else "")))
    return issues


class ReferenceAdapter:
    """Sequential-modular solver on top of `thermo`, with recycle loops (tear streams)."""

    name = "reference"

    def __init__(self, recycle_method: str = "wegstein", max_iterations: int = 200,
                 tolerance: float = 1e-8, own_units: dict[str, Any] | None = None) -> None:
        if recycle_method not in RECYCLE_METHODS:
            raise ValueError(f"recycle_method must be one of {', '.join(RECYCLE_METHODS)}")
        self.recycle_method = recycle_method
        self.solid_start: dict[str, Any] = {}  # by tear stream; a document can hold solids for feeds only
        self.own_units = own_units or {}  # unit id -> function of the user (own_units.py)
        self.max_iterations = max_iterations
        self.tolerance = tolerance  # relative, on tear-stream component flows and pressure
        self.recorder: Callable[..., None] | None = None  # sees every recycle pass (diagnostics.py)

    def version(self) -> str:
        return f"opd-reference 0.1 (thermo {thermo.__version__})"

    def capabilities(self) -> Capabilities:
        return Capabilities(unit_types=UNIT_TYPES | {"evaporator", "crystallizer"},
                            thermo_packages=THERMO_PACKAGES | {"PITZER"},
                            supports_recycle=True)

    # ------------------------------------------------------------------ validation

    def validate(self, doc: OPDDocument) -> list[Issue]:
        fs, issues = self._parse(doc)
        if fs is None:
            return issues
        if fs.thermo.package == "PITZER":
            from .brine import check
            if fs.study is not None:
                try:
                    StudyRunner(doc, fs.study)
                except StudyError as exc:
                    issues.append(_error("invalid_study", "thermo", None, detail=str(exc)))
            return issues or check(fs, *_connections(fs), self.own_units)
        if fs.study is not None:
            try:
                StudyRunner(doc, fs.study)
            except StudyError as exc:
                issues.append(_error("invalid_study", "thermo", None, detail=str(exc)))
        return issues + self._check(fs)

    def _parse(self, doc: OPDDocument) -> tuple[Flowsheet | None, list[Issue]]:
        try:
            fs = load(doc)
        except ValidationError as exc:
            first = exc.errors()[0]
            where = ".".join(str(p) for p in first["loc"])
            return None, [_error("invalid_document", "thermo", None, where=where,
                                 detail=first["msg"])]
        issues = check_references(fs)
        for u in fs.units:  # brine is solved by a program of its own, for the whole flowsheet
            if u.thermo and "PITZER" in (fs.thermo.package, u.thermo.package):
                issues.append(_error("unsupported_thermo", "unit", u.id, package=u.thermo.package, engine=self.name))
        return fs, issues

    def _check(self, fs: Flowsheet) -> list[Issue]:
        issues = self._check_method(fs, [u for u in fs.units if u.thermo is None])
        for u in fs.units:
            if u.thermo:
                issues += [replace(i, target=Target("unit", u.id)) for i in self._check_method(_own_method(fs, u), [u])
                           if i not in issues]
        issues += _check_si(fs)
        if any(i.severity is Severity.ERROR for i in issues):
            return issues

        ins, outs = _connections(fs)
        comp_ids = [c.id for c in fs.components]
        for u in fs.units:
            if u.id in self.own_units:
                continue  # the function decides which ports and inputs it needs
            issues += _check_unit(u, ins.get(u.id, {}), outs.get(u.id, {}), comp_ids)
        issues += [_error(code, "unit", uid, target=uid, **params) for code, uid, params in freezing.check_destinations(fs)]
        for s in fs.streams:
            src = fs.unit(s.from_.unit)
            if src is not None and src.type == "feed":
                issues += _check_feed_stream(s)
        return issues

    def _check_method(self, fs: Flowsheet, units: list[Any]) -> list[Issue]:
        """The property method, its data, and the units that use it."""
        issues: list[Issue] = []
        petroleum = any(c.petroleum is not None for c in fs.components)
        if petroleum and fs.thermo.package not in {"PR", "SRK"}:
            issues.append(_error("petroleum_package", "thermo", None))
        for method in {fs.thermo.package, fs.thermo.enthalpy} & saft.CORRESPONDING_STATES:
            if any(c.cas in saft.BONDED for c in fs.components):
                issues.append(_error("unsupported_thermo", "thermo", None, package=method, engine=self.name))
        if "GERG2008" in (fs.thermo.package, fs.thermo.enthalpy):
            outside = [c for c in fs.components if c.cas not in gerg_mixture.COMPONENTS]
            issues += [_error("gerg_component", "component", c.id, component=c.name) for c in outside]
        if fs.thermo.package == "KVALUE":
            ids = [c.id for c in fs.components]
            unknown = sorted({row.component for row in fs.thermo.k_values} - set(ids))
            if unknown:
                issues.append(_error("unknown_component", "thermo", None, target="K", components=", ".join(unknown)))
            plain = [cid for cid in ids if cid not in {row.component for row in fs.thermo.k_values}]
            if plain:
                issues.append(_issue(Severity.INFO, "k_value_missing", "thermo", None, components=", ".join(plain)))
        steam = fs.thermo.package == "IAPWS97"
        if steam and [c.cas for c in fs.components] != ["7732-18-5"]:
            issues.append(_error("unknown_component_data", "component", None,
                                 detail="IAPWS-IF97 requires exactly one water component (7732-18-5)"))
        if fs.thermo.package not in THERMO_PACKAGES:
            issues.append(_error("unsupported_thermo", "thermo", None,
                                 package=fs.thermo.package, engine=self.name))
        for c in fs.components:
            if c.correlations:
                try:
                    correlations.property_data([c])
                except correlations.CorrelationError as exc:
                    issues.append(_error("invalid_correlation", "component", c.id, detail=str(exc)))
                except ValueError:
                    pass  # an unknown component is reported when the flowsheet is solved
        issues += [_error("no_saft_parameters", "component", c.id, component=c.name) for c in _without_saft(fs)]
        if "PSRK" in (fs.thermo.package, fs.thermo.enthalpy):
            issues += [_error("psrk_component", "component", c.id, component=c.name) for c in fs.components if c.cas and not psrk.groups(c.cas)]
        rows = _henry_rows(fs) if henry_solutes(fs) and not petroleum else []
        for cid in sorted(henry_solutes(fs)):
            if len(fs.components) > 1 and all(r["source"] == "missing" for r in rows if r["i"] == cid):
                issues.append(_error("no_henry_constant", "component", cid, component=cid))
        for u in units:
            if u.id in self.own_units:
                continue
            if u.type in {"evaporator", "crystallizer"}:
                issues.append(_error("brine_method", "unit", u.id, target=u.id))
            elif u.type not in UNIT_TYPES:
                issues.append(_error("unsupported_unit", "unit", u.id, target=u.id,
                                     type=u.type, engine=self.name))
            elif petroleum and u.type not in {"feed", "product", "mixer", "splitter", "flash", "heater", "valve"}:
                issues.append(_error("petroleum_unit", "unit", u.id, target=u.id))
            elif u.type == "gibbs_reactor" and fs.thermo.package != "IDEAL":
                issues.append(_error("gibbs_requires_ideal", "unit", u.id, target=u.id))
            elif steam and u.type in {"shortcut_column", "distillation_column", "conversion_reactor",
                                      "equilibrium_reactor", "cstr", "pfr", "component_splitter",
                                      "yield_reactor", "air_cooler", *_CONTACT_COLUMNS,
                                      *(t for t, m in unit_models.MODELS.items() if not m.steam)}:
                issues.append(_error("unsupported_unit", "unit", u.id, target=u.id,
                                     type=u.type, engine="IAPWS-IF97"))
            elif (u.type in _MULTIPHASE_PORTS or u.type == "liquid_liquid_extractor") and (
                fs.thermo.package not in (_MULTIPHASE_PACKAGES | EOS_PACKAGES if u.type in _MULTIPHASE_PORTS else _MULTIPHASE_PACKAGES)
            ):
                issues.append(_error("multiphase_package", "unit", u.id, target=u.id))
        return issues

    # ------------------------------------------------------------------ simulation

    def simulate(self, doc: OPDDocument) -> SimulationResult:
        if doc.get("study") is None:
            return self._simulate(doc)
        issues = self.validate(doc)
        if any(i.severity is Severity.ERROR for i in issues):
            return self._result(doc, False, issues)
        search = None
        try:
            runner = StudyRunner(doc, load(doc).study)
            search = _st.StudyRecorder(runner, self._simulate) if runner.study.optimize is not None else None
            result, details = runner.run(search or self._simulate)
        except StudyError as exc:
            notes = _ut._build(search.build, (None,)) if search else None
            return self._result(doc, False, issues + [_error("invalid_study", "thermo", None, detail=str(exc), reason=exc.reason)],
                                {"study/optimiser": notes} if notes else {})
        if not result.converged:
            return self._result(doc, False, result.issues, result.traces)
        solved = copy.deepcopy(doc)
        solved["results"] = {**result.document["results"], "study": details}
        if search and (notes := _ut._build(search.build, (details["optimum"],))):
            solved["results"]["traces"] = {**solved["results"].get("traces", {}), "study/optimiser": notes}
        return replace(result, document=solved)

    def simulate_scope(self, doc: OPDDocument, unit_ids: list[str],
                       prior: OPDDocument | None = None, details: dict[str, Any] | None = None,
                       *, preview: bool = False, direction: str = "selected") -> SimulationResult:
        from .scoped import simulate_scope
        return simulate_scope(self, doc, unit_ids, prior or {}, details or {}, preview, direction)

    def _simulate(self, doc: OPDDocument) -> SimulationResult:
        issues = self.validate(doc)
        if any(i.severity is Severity.ERROR for i in issues):
            return self._result(doc, False, issues)
        fs = load(doc)
        if fs.thermo.package == "PITZER":
            from .brine import calculate
            details: dict[str, Any] = {}
            results, found = calculate(fs, *_connections(fs), details)
            result = self._result({**copy.deepcopy(doc), "results": results} if results else doc, bool(results), issues + found)
            return replace(result, inlet_details=details) if results else result
        # Not in `validate`: a flowsheet that is still empty is not wrong until somebody runs it.
        if not fs.components or not fs.units:
            empty = [("no_components", "component")] * (not fs.components) + [("no_units", "unit")] * (not fs.units)
            return self._result(doc, False, issues + [_error(code, kind, None) for code, kind in empty])
        try:
            th = _Thermo(fs)
            own = {u.id: (_own_method(fs, u), _Thermo(_own_method(fs, u))) for u in fs.units if u.thermo and u.type not in ("feed", "product")}
        except ValueError as exc:  # component not in the `chemicals` database
            issues.append(_error("unknown_component_data", "component", None, detail=str(exc)))
            return self._result(doc, False, issues)
        issues += th.issues + _estimated_formation(fs)
        for uid, (_, local) in own.items():
            issues += [replace(i, target=Target("unit", uid)) for i in local.issues if i not in th.issues]

        ins, outs = _connections(fs)
        try:
            # Units that sort, make or change particles need the solved fluid, so solids then go along with it.
            live = any(unit_models.handles_solids(u.type) for u in fs.units)
            solids = slurry.feeds(fs) if live else slurry._route(fs, ins, outs, frozenset(self.own_units))
        except slurry.SolidsError as exc:
            return self._result(doc, False, issues + [exc.issue])
        edges = [Edge(st.id, st.from_.unit, st.to.unit) for st in fs.streams]
        blocks = solve_plan([u.id for u in fs.units], edges, with_start(fs.streams))
        if live:  # start values for the solids of the loops
            solids.update(copy.deepcopy(self.solid_start))
        states: dict[str, _State] = {}
        unit_results: dict[str, dict[str, dict[str, Any]]] = {}
        profiles: dict[str, dict[str, Any]] = {}
        traces: dict[str, dict[str, Any] | tuple[Any, ...]] = {}
        unit_warnings: dict[str, list[Issue]] = {}
        failed: dict[str, tuple[Any, ...]] = {}  # steps of a unit whose last solve failed (T1408)
        loops: dict[str, _st.LoopLog] = {}

        from .scoped import inlet_details, unit_executor
        solve_unit = unit_executor(self, fs, th, own, ins, outs, states, solids, live,
                                   unit_results, profiles, traces, unit_warnings, failed)

        for block in blocks:
            problem = self._solve_block(block, fs, th, states, solve_unit, issues, loops, solids, live,
                                        unit_results, profiles, traces)
            if problem is not None:
                issues.append(problem)
                notes = {**{key: (log.build,) for key, log in loops.items()}, **failed}
                built = {key: _ut._build(found[0], found[1:]) for key, found in notes.items()}
                return self._result(doc, False, issues, {key: found for key, found in built.items() if found})

        for found in unit_warnings.values():
            issues += found
        traces.update({key: (log.build,) for key, log in loops.items()})
        # Build equipment traces once, from the final solve of each unit in a recycle.
        for uid, found in list(traces.items()):
            if isinstance(found, tuple):
                built = _ut._build(found[0], found[1:])
                if built is None:
                    del traces[uid]
                else:
                    traces[uid] = built
        for uid, (method, local) in {None: (fs, th), **own}.items():
            near = {sid: states[sid] for ports in (ins, outs) for sid in ports.get(uid, {}).values() if sid in states} if uid else states
            issues += _range_issues(method, local, near, uid)
        try:
            balance = flowsheet_balance(fs, th, states, unit_results, solids)
            if solids:
                json.dumps(balance, allow_nan=False)
        except (ArithmeticError, ValueError):
            if not solids:
                raise
            issues.append(_error("calculation_failed", "flowsheet", None, target=fs.name,
                                 detail="The slurry balance is outside the finite numeric range."))
            return self._result(doc, False, issues)
        issues += _balance_issues(balance)
        streams, stream_traces = {}, {}
        for sid, st in states.items():
            notes: dict[str, Any] = {}
            derived = stream_properties(th, st, notes)
            streams[sid] = {**_state_out(st, th.ids), **derived, **({"solids": solids[sid]} if sid in solids else {})}
            if derived and (built := _ut._build(_pt.stream, (th, st, notes, derived))):
                stream_traces[f"stream/{sid}"] = built
        for s in freezing.frozen_streams(fs):
            if s.id in states:
                streams[s.id] |= freezing.solid_properties(own[s.from_.unit][1] if s.from_.unit in own else th, states[s.id])
        # Drums say it themselves, and a decanter is there for it.
        apart = {s.id for s in fs.streams for end in (s.from_, s.to) if fs.unit(end.unit).type in {"flash", *_MULTIPHASE_PORTS}}
        both = [sid for sid, st in states.items() if sid not in apart and any(st is seen for seen in th.two_liquids)]
        if both:
            issues.append(_issue(Severity.INFO, "two_liquid_phases", "stream", both[0], target=both[0], streams=", ".join(both[:5]) + (", …" if len(both) > 5 else "")))
        issues += freezing.issues(fs, states, solids, lambda sid: own[fs.stream(sid).from_.unit][1] if fs.stream(sid).from_.unit in own else th)
        out = copy.deepcopy(doc)
        out["results"] = {
            "engine": self.name,
            "engine_version": self.version(),
            "converged": True,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "streams": streams,
            "units": unit_results,
            "balance": balance,
            **({"profiles": profiles} if profiles else {}),
            **({"traces": traces} if traces else {}),
        }
        return SimulationResult(True, out, issues, self.name, self.version(), stream_traces,
                                inlet_details=inlet_details(states, th.ids))

    def _solve_block(self, block, fs, th, states, solve_unit, issues, loops, solids, live,
                     unit_results, profiles, traces):
        if not block.is_loop:
            return solve_unit(block.units[0])
        log = _st.LoopLog(block.tears, self.recycle_method, self.tolerance, self.max_iterations)
        recycle(log)
        loops[f"recycle/{block.tears[0]}"] = log
        problem = self._converge(block, fs, th, states, solve_unit, issues, log)
        if problem is not None and problem.code == "recycle_pressure_falls":
            log.reason = "pressure_falls"
        if problem is None and live:
            problem = _settle_solids(block, solids, solve_unit)
        if problem is None and not live:
            # The loop left out the search for other steady states of its tanks and columns: only the warning is wanted (D643, D497).
            for uid in block.units:
                unit = fs.unit(uid)
                searched = "temperature" not in unit.specs if unit.type == "cstr" else unit.options.get("steady_state", "first") != "first"
                if searched and uid not in self.own_units:
                    kept = [(table, dict(table)) for table in (states, unit_results, profiles, traces)]
                    solve_unit(uid)
                    for table, before in kept:
                        table.clear()
                        table.update(before)
        return problem

    def _converge(self, block: Block, fs: Flowsheet, th: "_Thermo", states: dict[str, _State],
                  solve_unit: Callable[[str], Issue | None], issues: list[Issue], log: _st.LoopLog) -> Issue | None:
        """Iterate a recycle loop until its tear streams stop changing (see recycle.py)."""
        n = len(th.ids)
        for sid in block.tears:
            states[sid] = _initial_guess(fs.stream(sid), th)
        log.start = [(st.T, st.P, st.F) for st in (states[sid] for sid in block.tears)]
        acc = Accelerator(method="direct" if self.recycle_method == "newton" else self.recycle_method)
        residual = math.inf
        th.in_loop = True
        try:
            return self._iterate(block, fs, th, states, solve_unit, issues, acc, n, residual, log)
        finally:
            th.in_loop = False

    def _iterate(self, block, fs, th, states, solve_unit, issues, acc, n, residual, log):
        width = n + 2
        passes = 0
        plain: dict[str, _State] | None = None  # while a pass runs from extrapolated tears: what the units gave
        drops: list[dict[str, float]] = []  # loss of pressure of the tears in each pass
        for _ in range(self.max_iterations):
            x = {sid: states[sid] for sid in block.tears}
            before = dict(states) if self.recorder or plain else {}
            problem = next(filter(None, map(solve_unit, block.units)), None)
            passes += 1
            log.passes = passes
            if problem is not None:
                if plain is None:
                    return self._pressure_falls(drops) or problem
                # The unit refused an extrapolated stream, not one that the plant produced (D640).
                states.update({**before, **plain})
                plain = None
                acc.restart()
                log.refused += 1
                continue
            plain = None
            g = {sid: states[sid] for sid in block.tears}
            drops.append({sid: x[sid].P - st.P for sid, st in g.items()})
            residual = max(_residual(x[sid], g[sid], n) for sid in block.tears)
            if self.recorder:
                self.recorder(block, before, states, th.ids)
            # A stream that grows without end changes little in proportion: a change that the feed of the loop makes
            # visible is not a steady state.
            inside = set(block.units)
            fed = sum(states[s.id].F for s in fs.streams if s.to.unit in inside and s.from_.unit not in inside and s.id in states)
            moved_flow = max(abs(x[sid].F - g[sid].F) for sid in block.tears)
            log.rows.append((residual, moved_flow))
            log.row_passes.append(passes)
            log.handed_over = acc.handed_over
            settled = not fed or moved_flow <= 1e-3 * fed
            if residual <= self.tolerance and settled:
                # The last pass started from x ≈ g, so every stream in the loop is consistent.
                log.reason = "converged"
                issues.append(_issue(Severity.INFO, "recycle_converged", "stream", block.tears[0],
                                     streams=block.tears, iterations=acc.iterations + 1,
                                     method=self.recycle_method, passes=passes))
                return None
            xv = [v for sid in block.tears for v in _to_vector(x[sid], n)]
            gv = [v for sid in block.tears for v in _to_vector(g[sid], n)]
            if self.recycle_method == "newton" and acc.iterations >= 1:
                acc.iterations += 1
                solved = dict(states)

                def evaluate(v: list[float]) -> list[float]:
                    nonlocal passes
                    for k, sid in enumerate(block.tears):
                        states[sid] = _from_vector(v[k * width:(k + 1) * width], g[sid], th)
                    for uid in block.units:
                        if solve_unit(uid) is not None:
                            raise ValueError("loop pass failed")
                    passes += 1
                    log.passes = passes
                    return [val for sid in block.tears for val in _to_vector(states[sid], n)]

                try:
                    step = newton_step(xv, gv, evaluate)
                except Exception:  # a perturbed pass failed: substitute this time
                    step = None
                states.update(solved)
                new = step if step is not None else gv
            else:
                new = acc.next(xv, gv)
            if any(new[k * width + i] < 0.0 for k in range(len(block.tears)) for i in range(n)):
                new = gv  # acceleration overshot to a negative flow: take a plain step instead
            if new == gv:
                continue  # plain substitution: computed states are reused as they are
            try:
                moved = {sid: _from_vector(new[k * width:(k + 1) * width], g[sid], th)
                         for k, sid in enumerate(block.tears)}
            except Exception:  # flows and enthalpy were extrapolated to a state that does not exist: plain step
                continue
            states.update(moved)
            plain = g
        log.reason = "limit"
        return self._pressure_falls(drops) or _error(
            "recycle_not_converged", "stream", block.tears[0], target=block.tears[0],
            streams=block.tears, iterations=self.max_iterations, residual=float(f"{residual:.3g}"))

    @staticmethod
    def _pressure_falls(drops: list[dict[str, float]]) -> Issue | None:
        """A loop without a pump or compressor strong enough: say so, not only which unit gave up in the end."""
        sid = falling(drops)
        return _error("recycle_pressure_falls", "stream", sid, target=sid) if sid else None

    def _result(self, doc: OPDDocument, converged: bool, issues: list[Issue], traces: dict[str, Any] | None = None) -> SimulationResult:
        return SimulationResult(converged, doc, issues, self.name, self.version(), traces or {})


# ---------------------------------------------------------------------- helpers

def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


def _state_out(st: _State, ids: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "temperature": _q(st.T, "K"),
        "pressure": _q(st.P, "Pa"),
        "molar_flow": _q(st.F, "mol/s"),
    }
    if st.F > _ZERO_FLOW and st.zs is not None:
        out["vapor_fraction"] = _q(st.VF if st.VF is not None else 0.0, "1")
        out["mole_fractions"] = dict(zip(ids, st.zs))
    return out


def _stream_phases(th: "_Thermo", st: _State) -> Any:
    """Phases of a solved stream. T and P do not fix a pure or azeotropic stream on its
    saturation curve, so the flash is accepted only if it returns the stream's enthalpy. While all
    streams are solved together H and T are separate unknowns, and between two steps T and P decide."""
    specs: list[dict[str, float]] = [{"T": st.T, "P": st.P}, {"P": st.P, "VF": st.VF or 0.0},
                                     {"P": st.P, "H": st.H}]  # type: ignore[dict-item]
    for spec in specs:
        try:
            res = th.flash_raw(st.zs, **spec)  # type: ignore[arg-type]
            if abs(res.H() - st.H) <= 1.0 and abs(res.T - st.T) <= 0.01:  # J/mol, K
                return res
        except Exception:  # noqa: BLE001 — try the next specification
            continue
    if getattr(st, "unsettled", False):
        try:
            return th.flash_raw(st.zs, T=st.T, P=st.P)  # type: ignore[arg-type]
        except Exception:  # noqa: BLE001 — no phases at this point
            return None
    return None


def _phase_volume(th: "_Thermo", phase: Any, liquid: bool, T: float, P: float) -> float:
    """Molar volume, m³/mol; see `_Thermo.liquid_molar_volume` for liquids."""
    return th.liquid_molar_volume(phase.zs, T, P, phase) if liquid else phase.V()


def stream_properties(th: "_Thermo", st: _State, notes: dict[str, Any] | None = None) -> dict[str, Any]:
    """Derived properties of a solved stream (T140); a property that is unavailable is left out.

    Mass basis from molar masses. Density is total mass over total volume of the phases.
    Enthalpy and entropy are those of the property method (its reference state). Heat capacity
    and viscosity are given for a single phase only: a mixture of phases has no unique value.
    `notes` takes the phases and volumes behind the values, for the calculation steps (T1409)."""
    notes = {} if notes is None else notes
    if st.F <= _ZERO_FLOW or st.zs is None:
        return {}
    masses = [z * m / 1000 for z, m in zip(st.zs, th.constants.MWs)]
    mw = sum(masses)  # kg/mol
    ws = [m / mw for m in masses]
    values: dict[str, tuple[Any, str]] = {
        "mass_flow": (st.F * mw, "kg/s"), "molar_mass": (mw, "kg/mol")}
    if st.H is not None:
        values["molar_enthalpy"] = (st.H, "J/mol")
        values["enthalpy_flow"] = (st.F * st.H, "W")
        res = _stream_phases(th, st)
        if res is not None:
            vf = _vapor_fraction(res)
            two_liquids = len(getattr(res, "liquids", None) or []) > 1
            if two_liquids:
                th.two_liquids.append(st)
            # A saturated product re-flashes to a trace of the other phase; keep it single-phase.
            if st.VF in (0.0, 1.0) and abs(vf - st.VF) < 1e-4:
                vf = st.VF
            dense_gas = _supercritical(res)
            gas = res.liquid0 if dense_gas else res.gas
            props, single_gas, single_liquid = th.props, vf == 1.0, vf == 0.0 and not two_liquids
            notes.update(found=res, gas=gas, vapor_fraction=vf, two_liquids=two_liquids)

            def volume() -> float:
                parts = [("vapor", vf, _phase_volume(th, gas, False, st.T, st.P))] if vf > 0 else []
                if vf < 1:
                    parts.append(("liquid", 1 - vf, _phase_volume(th, res.liquid0, True, st.T, st.P)))
                    notes["liquid_volume"] = th.liquid_volume_from
                notes["volumes"] = parts
                return sum((share * V for _, share, V in parts), 0.0)

            def heat_capacity() -> float | None:
                if th.package == "IAPWS97":
                    return (gas if single_gas else res.liquid0).Cp_mass() * mw
                if single_gas:
                    return gas.Cp()
                return props.HeatCapacityLiquidMixture.mixture_property(st.T, st.P, st.zs, ws)

            def viscosity() -> float | None:
                model = props.ViscosityGasMixture if single_gas else props.ViscosityLiquidMixture
                return model.mixture_property(st.T, st.P, st.zs, ws)

            def attempt(name: str, unit: str, function: Callable[[], Any]) -> None:
                try:
                    values[name] = (function(), unit)
                except Exception:  # noqa: BLE001 — property not available for this stream
                    pass

            attempt("molar_volume", "m3/mol", volume)
            attempt("molar_entropy", "J/(mol*K)", res.S)
            if single_gas or single_liquid:
                attempt("molar_heat_capacity", "J/(mol*K)", heat_capacity)
                attempt("viscosity", "Pa*s", viscosity)
    V = values.pop("molar_volume", (None, ""))[0]
    if isinstance(V, (int, float)) and math.isfinite(V) and V > 0:
        values["density"] = (mw / V, "kg/m3")
        values["volumetric_flow"] = (st.F * V, "m3/s")
    positive = {"molar_heat_capacity", "viscosity"}
    out: dict[str, Any] = {name: _q(float(value), unit) for name, (value, unit) in values.items()
                           if isinstance(value, (int, float)) and math.isfinite(value)
                           and (value > 0 or name not in positive)}
    out["mass_fractions"] = dict(zip(th.ids, ws))
    return out


def _connections(fs: Flowsheet) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    """unit id → {port: stream id}, for inlets and outlets."""
    ins: dict[str, dict[str, str]] = {}
    outs: dict[str, dict[str, str]] = {}
    for s in fs.streams:
        outs.setdefault(s.from_.unit, {})[s.from_.port] = s.id
        ins.setdefault(s.to.unit, {})[s.to.port] = s.id
    return ins, outs


def _initial_guess(stream: Stream | None, th: "_Thermo") -> _State:
    """Tear-stream start value: the stream's own state if fully given, else empty."""
    st = stream.state if stream is not None else None
    if st and st.temperature and st.pressure and st.molar_flow and st.mole_fractions:
        zs = [float(st.mole_fractions.get(cid, 0.0)) for cid in th.ids]
        total = sum(zs)
        if total > 0 and st.molar_flow.value > 0:
            zs = [z / total for z in zs]
            return _scaled(th.flash(zs, T=st.temperature.value, P=st.pressure.value),
                           st.molar_flow.value)
    P = st.pressure.value if st and st.pressure else 101325.0
    T = st.temperature.value if st and st.temperature else 298.15
    return _empty(T, P)


def _to_vector(st: _State, n: int) -> list[float]:
    """Tear variables: component flows (mol/s), enthalpy flow (W), pressure (Pa)."""
    if st.F <= _ZERO_FLOW or st.zs is None:
        return [0.0] * n + [0.0, st.P]
    return [st.F * z for z in st.zs] + [st.F * st.H, st.P]  # type: ignore[operator]


def _from_vector(v: list[float], like: _State, th: "_Thermo") -> _State:
    n = len(th.ids)
    flows = [max(0.0, f) for f in v[:n]]
    F, Hdot, P = sum(flows), v[n], v[n + 1]
    if F <= _ZERO_FLOW:
        return _empty(like.T, P)
    zs = [f / F for f in flows]
    near = _flash_near(th, zs, P, Hdot / F, like.T)
    return _scaled(near or th.flash(zs, P=P, H=Hdot / F), F)


def _flash_near(th: "_Thermo", zs: list[float], P: float, H: float, T: float) -> _State | None:
    """P–H flash of a mixture by the secant method on T, from a temperature that is close (D640).

    The enthalpy of a mixture in equilibrium rises with T, so a temperature that gives H is the only one.
    None if a few P–T flashes do not find it; the general flash then searches the whole range."""
    if sum(z > 0 for z in zs) < 2:
        return None
    tolerance = 1e-9 * max(abs(H), 1e4)
    try:
        last: tuple[float, float] | None = None
        for _ in range(8):
            state = th.flash(zs, T=T, P=P)
            off = state.H - H
            if abs(off) <= tolerance:
                return state
            slope = (off - last[1]) / (T - last[0]) if last else 40.0  # J/(mol K), only for the first step
            if slope <= 0:
                return None
            last = T, off
            T -= max(-0.1 * T, min(0.1 * T, off / slope))
    except Exception:  # noqa: BLE001 — the general flash has its own ways around a failure
        pass
    return None


def changes(x: _State, g: _State, ids: list[str]) -> dict[str, float]:
    """Relative changes between two states of a stream: component flows, pressure, temperature."""
    n = len(ids)
    xv, gv = _to_vector(x, n), _to_vector(g, n)
    scale = max(sum(gv[:n]), sum(xv[:n]), _ZERO_FLOW)
    out = {cid: abs(a - b) / scale for cid, a, b in zip(ids, xv, gv)}
    out["pressure"] = abs(xv[n + 1] - gv[n + 1]) / max(abs(gv[n + 1]), 1.0)
    if x.F > _ZERO_FLOW and g.F > _ZERO_FLOW:
        out["temperature"] = abs(x.T - g.T) / max(g.T, 1.0)
    return out


def _residual(x: _State, g: _State, n: int) -> float:
    """Largest relative change of a tear stream."""
    return max(changes(x, g, [str(i) for i in range(n)]).values())


def _check_si(fs: Flowsheet) -> list[Issue]:
    from ..air_cooler import AIR_SPECS

    issues: list[Issue] = []

    def check(kind: str, id_: str, name: str, unit: str, extra=None, *, splitter=False) -> None:
        allowed = (_SI if extra is None else extra).get(name, _SI.get(name))
        if (name.startswith("split_") or name in _COLUMN_FEED_SPECS.values()
                or name in _COLUMN_DRAW_STAGES or name == "reboiler_vapor_fraction"):
            allowed = _FRACTION_UNITS
        if splitter:
            for prefix, basis in _SPLITTER_RATES.items():
                if name.startswith(prefix):
                    allowed = {basis}
        if allowed is not None and unit not in allowed:
            issues.append(_error("non_si_unit", kind, id_, target=id_, spec=name, unit=unit,
                                 expected=sorted(allowed)[0] if allowed else ""))

    for u in fs.units:
        for name, q in u.specs.items():
            check("unit", u.id, name, q.unit, AIR_SPECS if u.type == "air_cooler"
                  else unit_models.spec_units(u.type) if u.type in unit_models.MODELS else None,
                  splitter=u.type == "splitter")
    for s in fs.streams:
        if s.state is None:
            continue
        for name in ("temperature", "pressure", "molar_flow", "vapor_fraction"):
            q = getattr(s.state, name)
            if q is not None:
                check("stream", s.id, name, q.unit)
    return issues


def _missing(kind: str, id_: str, spec: str) -> Issue:
    return _error("missing_spec", kind, id_, target=id_, spec=spec)


def _one_of(u: Unit, names: tuple[str, ...], required: bool) -> list[Issue]:
    given = [n for n in names if n in u.specs]
    if len(given) > 1:
        return [_error("conflicting_specs", "unit", u.id, target=u.id, specs=given)]
    if required and not given:
        return [_missing("unit", u.id, " / ".join(names))]
    return []


def _splitter_basis(u: Unit) -> str:
    return next((prefix for prefix in _SPLITTER_RATES if any(n.startswith(prefix) for n in u.specs)),
                "split_")


def _check_splitter_specs(u: Unit, outs: dict[str, str]) -> list[Issue]:
    issues = []
    basis = _splitter_basis(u)
    given = {f"{basis}{p}" for p in outs} & u.specs.keys()
    for name in sorted(u.specs.keys() - given):
        issues.append(_error("unknown_spec", "unit", u.id, target=u.id, spec=name))
    if outs and len(outs) - len(given) != 1:
        if basis != "split_" and len(given) == len(outs):
            total = sum(u.specs[name].value for name in given)
            issues.append(_error(
                "calculation_failed", "unit", u.id, target=u.id,
                detail=f"{len(given)} of {len(outs)} outlets specified ({total:g} "
                       f"{_SPLITTER_RATES[basis]} total). Leave one outlet open"))
        else:
            issues.append(_error("split_needs_one_open_outlet", "unit", u.id, target=u.id))
    values = [u.specs[name].value for name in given]
    total = sum(values)
    if any(not math.isfinite(value) or value < 0 for value in values) or (
            basis == "split_" and total > 1 + 1e-9):
        issues.append(_error("invalid_split", "unit", u.id, target=u.id, sum=round(total, 6)))
    return issues


def _check_unit(u: Unit, ins: dict[str, str], outs: dict[str, str],
                comp_ids: list[str] | None = None) -> list[Issue]:
    issues: list[Issue] = []

    def need(port: str, ports: dict[str, str]) -> None:
        if port not in ports:
            issues.append(_error("unconnected_port", "unit", u.id, target=u.id, port=port))

    def no_extra(allowed: set[str], ports: dict[str, str]) -> None:
        for port in sorted(set(ports) - allowed):
            issues.append(_error("unknown_port", "unit", u.id, target=u.id, port=port,
                                 type=u.type))

    t = u.type
    if t in unit_models.MODELS:
        return unit_models.check(u, ins, outs, comp_ids or [])
    if t == "filter":
        return slurry._filter_issues(u, ins, outs)
    if t == "feed":
        need("out", outs)
        no_extra({"out"}, outs)
        no_extra(set(), ins)
    elif t == "product":
        need("in", ins)
        no_extra({"in"}, ins)
        no_extra(set(), outs)
    elif t == "mixer":
        if not any(p.startswith("in") for p in ins):
            need("in", ins)
        no_extra({p for p in ins if p.startswith("in")}, ins)
        need("out", outs)
        no_extra({"out"}, outs)
    elif t == "splitter":
        need("in", ins)
        no_extra({"in"}, ins)
        if len(outs) < 2:
            issues.append(_error("too_few_outlets", "unit", u.id, target=u.id, minimum=2))
        issues += _check_splitter_specs(u, outs)
    elif t in _MULTIPHASE_PORTS:
        need("in", ins)
        no_extra({"in"}, ins)
        outlets = set(_MULTIPHASE_PORTS[t])
        for p in sorted(outlets):
            need(p, outs)
        no_extra(outlets, outs)
        issues += _one_of(u, ("pressure", "pressure_drop"), required=t == "three_phase_flash")
        thermal = {"temperature"}
        if t == "three_phase_flash":
            thermal = {"temperature", "duty", "vapor_fraction"}
            issues += _one_of(u, tuple(sorted(thermal)), required=True)
        for name in sorted(set(u.specs) - thermal - {"pressure", "pressure_drop"}):
            issues.append(_error("unknown_spec", "unit", u.id, target=u.id, spec=name))
    elif t == "air_cooler":
        from ..air_cooler import AIR_SPECS, _check_air_specs

        need("in", ins)
        need("out", outs)
        no_extra({"in"}, ins)
        no_extra({"out"}, outs)
        issues += _one_of(u, ("temperature", "duty", "bundle_width"), required=True)
        issues += _one_of(u, ("pressure", "pressure_drop"), required=False)
        for name in sorted(set(u.specs) - {"temperature", "duty", "pressure", "pressure_drop"} - AIR_SPECS.keys()):
            issues.append(_error("unknown_spec", "unit", u.id, target=u.id, spec=name))
        for name, minimum in (("temperature", 0), ("pressure", 0), ("pressure_drop", 0), ("duty", None)):
            q = u.specs.get(name)
            maximum = 0 if name == "duty" else None
            if q is not None and (not math.isfinite(q.value) or
                                  (name in ("temperature", "pressure") and q.value <= 0) or
                                  (name == "pressure_drop" and q.value < 0) or
                                  (name == "duty" and q.value >= 0)):
                issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name,
                                     min=minimum, max=maximum))
        issues += _check_air_specs(u)
    elif t in ("heater", "valve", "flash"):
        need("in", ins)
        outlets = {"vapor", "liquid"} if t == "flash" else {"out"}
        for p in sorted(outlets):
            need(p, outs)
        no_extra({"in"}, ins)
        no_extra(outlets, outs)
        issues += _one_of(u, ("pressure", "pressure_drop"), required=t != "heater")
        if t in ("heater", "flash"):
            names = _THERMAL_SPECS + _HEATER_OFFSETS if t == "heater" else _THERMAL_SPECS
            issues += _one_of(u, names, required=True)
            for name in _HEATER_OFFSETS:
                if name not in u.specs:
                    continue
                value = u.specs[name].value
                if t != "heater":
                    issues.append(_error("unknown_spec", "unit", u.id, target=u.id, spec=name))
                elif not math.isfinite(value) or (name != "temperature_change" and value < 0):
                    issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name,
                                         min=None if name == "temperature_change" else 0, max=None))
        if t == "valve":
            mode = u.options.get("valve_sizing", "none")
            if mode in ("liquid", "gas"):
                fields = (*_VALVE_SPECS, "valve_xt") if mode == "gas" else _VALVE_SPECS
                for name in fields:
                    spec = u.specs.get(name)
                    maximum = None if name == "valve_diameter" else 1
                    if spec is None:
                        issues.append(_missing("unit", u.id, name))
                    elif not (math.isfinite(spec.value) and spec.value > 0
                              and (maximum is None or spec.value <= maximum)):
                        issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                             spec=name, min=0, max=maximum))
            elif mode != "none":
                issues.append(_error("invalid_option", "unit", u.id, target=u.id, option="valve_sizing"))
        if t == "flash" and u.options.get("vessel_sizing") is True:
            for name in _VESSEL_SIZING:
                spec = u.specs.get(name)
                maximum = 1 if name == "vessel_liquid_level" else None
                if spec is None:
                    issues.append(_missing("unit", u.id, name))
                elif not (math.isfinite(spec.value) and spec.value > 0 and (maximum is None or spec.value < maximum)):
                    issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name, min=0, max=maximum))
    elif t in ("expander", "pipe"):
        need("in", ins)
        need("out", outs)
        no_extra({"in"}, ins)
        no_extra({"out"}, outs)
        if t == "expander":
            issues += _one_of(u, ("pressure", "pressure_drop"), required=True)
        else:
            for name in ("pipe_length", "pipe_diameter", "pipe_roughness"):
                if name not in u.specs and name != "pipe_roughness":
                    issues.append(_missing("unit", u.id, name))
                elif name in u.specs and (u.specs[name].value < 0
                                         or (name != "pipe_roughness" and u.specs[name].value == 0)):
                    issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name, min=0, max=None))
            issues += _check_pipe_options(u)
    elif t in _DRIVER_UNITS:
        need("in", ins)
        need("out", outs)
        no_extra({"in"}, ins)
        no_extra({"out"}, outs)
        names = ("pressure", "pressure_increase", "pressure_ratio", "shaft_power") if t == "pump" else (
            "pressure", "pressure_increase")
        off = t == "pump" and u.options.get("switched_off") is True
        issues += _one_of(u, names, required=not off)
        for name, minimum in (("pressure_ratio", 1), ("shaft_power", 0)):
            if name not in u.specs:
                continue
            if t != "pump":
                issues.append(_error("unknown_spec", "unit", u.id, target=u.id, spec=name))
            elif not math.isfinite(u.specs[name].value) or u.specs[name].value < minimum:
                issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name,
                                     min=minimum, max=None))
        if "pressure_increase" in u.specs and u.specs["pressure_increase"].value < 0:
            issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                 spec="pressure_increase", min=0, max=None))
        if any(name in u.specs for name in _DRIVER_SPECS):
            for name in _DRIVER_SPECS:
                if name not in u.specs:
                    issues.append(_missing("unit", u.id, name))
            factor, efficiency = (u.specs.get(name) for name in _DRIVER_SPECS)
            if factor is not None and (not math.isfinite(factor.value) or factor.value < 1):
                issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                     spec="shaft_design_factor", min=1, max=None))
            if efficiency is not None and not 0 < efficiency.value <= 1:
                issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                     spec="driver_efficiency", min=0, max=1))
        if t == "multistage_compressor":
            for name in ("number_of_stages", "intercool_temperature"):
                if name not in u.specs:
                    issues.append(_missing("unit", u.id, name))
            stages = u.specs.get("number_of_stages")
            if stages is not None and (stages.value < 2 or not stages.value.is_integer()):
                issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                     spec="number_of_stages", min=2, max=None))
            intercool = u.specs.get("intercool_temperature")
            if intercool is not None and intercool.value <= 0:
                issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                     spec="intercool_temperature", min=0, max=None))
    elif t == "heat_exchanger":
        for p in ("hot_in", "cold_in"):
            need(p, ins)
        for p in ("hot_out", "cold_out"):
            need(p, outs)
        no_extra({"hot_in", "cold_in"}, ins)
        no_extra({"hot_out", "cold_out"}, outs)
        given = [n for n in ("hot_outlet_temperature", "cold_outlet_temperature", "duty", "ua")
                 if n in u.specs]
        if "u_overall" in u.specs or "area" in u.specs:
            if not ("u_overall" in u.specs and "area" in u.specs):
                issues.append(_missing("unit", u.id, "area" if "u_overall" in u.specs else "u_overall"))
            given.append("u_overall · area")
        geometry = u.options.get("geometry")
        if geometry is not None:
            for name in (exchanger_types if exchanger_types.is_typed(geometry) else hx_geometry).check(geometry):
                issues.append(_error("invalid_option", "unit", u.id, target=u.id, option=f"geometry.{name}"))
            rating = [n for n in given if n in ("ua", "u_overall · area")]
            if rating:
                issues.append(_error("conflicting_specs", "unit", u.id, target=u.id, specs=rating + ["geometry"]))
        if len(given) > 1:
            issues.append(_error("conflicting_specs", "unit", u.id, target=u.id, specs=given))
        elif not given and geometry is None:
            issues.append(_missing("unit", u.id, "hot_outlet_temperature / cold_outlet_temperature / duty / ua"))
        flow = u.options.get("flow", "counter_current")
        if flow not in ("counter_current", "co_current"):
            issues.append(_error("invalid_option", "unit", u.id, target=u.id, option="flow"))
        elif flow == "co_current" and isinstance(geometry, dict) and geometry.get("tube_passes", 1) != 1:
            issues.append(_error("hx_co_current_passes", "unit", u.id, target=u.id))
        zones = u.options.get("zones", _HX_ZONES)
        if not isinstance(zones, int) or isinstance(zones, bool) or not 1 <= zones <= 100:
            issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec="zones", min=1, max=100))
    elif t in ("component_splitter", "yield_reactor"):
        splitter = t == "component_splitter"
        outlets = {"top", "bottom"} if splitter else {"out"}
        need("in", ins)
        for p in sorted(outlets):
            need(p, outs)
        no_extra({"in"}, ins)
        no_extra(outlets, outs)
        issues += _one_of(u, ("pressure", "pressure_drop"), required=False)
        if not splitter:
            issues += _one_of(u, ("temperature", "duty"), required=True)
        allowed = {"temperature", "pressure", "pressure_drop"} | (set() if splitter else {"duty"})
        for name in sorted(set(u.specs) - allowed):
            issues.append(_error("unknown_spec", "unit", u.id, target=u.id, spec=name))
        issues += _check_fractions(u, "recoveries" if splitter else "yields", comp_ids or [])
    elif t == "conversion_reactor":
        need("in", ins)
        need("out", outs)
        no_extra({"in"}, ins)
        no_extra({"out"}, outs)
        issues += _one_of(u, ("pressure", "pressure_drop"), required=False)
        issues += _one_of(u, ("temperature", "duty"), required=True)
        issues += _check_reactions(u, comp_ids or [])
    elif t == "shortcut_column":
        need("in", ins)
        for p in ("distillate", "bottoms"):
            need(p, outs)
        no_extra({"in"}, ins)
        no_extra({"distillate", "bottoms"}, outs)
        for name in ("lk_recovery", "hk_recovery", "reflux_ratio_factor"):
            if name not in u.specs:
                issues.append(_missing("unit", u.id, name))
        for name in ("lk_recovery", "hk_recovery"):
            if name in u.specs and not 0 < u.specs[name].value < 1:
                issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name,
                                     min=0, max=1))
        if "pressure_drop" in u.specs and u.specs["pressure_drop"].value < 0:
            issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                 spec="pressure_drop", min=0, max=None))
        if "condenser_temperature" in u.specs and u.specs["condenser_temperature"].value <= 0:
            issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                 spec="condenser_temperature", min=0, max=None))
        if "reflux_ratio_factor" in u.specs and u.specs["reflux_ratio_factor"].value <= 1:
            issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                 spec="reflux_ratio_factor", min=1, max=None))
        lk, hk = u.options.get("light_key"), u.options.get("heavy_key")
        for name, key in (("light_key", lk), ("heavy_key", hk)):
            if not key:
                issues.append(_missing("unit", u.id, name))
            elif key not in (comp_ids or []):
                issues.append(_error("unknown_component", "unit", u.id, target=u.id,
                                     components=[key]))
        if lk and hk and lk == hk:
            issues.append(_error("same_keys", "unit", u.id, target=u.id))
    elif t in ("cstr", "pfr"):
        need("in", ins)
        need("out", outs)
        no_extra({"in"}, ins)
        no_extra({"out"}, outs)
        per = [r.get("per") == "catalyst_mass" for r in u.options.get("reactions") or [] if isinstance(r, dict)]
        if "volume" not in u.specs and not (per and all(per)):
            issues.append(_missing("unit", u.id, "volume"))
        if "catalyst_mass" not in u.specs and any(per):
            issues.append(_missing("unit", u.id, "catalyst_mass"))
        for name in ("volume", "catalyst_mass"):
            if name in u.specs and u.specs[name].value <= 0:
                issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name, min=0, max=None))
        issues += _one_of(u, ("temperature", "duty"), required=True)
        issues += _one_of(u, ("pressure", "pressure_drop"), required=False)
        if u.options.get("phase", "gas") not in ("gas", "liquid"):
            issues.append(_error("invalid_option", "unit", u.id, target=u.id, option="phase"))
        if u.options.get("steady_state", "cold") not in ("cold", "hot"):
            issues.append(_error("invalid_option", "unit", u.id, target=u.id, option="steady_state"))
        issues += _check_kinetics(u, comp_ids or [])
    elif t == "gibbs_reactor":
        need("in", ins)
        need("out", outs)
        no_extra({"in"}, ins)
        no_extra({"out"}, outs)
        if "temperature" not in u.specs:
            issues.append(_missing("unit", u.id, "temperature"))
        issues += _one_of(u, ("pressure", "pressure_drop"), required=False)
        for name in sorted(set(u.specs) - {"temperature", "pressure", "pressure_drop"}):
            issues.append(_error("unknown_spec", "unit", u.id, target=u.id, spec=name))
    elif t == "equilibrium_reactor":
        need("in", ins)
        need("out", outs)
        no_extra({"in"}, ins)
        no_extra({"out"}, outs)
        issues += _one_of(u, ("temperature", "duty"), required=True)
        issues += _one_of(u, ("pressure", "pressure_drop"), required=False)
        reactions = u.options.get("reactions")
        if not isinstance(reactions, list) or not reactions:
            issues.append(_missing("unit", u.id, "reactions"))
        else:
            for k, r in enumerate(reactions, start=1):
                stoich = r.get("stoichiometry") if isinstance(r, dict) else None
                if not isinstance(stoich, dict) or not stoich:
                    issues.append(_error("invalid_reaction", "unit", u.id, target=u.id, reaction=k))
                    continue
                unknown = sorted(c for c in stoich if c not in (comp_ids or []))
                if unknown:
                    issues.append(_error("unknown_component", "unit", u.id, target=u.id, components=unknown))
                corr = r.get("ln_k")
                if corr is not None and not (
                        isinstance(corr, dict) and corr and set(corr) <= {"a", "b", "c"}
                        and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in corr.values())):
                    issues.append(_error("invalid_option", "unit", u.id, target=u.id, option=f"ln_k {k}"))
        if u.options.get("phase", "gas") not in ("gas", "liquid"):
            issues.append(_error("invalid_option", "unit", u.id, target=u.id, option="phase"))
    elif t in _CONTACT_COLUMNS:
        contact_inlets, contact_outlets = _CONTACT_COLUMNS[t]
        for port in contact_inlets:
            need(port, ins)
        for port in contact_outlets:
            need(port, outs)
        no_extra(set(contact_inlets), ins)
        no_extra(set(contact_outlets), outs)
        for name in ("temperature", "number_of_stages"):
            spec = u.specs.get(name)
            if spec is None:
                issues.append(_missing("unit", u.id, name))
            elif name == "temperature" and not spec.value > 0:
                issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name, min=0, max=None))
            elif name == "number_of_stages" and not (spec.value >= 1 and spec.value.is_integer()):
                issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name, min=1, max=None))
        for name in sorted(u.specs.keys() - {"temperature", "number_of_stages", "pressure"}):
            issues.append(_error("unknown_spec", "unit", u.id, target=u.id, spec=name))
    elif t == "distillation_column":
        need("in", ins)
        for p in ("distillate", "bottoms"):
            need(p, outs)
        no_extra(set(_COLUMN_FEED_SPECS), ins)
        no_extra({"distillate", "bottoms", *_COLUMN_DRAW_PORTS}, outs)
        internals = u.options.get("column_internals", "none")
        if internals in ("trays", "packing"):
            for name in _COLUMN_SIZING[internals]:
                spec = u.specs.get(name)
                maximum = 1 if name == "column_tray_efficiency" else None
                if spec is None:
                    issues.append(_missing("unit", u.id, name))
                elif not (math.isfinite(spec.value) and spec.value > 0 and (maximum is None or spec.value <= maximum)):
                    issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name, min=0, max=maximum))
        elif internals != "none":
            issues.append(_error("invalid_option", "unit", u.id, target=u.id, option="column_internals"))
        for name in _COLUMN_SURROUNDINGS:
            if name in u.specs and not (math.isfinite(u.specs[name].value) and u.specs[name].value >= 0):
                issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name, min=0, max=None))
        if any(name in u.specs for name in _COLUMN_LOSS):
            issues += [_missing("unit", u.id, name) for name in _COLUMN_LOSS if name not in u.specs]
        if "condenser_subcooling" in u.specs and u.options.get("condenser_type") == "partial":
            # The liquid of a partial condenser is in equilibrium with the vapour product.
            issues.append(_error("unknown_spec", "unit", u.id, target=u.id, spec="condenser_subcooling"))
        if u.options.get("condenser_type", "total") not in ("total", "partial"):
            issues.append(_error("invalid_option", "unit", u.id, target=u.id, option="condenser_type"))
        reboiler = u.options.get("reboiler_type", "kettle")
        if reboiler not in ("kettle", "thermosiphon"):
            issues.append(_error("invalid_option", "unit", u.id, target=u.id, option="reboiler_type"))
        if reboiler == "thermosiphon":
            fraction = u.specs.get("reboiler_vapor_fraction")
            if fraction is None:
                issues.append(_missing("unit", u.id, "reboiler_vapor_fraction"))
            elif not 0 < fraction.value < 1:
                issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                     spec="reboiler_vapor_fraction", min=0, max=1))
        metric = u.options.get("column_target_metric", "fixed")
        names = ["number_of_stages"]
        if metric != "purity":
            names.append("reflux_ratio")
        if metric != "recovery":
            names.append("distillate_rate")
        if metric in ("purity", "recovery"):
            bounds = _COLUMN_TARGET_BOUNDS[metric]
            names.extend(("column_target_fraction", *bounds))
            if u.options.get("column_target_component") not in (comp_ids or []):
                issues.append(_error("invalid_option", "unit", u.id, target=u.id,
                                     option="column_target_component"))
            if u.options.get("column_target_product", "distillate") not in ("distillate", "bottoms"):
                issues.append(_error("invalid_option", "unit", u.id, target=u.id,
                                     option="column_target_product"))
            fraction = u.specs.get("column_target_fraction")
            if fraction is not None and not 0 < fraction.value < 1:
                issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                     spec="column_target_fraction", min=0, max=1))
            lower, upper = (u.specs.get(key) for key in bounds)
            if lower is not None and upper is not None and not 0 < lower.value < upper.value:
                issues.append(_error("column_target_bounds", "unit", u.id, target=u.id))
        elif metric != "fixed":
            issues.append(_error("invalid_option", "unit", u.id, target=u.id,
                                 option="column_target_metric"))
        for name in names:
            if name not in u.specs:
                issues.append(_missing("unit", u.id, name))
        n = u.specs["number_of_stages"].value if "number_of_stages" in u.specs else None
        if n is not None and (n != int(n) or n < 3):
            issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec="number_of_stages",
                                 min=3, max=None))
        stage_specs = [_COLUMN_FEED_SPECS[port] for port in _COLUMN_FEED_SPECS if port == "in" or port in ins]
        stage_specs.extend(f"{port}_stage" for port in _COLUMN_DRAW_PORTS if port in outs)
        for name in stage_specs:
            if name not in u.specs:
                issues.append(_missing("unit", u.id, name))
                continue
            stage = u.specs[name].value
            if stage != int(stage) or stage < 2 or (n is not None and stage > n - 1):
                issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name,
                                     min=2, max=(int(n) - 1) if n else None))
        rate_specs = [f"{port}_rate" for port in _COLUMN_DRAW_PORTS if port in outs]
        for name in rate_specs:
            if name not in u.specs:
                issues.append(_missing("unit", u.id, name))
        for name in ("reflux_ratio", "distillate_rate", *rate_specs):
            if name not in names and name not in rate_specs:
                continue
            if name in u.specs and u.specs[name].value <= 0:
                issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=name,
                                     min=0, max=None))
    if "vapor_fraction" in u.specs and not 0 <= u.specs["vapor_fraction"].value <= 1:
        issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                             spec="vapor_fraction", min=0, max=1))
    if "efficiency" in u.specs and not 0 < u.specs["efficiency"].value <= 1:
        issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec="efficiency",
                             min=0, max=1))
    return issues


def _check_kinetics(u: Unit, comp_ids: list[str]) -> list[Issue]:
    reactions = u.options.get("reactions")
    if not isinstance(reactions, list) or not reactions:
        return [_missing("unit", u.id, "reactions")]
    issues: list[Issue] = []
    for k, r in enumerate(reactions, start=1):
        stoich = r.get("stoichiometry") if isinstance(r, dict) else None
        if not isinstance(stoich, dict) or not stoich:
            issues.append(_error("invalid_reaction", "unit", u.id, target=u.id, reaction=k))
            continue
        orders = r.get("orders") or {}
        unknown = sorted(c for c in list(stoich) + list(orders) if c not in comp_ids)
        if unknown:
            issues.append(_error("unknown_component", "unit", u.id, target=u.id, components=unknown))
        k0, Ea = r.get("k0"), r.get("Ea", 0.0)
        if not isinstance(k0, (int, float)) or k0 <= 0:
            issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=f"k0 {k}", min=0, max=None))
        # Lumped constants of published laws have negative energies and orders (D800).
        if not isinstance(Ea, (int, float)) or not math.isfinite(Ea):
            issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=f"Ea {k}", min=None, max=None))
        if any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in orders.values()):
            issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=f"orders {k}", min=None, max=None))
        issues += _check_rate_law_options(u, k, r, orders, comp_ids)
    return issues


def _check_rate_law_options(u: Unit, k: int, r: dict[str, Any], orders: dict[str, Any],
                            comp_ids: list[str]) -> list[Issue]:
    """The optional parts of a rate law (T148, T222): basis, per, reverse, equilibrium, adsorption, eley_rideal."""
    issues: list[Issue] = []

    def invalid(option: str) -> None:
        issues.append(_error("invalid_option", "unit", u.id, target=u.id, option=f"{option} {k}"))

    def number(v: Any, low: float | None = None) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and (low is None or v >= low)

    def term(t: Any, constant: str, energy: str, lowest_order: float | None) -> bool:
        return (isinstance(t, dict) and number(t.get(constant), 0) and number(t.get(energy, 0.0))
                and isinstance(t.get("orders") or {}, dict)
                and all(c in comp_ids and number(v, lowest_order) for c, v in (t.get("orders") or {}).items()))

    if r.get("basis", "concentration") not in ("concentration", "partial_pressure"):
        invalid("basis")
    if r.get("per", "volume") not in ("volume", "catalyst_mass"):
        invalid("per")
    gas = u.options.get("phase", "gas") == "gas"
    if r.get("basis") == "partial_pressure" and not gas:
        invalid("basis")
    if r.get("reverse") is not None and not term(r["reverse"], "k0", "Ea", 0):
        invalid("reverse")
    equilibrium = r.get("equilibrium")
    if equilibrium is not None:
        if not isinstance(equilibrium, dict) or not gas or r.get("reverse") is not None:
            invalid("equilibrium")
        elif not any(nu < 0 and orders.get(c, 0) > 0 for c, nu in r["stoichiometry"].items()):
            # Orders left out: the forward rate would not see its reactants at all.
            issues.append(_error("equilibrium_orders", "unit", u.id, target=u.id, reaction=k))
    adsorption = r.get("adsorption")
    if adsorption is not None:
        terms = adsorption.get("terms") if isinstance(adsorption, dict) else None
        if (not isinstance(terms, list) or not terms or not all(term(t, "K0", "dH", None) for t in terms)
                or not number(adsorption.get("exponent", 1.0), 0)):
            invalid("adsorption")
    if "eley_rideal" in r:
        try:
            _eley_rideal_terms(r, comp_ids)
        except KineticsError as exc:
            invalid(exc.params["option"])
    return issues


def _check_reactions(u: Unit, comp_ids: list[str]) -> list[Issue]:
    reactions = u.options.get("reactions")
    if not isinstance(reactions, list) or not reactions:
        return [_missing("unit", u.id, "reactions")]
    issues: list[Issue] = []
    for k, r in enumerate(reactions, start=1):
        stoich = r.get("stoichiometry") if isinstance(r, dict) else None
        key, conv = (r.get("key"), r.get("conversion")) if isinstance(r, dict) else (None, None)
        if not isinstance(stoich, dict) or not stoich:
            issues.append(_error("invalid_reaction", "unit", u.id, target=u.id, reaction=k))
            continue
        unknown = sorted(c for c in stoich if c not in comp_ids)
        if unknown:
            issues.append(_error("unknown_component", "unit", u.id, target=u.id, components=unknown))
        if key not in stoich or not isinstance(stoich.get(key), (int, float)) or stoich[key] >= 0:
            issues.append(_error("invalid_reaction_key", "unit", u.id, target=u.id, reaction=k))
        if not isinstance(conv, (int, float)) or not 0 <= conv <= 1:
            issues.append(_error("out_of_range", "unit", u.id, target=u.id,
                                 spec=f"conversion {k}", min=0, max=1))
    return issues


def _check_fractions(u: Unit, option: str, comp_ids: list[str]) -> list[Issue]:
    """`options[option]` is {component: number between 0 and 1}; mass yields must add up to 1."""
    values = u.options.get(option)
    if not isinstance(values, dict) or not values:
        return [_missing("unit", u.id, option)]
    issues: list[Issue] = []
    unknown = sorted(c for c in values if c not in comp_ids)
    if unknown:
        issues.append(_error("unknown_component", "unit", u.id, target=u.id, components=unknown))
    bad = [c for c, v in values.items()
           if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 1]
    for c in bad:
        issues.append(_error("out_of_range", "unit", u.id, target=u.id, spec=f"{option} {c}", min=0, max=1))
    if option == "yields" and not bad and abs(math.fsum(values.values()) - 1) > _YIELD_TOLERANCE:
        issues.append(_error("yields_sum", "unit", u.id, target=u.id, sum=round(math.fsum(values.values()), 6)))
    return issues


def _check_feed_stream(s: Stream) -> list[Issue]:
    st = s.state
    issues: list[Issue] = []
    for name in ("pressure", "molar_flow", "mole_fractions"):
        if st is None or getattr(st, name) is None:
            issues.append(_missing("stream", s.id, name))
    has_T = st is not None and st.temperature is not None
    has_VF = st is not None and st.vapor_fraction is not None
    if not has_T and not has_VF:
        issues.append(_missing("stream", s.id, "temperature / vapor_fraction"))
    if has_T and has_VF:
        issues.append(_error("conflicting_specs", "stream", s.id, target=s.id,
                             specs=["temperature", "vapor_fraction"]))
    if st is not None and st.molar_flow is not None and st.molar_flow.value < 0:
        issues.append(_error("out_of_range", "stream", s.id, target=s.id, spec="molar_flow",
                             min=0, max=None))
    return issues


def calculate_unit(u: Unit, inlets: dict[str, _State], outs: dict[str, str], fs: Flowsheet, th: _Thermo, own: Any, custom: Any,
                   parts: dict[str, dict[str, Any]], live: bool, fed: dict[str, Any]) -> tuple[dict[str, _State], dict[str, Any], dict[str, Any]]:
    """Outlet states by port, results, and the solids that leave by port. `own` is the flowsheet and property method of a unit
    with one of its own, `custom` the definition of a unit of the user, `parts` the solids that enter by port. With `live`
    the solids are calculated with the unit; otherwise they were routed before. `fed` holds those of the feeds, by stream."""
    method, mine = own or (fs, th)
    carried: dict[str, Any] = {}
    if mine is not th:
        mine.in_loop = th.in_loop
        outside, inlets = inlets, {port: _in_method(st, th, mine) for port, st in inlets.items()}
    if custom is not None:
        outlets, results = own_units.solve(custom, u, inlets, outs, mine)
    elif unit_models.handles_solids(u.type):
        outlets, results = unit_models.solve(u, inlets, outs, mine, method, parts)
    else:
        outlets, results = _SOLVERS[u.type](u, inlets, outs, mine, method)
    if live:
        if unit_models.handles_solids(u.type):
            carried = results.pop(unit_models.SOLIDS, {})
        elif u.type == "feed":
            carried = {port: fed[sid] for port, sid in outs.items() if sid in fed}
        else:
            incoming = [part for part in parts.values() if part]
            carried = slurry.carry(u, incoming, outs, custom is not None) if incoming else {}
    if u.type in {"mixer", "heater", "valve", "pump"} and any(parts.values()):
        outlets["out"] = _slurry_energy(u, inlets, parts, outlets["out"], results, mine)
    if custom is None and u.type in _DRIVER_UNITS and "shaft_design_factor" in u.specs:
        if outlets["out"].P < inlets["in"].P:
            raise _InputError(_error("out_of_range", "unit", u.id, target=u.id, spec="pressure", min=inlets["in"].P, max=None))
        _add_driver_rating(u, results)
    if mine is not th:
        inside, outlets = outlets, {port: _in_method(st, mine, th) for port, st in outlets.items()}
        results[METHOD_CHANGE] = _q(_enthalpy_shift(inside, outlets) - _enthalpy_shift(inlets, outside), "W")
        moved = [outs[port] for port, st in outlets.items() if st.zs and abs(st.VF - inside[port].VF) > 0.01]
        if moved:
            results.setdefault(_WARNINGS, []).append(_issue(
                Severity.WARNING, "method_phase_change", "unit", u.id, target=u.id, streams=", ".join(moved)))
    return outlets, results, carried


def _settle_solids(block: Block, solids: dict[str, Any], solve_unit: Callable[[str], Issue | None]) -> Issue | None:
    """Repeat a solved loop until the solids of its tear streams, class by class, stop changing."""
    def held() -> list[dict[tuple[str, float], float]]:
        return [{(name, p["size"]): s["mass_flow"] * p["passing"] for name, s in solids.get(sid, {}).items() for p in (s.get("psd") or [{"size": 0.0, "passing": 1.0}])}
                for sid in block.tears]

    before = held()
    for _ in range(1000):
        for uid in block.units:
            problem = solve_unit(uid)
            if problem is not None:
                return problem
        now = held()
        scale = max([v for row in now for v in row.values()] + [1e-12])
        change = max((abs(a.get(k, 0.0) - b.get(k, 0.0)) for a, b in zip(now, before) for k in a.keys() | b.keys()), default=0.0)
        if not math.isfinite(scale) or scale > 1e9:
            break
        if change <= 1e-9 * scale:
            return None
        before = now
    return slurry.SolidsError(block.units[0], "A recycle receiving solids needs a finite purge.", "solids_recycle").issue


def _outlet_pressure(u: Unit, P_in: float) -> float:
    if "pressure" in u.specs:
        return u.specs["pressure"].value
    if "pressure_drop" in u.specs:
        return P_in - u.specs["pressure_drop"].value
    return P_in


def _require_positive_pressure(u: Unit, P: float) -> None:
    if P <= 0:
        raise _InputError(_error("out_of_range", "unit", u.id, target=u.id, spec="pressure",
                                 min=0, max=None))


# ---------------------------------------------------------------------- unit solvers
# Each solver: (unit, inlet states by port, outlet stream ids by port, thermo, flowsheet)
#   → ({outlet port: state}, {result name: quantity})

Solver = Callable[[Unit, dict[str, _State], dict[str, str], _Thermo, Flowsheet],
                  tuple[dict[str, _State], dict[str, dict[str, Any]]]]


def _solve_feed(u, inlets, outs, th, fs):
    s = fs.stream(outs["out"])
    assert s is not None and s.state is not None
    st = s.state
    zs = [float((st.mole_fractions or {}).get(cid, 0.0)) for cid in th.ids]
    total = sum(zs)
    zs = [z / total for z in zs]  # check_references already enforced |Σz − 1| ≤ 1e-6
    P = st.pressure.value  # type: ignore[union-attr]
    F = st.molar_flow.value  # type: ignore[union-attr]
    if st.temperature is not None:
        state = th.flash(zs, T=st.temperature.value, P=P)
    else:
        state = th.flash(zs, P=P, VF=st.vapor_fraction.value)  # type: ignore[union-attr]
    return {"out": _scaled(state, F)}, {}


def _solve_filter(u, inlets, outs, th, fs):
    feed = inlets["in"]
    if feed.F > _ZERO_FLOW:
        phases = _stream_phases(th, feed)
        if ((feed.VF or 0.0) > 1e-9 or phases is None or phases.liquid0 is None
                or len(getattr(phases, "liquids", (phases.liquid0,))) != 1):
            raise slurry.SolidsError(u.id, "Filter requires a single-liquid carrier.", "solids_filter_liquid")
    liquid = u.specs["cake_liquid_fraction"].value
    return {"cake": _scaled(feed, feed.F * liquid),
            "filtrate": _scaled(feed, feed.F * (1 - liquid))}, {}


def _slurry_energy(u, inlets, parts, out, results, th):
    """Correct the carrier-only solution at fixed duty, or report the slurry duty."""
    carriers = [(part, inlets[port].T) for port, part in parts.items() if part]
    if out.F <= _ZERO_FLOW and u.type == "pump":
        raise slurry.SolidsError(u.id, "A slurry pump requires a flowing liquid carrier.")
    if out.F <= _ZERO_FLOW and u.type == "heater" and not {"temperature", "temperature_change"}.intersection(u.specs):
        raise slurry.SolidsError(u.id, "This thermal specification requires a flowing fluid carrier.")
    changes = [out.T - temperature for _, temperature in carriers]
    if not any(changes):
        return out

    if u.type == "heater" and "duty" not in u.specs:
        duty = results["duty"]["value"] + math.fsum(
            slurry._sensible_change(part, u.id, delta) for (part, _), delta in zip(carriers, changes))
        if not math.isfinite(duty):
            raise slurry.SolidsError(u.id, "Slurry duty is outside the finite numeric range.")
        results["duty"] = _q(duty, "W")
    else:
        capacities = [(slurry._heat_capacity(part, u.id), T) for part, T in carriers]
        total = math.fsum(c for c, _ in capacities)
        reference = math.fsum((c / total) * T for c, T in capacities)
        if out.F <= _ZERO_FLOW:
            out = _empty(reference, out.P)
        else:
            from scipy.optimize import brentq

            # Solve in carrier enthalpy so the flash can traverse a latent-heat interval.
            H = out.H
            other = th.flash(out.zs, P=out.P, T=reference).H

            def residual(h):
                st = th.flash(out.zs, P=out.P, H=h)
                return (h - H) * out.F + total * (st.T - reference)

            lo, hi = sorted((H, other))
            # Carrier and solids already at one temperature: both ends are zero but for rounding.
            h = brentq(residual, lo, hi) if residual(lo) * residual(hi) < 0 else min((lo, hi), key=lambda x: abs(residual(x)))
            if abs(residual(h)) > 1e-6 * max(1.0, abs(total * (out.T - reference))):
                raise slurry.SolidsError(u.id, "Could not close the slurry energy balance.")
            out = _scaled(th.flash(out.zs, P=out.P, H=h), out.F)
        results["temperature"] = _q(out.T, "K")
        if "vapor_fraction" in results:
            results["vapor_fraction"] = _q(out.VF or 0.0, "1")
        if u.type == "valve":
            results.update(_valve_rating(u, inlets["in"], out, th))
    # The carrier-only trace omits the sensible heat of the solid phase.
    results.pop(_TRACE, None)
    return out


def _solve_product(u, inlets, outs, th, fs):
    return {}, {}


def _solve_mixer(u, inlets, outs, th, fs):
    streams = [s for s in inlets.values()]
    flowing = [s for s in streams if s.F > _ZERO_FLOW]
    # An empty inlet has no physical pressure, so it does not set the mixer pressure.
    P = (u.specs["pressure"].value if "pressure" in u.specs
         else min(s.P for s in (flowing or streams)))
    _require_positive_pressure(u, P)
    if not flowing:
        return {"out": _empty(min(s.T for s in streams), P)}, {}
    F = sum(s.F for s in flowing)
    n = len(th.ids)
    zs = [sum(s.F * s.zs[k] for s in flowing) / F for k in range(n)]  # type: ignore[index]
    H = sum(s.F * s.H for s in flowing) / F  # type: ignore[operator]
    state = th.flash(zs, P=P, H=H)
    names = _inlet_names(u, fs)
    rows = [(names.get(port, port), st) for port, st in inlets.items()]
    steps = [
        _tr.step("mixer.material_balance", {"molar_flow": _tr.q(F, "mol/s")},
                 _tr.table([("molar_flow", "mol/s")], [(sid, [st.F]) for sid, st in rows])),
        _tr.step("mixer.composition", None,
                 _tr.table([("mole_fraction", "1")], [(cid, [z]) for cid, z in zip(th.ids, zs)])),
        _tr.step("mixer.energy_balance", {"enthalpy_out": _tr.q(H, "J/mol")},
                 _tr.table([("molar_flow", "mol/s"), ("enthalpy", "J/mol")],
                           [(sid, [st.F, st.H if st.H is not None else 0.0]) for sid, st in rows])),
        _tr.step("mixer.pressure_spec" if "pressure" in u.specs else "mixer.pressure_lowest",
                 {"pressure": _tr.q(P, "Pa")}),
        _tr.step("common.flash_ph", {"pressure": _tr.q(P, "Pa"), "enthalpy_out": _tr.q(H, "J/mol"),
                                     "temperature": _tr.q(state.T, "K"),
                                     "vapor_fraction": _tr.q(state.VF or 0.0, "1")}),
    ]
    return {"out": _scaled(state, F)}, {
        "temperature": _q(state.T, "K"),
        "pressure": _q(P, "Pa"),
        _TRACE: _tr.trace(steps, ["felder"]),
    }


def _solve_splitter(u, inlets, outs, th, fs):
    feed = inlets["in"]
    basis = _splitter_basis(u)
    if basis != "split_":
        return _splitter_by_rate(u, feed, outs, th, basis)
    fractions = {p: u.specs[f"split_{p}"].value for p in outs if f"split_{p}" in u.specs}
    rest = [p for p in outs if p not in fractions][0]
    fractions[rest] = max(0.0, 1.0 - sum(fractions.values()))
    steps = [
        _tr.step("splitter.fractions", {"molar_flow": _tr.q(feed.F, "mol/s")},
                 _tr.table([("fraction", "1"), ("molar_flow", "mol/s")],
                           [(outs[p], [f, feed.F * f]) for p, f in fractions.items()])),
        _tr.step("splitter.rest", {"fraction": _tr.q(fractions[rest], "1")}),
        _tr.step("splitter.same_state", {"temperature": _tr.q(feed.T, "K"),
                                         "pressure": _tr.q(feed.P, "Pa")}),
    ]
    return {p: _scaled(feed, feed.F * f) for p, f in fractions.items()}, {
        **{f"split_{p}": _q(f, "1") for p, f in fractions.items()},
        _TRACE: _tr.trace(steps, ["felder"]),
    }


def _splitter_by_rate(u, feed, outs, th, basis):
    """Nonselective material balance on molar or mass flow (Felder et al., ch. 4)."""
    unit = _SPLITTER_RATES[basis]
    rates = {p: u.specs[f"{basis}{p}"].value for p in outs if f"{basis}{p}" in u.specs}
    rest = next(p for p in outs if p not in rates)
    available = feed.F
    if basis == "mass_flow_" and feed.zs is not None:
        available *= sum(z * mw for z, mw in zip(feed.zs, th.constants.MWs)) / 1000
    total = sum(rates.values())
    if feed.F <= _ZERO_FLOW:
        rates = dict.fromkeys(rates, 0.0)
        available = total = 0.0
    elif total > available:
        if total - available > 4 * math.ulp(available):
            raise _InputError(_error(
                "calculation_failed", "unit", u.id, target=u.id,
                detail=f"Specified outlet flow {total:.12g} {unit} exceeds feed flow "
                       f"{available:.12g} {unit}"))
        rates = {p: rate * (available / total) for p, rate in rates.items()}
        total = available
    rates[rest] = available - total
    fractions = {p: rate / available if available else float(p == rest) for p, rate in rates.items()}
    flow = {p: feed.F * f for p, f in fractions.items()}
    steps = [
        _tr.step(f"splitter.{basis[:-1]}", {basis[:-1]: _q(available, unit)},
                 _tr.table([("fraction", "1"), (basis[:-1], unit)],
                           [(outs[p], [fractions[p], rates[p]]) for p in fractions])),
        _tr.step("splitter.rest", {"fraction": _q(fractions[rest], "1")}),
        _tr.step("splitter.same_state", {"temperature": _q(feed.T, "K"), "pressure": _q(feed.P, "Pa")}),
    ]
    return {p: _scaled(feed, F) for p, F in flow.items()}, {
        **{f"split_{p}": _q(f, "1") for p, f in fractions.items()},
        **{f"{basis}{p}": _q(rate, unit) for p, rate in rates.items()},
        _TRACE: _tr.trace(steps, ["felder"]),
    }


def _thermal_spec(u: Unit, feed: _State, P: float) -> dict[str, float]:
    """The flash specification (besides zs) for heater and flash units."""
    if "temperature" in u.specs:
        return {"T": u.specs["temperature"].value, "P": P}
    if "vapor_fraction" in u.specs:
        return {"P": P, "VF": u.specs["vapor_fraction"].value}
    duty = u.specs["duty"].value
    return {"P": P, "H": feed.H + duty / feed.F}  # type: ignore[operator]


def _heater_offset(u, feed, P, th, mode):
    """Translate an offset to the existing P-T or saturation flash boundary."""
    difference = u.specs[mode].value
    values = {mode: _q(difference, "K")}
    if mode == "temperature_change":
        T = feed.T + difference
        values["temperature_in"] = _q(feed.T, "K")
    else:
        vf = 0.0 if mode == "subcooling" else 1.0
        point = "bubble" if vf == 0 else "dew"
        try:
            if feed.F <= _ZERO_FLOW or feed.zs is None:
                raise ValueError("no fluid composition")
            saturated = th.flash_raw(feed.zs, P=P, VF=vf)
            if (not pressure_search.in_equilibrium(saturated, feed.zs, vf)
                    or abs(_vapor_fraction(saturated) - vf) > 1e-7
                    or saturated.gas.V() <= saturated.liquid0.V() * (1 + 1e-6)):
                raise ValueError("no distinct vapour-liquid equilibrium")
        except Exception as exc:
            raise _InputError(_error(
                "calculation_failed", "unit", u.id, target=u.id,
                detail=f"No {point} point at {P:g} Pa for {mode}")) from exc
        T = saturated.T + (-difference if vf == 0 else difference)
        values["saturation_temperature"] = _q(saturated.T, "K")
        if difference == 0:
            return {"P": P, "VF": vf}, _State(T, P, feed.F, feed.zs, saturated.H(), vf), values
    if not math.isfinite(T) or T <= 0:
        raise _InputError(_error("out_of_range", "unit", u.id, target=u.id,
                                 spec=mode, min=None, max=None))
    return {"P": P, "T": T}, None, values


def _solve_heater(u, inlets, outs, th, fs):
    feed = inlets["in"]
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    mode = next((name for name in _HEATER_OFFSETS if name in u.specs), None)
    if mode:
        spec, out, values = _heater_offset(u, feed, P, th, mode)
        mode_result = {mode: values[mode]}
        step_values = {"temperature_offset" if key == mode else key: q for key, q in values.items()}
        mode_step = [_tr.step(f"heater.{mode}", {**step_values, "temperature": _q(
            out.T if out else spec["T"], "K")})]
    else:
        mode_result, mode_step = {}, []
    if feed.F <= _ZERO_FLOW:
        temperature = u.specs.get("temperature")
        T = spec["T"] if mode else (temperature.value if temperature else feed.T)
        results = {"duty": _q(0.0, "W"), **mode_result}
        if mode_step:
            results[_TRACE] = _tr.trace(mode_step, [])
        return {"out": _empty(T, P)}, results
    if not mode:
        spec, out = _thermal_spec(u, feed, P), None
    if out is None:
        out = _scaled(th.flash(feed.zs, **spec), feed.F)  # type: ignore[arg-type]
    duty = feed.F * (out.H - feed.H)  # type: ignore[operator]
    steps = [_pressure_step(u, feed.P, P), *mode_step, _spec_step(spec, feed, out.T, out.VF, out.H),
             _energy_step(feed, out.H, duty)]  # type: ignore[arg-type]
    return {"out": out}, {
        **mode_result,
        "duty": _q(duty, "W"),
        "temperature": _q(out.T, "K"),
        "pressure": _q(P, "Pa"),
        "vapor_fraction": _q(out.VF, "1"),
        _TRACE: _tr.trace(steps, ["felder"]),
    }


def _wrong_way(u: Unit, wrong: bool) -> dict[str, Any]:
    """Warn when a pump or compressor lowers the pressure or a valve raises it: the balance closes, the machine does not exist."""
    return {_WARNINGS: [_issue(Severity.WARNING, "pressure_wrong_way", "unit", u.id, target=u.id)]} if wrong else {}


def _solve_valve(u, inlets, outs, th, fs):
    feed = inlets["in"]
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    if feed.F <= _ZERO_FLOW:
        return {"out": _empty(feed.T, P)}, {}
    out = _scaled(th.flash(feed.zs, P=P, H=feed.H), feed.F)  # type: ignore[arg-type]
    return {"out": out}, {
        **_wrong_way(u, P > feed.P * (1 + 1e-9)),
        **_valve_rating(u, feed, out, th),
        _TRACE: (_ut._valve, u, feed, out),
        "temperature": _q(out.T, "K"),
        "pressure": _q(P, "Pa"),
        "pressure_drop": _q(feed.P - P, "Pa"),
        "vapor_fraction": _q(out.VF, "1"),
    }


def _valve_rating(u: Unit, feed: _State, out: _State, th: _Thermo) -> dict[str, Any]:
    """IEC 60534 line-size control valve, with positive pressure drop and a single-phase inlet."""
    mode = u.options.get("valve_sizing", "none")
    if mode == "none":
        return {}
    from fluids.constants import R
    from fluids.control_valve import size_control_valve_g, size_control_valve_l

    def unavailable(code: str) -> dict[str, Any]:
        return {_WARNINGS: [_issue(Severity.WARNING, code, "unit", u.id, target=u.id)]}

    if feed.P <= out.P:
        return unavailable("valve_sizing_pressure")
    if feed.VF is None or (mode == "gas" and feed.VF < 1 - 1e-8) or (mode == "liquid" and feed.VF > 1e-8):
        return unavailable("valve_sizing_phase")

    diameter, fl, fd = (u.specs[name].value for name in _VALVE_SPECS)
    args = dict(P1=feed.P, P2=out.P, D1=diameter, D2=diameter, d=diameter, FL=fl, Fd=fd, full_output=True)
    try:
        state = th.flash_raw(feed.zs, T=feed.T, P=feed.P)
        if mode == "gas":
            gas = state.liquid0 if _supercritical(state) else state.gas
            q_standard = feed.F * R * 273.15 / 101325
            gamma, compressibility, viscosity = gas.Cp() / gas.Cv(), gas.Z(), gas.mu()
            if not all(math.isfinite(v) and v > 0 for v in (gamma, compressibility, viscosity)):
                return unavailable("valve_sizing_properties")
            result = size_control_valve_g(
                T=feed.T, MW=gas.MW(), mu=viscosity, gamma=gamma, Z=compressibility, Q=q_standard,
                xT=u.specs["valve_xt"].value, **args,
            )
        else:
            active = [i for i, z in enumerate(feed.zs) if z > 1e-12]
            if len(active) != 1:
                return unavailable("valve_sizing_pure_liquid")
            i = active[0]
            liquid = state.liquid0
            psat = th.props.VaporPressures[i](feed.T)
            pc = th.constants.Pcs[i]
            viscosity = liquid.mu()
            volume = th.liquid_molar_volume(liquid.zs, feed.T, feed.P, liquid)
            if not all(math.isfinite(v) and v > 0 for v in (psat, pc, viscosity, volume)) or psat >= pc:
                return unavailable("valve_sizing_properties")
            result = size_control_valve_l(
                rho=liquid.MW() / 1000 / volume, Psat=psat, Pc=pc, mu=viscosity, Q=feed.F * volume, **args,
            )
        kv = float(result["Kv"])
    except (AttributeError, ArithmeticError, KeyError, TypeError, ValueError):
        return unavailable("valve_sizing_properties")
    if result.get("warning") or not math.isfinite(kv) or kv <= 0:
        return unavailable("valve_sizing_properties")
    rating = {"valve_kv": _q(kv / 3600, "m3/s")}
    if result["choked"]:
        rating.update(unavailable("valve_sizing_choked"))
    return rating


def _solve_flash(u, inlets, outs, th, fs):
    feed = inlets["in"]
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    if feed.F <= _ZERO_FLOW:
        T = u.specs["temperature"].value if "temperature" in u.specs else feed.T
        return {"vapor": _empty(T, P), "liquid": _empty(T, P)}, {
            "duty": _q(0.0, "W"), **_vessel_rating(u, th, None, None),
        }
    spec = _thermal_spec(u, feed, P)
    res = th.flash_raw(feed.zs, **spec)  # type: ignore[arg-type]
    overall = _State(res.T, res.P, 1.0, feed.zs, res.H(), _vapor_fraction(res))
    vap, liq = th.split_phases(res)
    outlets = {
        "vapor": _scaled(vap, feed.F * vap.F) if vap else _empty(overall.T, P),
        "liquid": _scaled(liq, feed.F * liq.F) if liq else _empty(overall.T, P),
    }
    duty = feed.F * (overall.H - feed.H)  # type: ignore[operator]
    rating = _vessel_rating(u, th, res, outlets)
    if two_dense_liquids(res) or len(getattr(res, "liquids", None) or []) > 1:
        rating[_WARNINGS] = [*rating.get(_WARNINGS, []), _issue(Severity.WARNING, "flash_two_liquids", "unit", u.id, target=u.id)]
    elif one_liquid_splits(th, res):
        rating[_WARNINGS] = [*rating.get(_WARNINGS, []), _issue(Severity.WARNING, "flash_one_liquid", "unit", u.id, target=u.id)]
    return outlets, {
        **rating,
        "duty": _q(duty, "W"),
        "temperature": _q(overall.T, "K"),
        "pressure": _q(P, "Pa"),
        "vapor_fraction": _q(overall.VF, "1"),
        _TRACE: _flash_trace(u, feed, P, spec, overall, vap, liq, duty, th),
    }


def _vessel_rating(u, th, res, outlets):
    if u.options.get("vessel_sizing") is not True:
        return {}
    if res is not None and res.gas is not None and res.liquid0 is not None:
        gas, liquid = res.gas, res.liquid0
        gas_flow = outlets["vapor"].F * gas.V()
        volume = th.liquid_molar_volume(liquid.zs, res.T, res.P, liquid)
        liquid_flow = outlets["liquid"].F * volume
        try:
            diameter, height, volume, velocity = vertical_separator(
                gas_flow, liquid_flow, gas.rho_mass(), liquid.MW() / 1000 / volume,
                *(u.specs[name].value for name in _VESSEL_SIZING),
            )
            return {"vessel_diameter": _q(diameter, "m"), "vessel_height": _q(height, "m"),
                    "vessel_liquid_volume": _q(volume, "m3"), "vessel_gas_velocity_limit": _q(velocity, "m/s")}
        except ValueError:
            pass
    return {_WARNINGS: [_issue(Severity.WARNING, "vessel_sizing_phases", "unit", u.id, target=u.id)]}


def _solve_multiphase(u, inlets, outs, th, fs):
    feed = inlets["in"]
    T = u.specs["temperature"].value if "temperature" in u.specs else feed.T
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    if feed.F <= _ZERO_FLOW:
        return {port: _empty(T, P) for port in _MULTIPHASE_PORTS[u.type]}, {"duty": _q(0.0, "W")}

    spec = _thermal_spec(u, feed, P) if {"duty", "vapor_fraction"} & u.specs.keys() else {"T": T, "P": P}
    if "T" not in spec:
        # At the temperature where vapour and two liquids of two components meet, T and P leave the
        # amounts open, so the phases come from the flash that found the temperature.
        res = th.flash_raw(feed.zs, **spec)
        T = res.T
    if "T" in spec or two_dense_liquids(res):
        res = th.multiphase_flash(feed.zs, T, P)
    outlets = {port: _empty(T, P) for port in _MULTIPHASE_PORTS[u.type]}
    vf = _vapor_fraction(res)
    if vf > _ZERO_FLOW and "vapor" not in outlets:
        raise _InputError(_error("decanter_vapour", "unit", u.id, target=u.id))
    gas, dense = res.gas, list(res.liquids)
    if _supercritical(res):
        gas, dense = dense[0], []
    if gas is not None and "vapor" in outlets:
        outlets["vapor"] = _State(T, P, feed.F * vf, list(gas.zs), gas.H(), 1.0)

    liquid_fractions = res.betas[int(gas is not None):]
    # Volumes as in the stream table: those of a cubic equation can put water above an oil.
    density = lambda phase: phase.MW() / _phase_volume(th, phase, True, T, P)  # noqa: E731
    liquids = sorted(zip(dense, liquid_fractions), key=lambda pair: density(pair[0]))
    # A single liquid is sent to the heavy outlet. With two liquids the order is by density.
    ports = ["light_liquid", "heavy_liquid"] if len(liquids) == 2 else ["heavy_liquid"]
    for port, (phase, fraction) in zip(ports, liquids):
        outlets[port] = _State(T, P, feed.F * fraction, list(phase.zs), phase.H(), 0.0)
    H = res.H()
    duty = feed.F * (H - feed.H)
    phases = [(port, fraction) for port, (_, fraction) in zip(ports, liquids)]
    if gas is not None and "vapor" in outlets:
        phases.insert(0, ("vapor", vf))
    return outlets, {_TRACE: (_ut._multiphase, u, feed, outlets, th.package, T, P, vf, H, duty, phases,
                              None if "T" in spec else _spec_step(spec, feed, T, vf, H)),
                     "duty": _q(duty, "W"),
                     "temperature": _q(T, "K"), "pressure": _q(P, "Pa"),
                     "vapor_fraction": _q(vf, "1")}


def _solve_contact_column(u, inlets, outs, th, fs):
    """Countercurrent equilibrium stages at fixed T and P (Seader, Henley & Roper, 3rd ed., Ch. 10)."""
    inlet_ports, outlet_ports = _CONTACT_COLUMNS[u.type]
    lower_in, upper_in = inlet_ports
    lower_feed, upper_feed = inlets[lower_in], inlets[upper_in]
    extraction = u.type == "liquid_liquid_extractor"
    T = u.specs["temperature"].value
    P = u.specs["pressure"].value if "pressure" in u.specs else min(lower_feed.P, upper_feed.P)
    _require_positive_pressure(u, P)
    for port, feed, phase in ((lower_in, lower_feed, 0.0 if extraction else 1.0), (upper_in, upper_feed, 0.0)):
        if feed.F > _ZERO_FLOW and (feed.VF is None or abs(feed.VF - phase) > 1e-7):
            code = "column_extraction_feed" if extraction else "column_contact_phase"
            raise _InputError(_error(code, "unit", u.id, target=u.id, port=port))
    if extraction and min(lower_feed.F, upper_feed.F) > _ZERO_FLOW:
        lower_density, upper_density = (
            sum(z * mw for z, mw in zip(feed.zs, th.constants.MWs)) / th.liquid_volume(feed.zs, T, P)
            for feed in (lower_feed, upper_feed)
        )
        if lower_density >= upper_density:
            raise _InputError(_error("column_extraction_density", "unit", u.id, target=u.id))
    total = lower_feed.F + upper_feed.F
    n = int(u.specs["number_of_stages"].value)
    zero = [0.0] * len(th.ids)

    def rates(state):
        return [state.F * z for z in state.zs] if state.zs is not None else zero

    def split(mixed, flow, stage):
        composition = [rate / flow for rate in mixed]
        if not extraction:
            return th.split_phases(th.flash_raw(composition, T=T, P=P))
        result = th.multiphase_flash(composition, T, P)
        if _vapor_fraction(result) > _ZERO_FLOW or len(result.liquids) != 2:
            raise _InputError(_error("column_extraction_split", "unit", u.id, target=u.id, stage=stage))
        fractions = result.betas[int(result.gas is not None):]
        phases = sorted(zip(result.liquids, fractions), key=lambda pair: pair[0].MW() / _phase_volume(th, pair[0], True, T, P))
        return tuple(_State(T, P, fraction, list(phase.zs), phase.H(), 0.0) for phase, fraction in phases)

    top_feed, bottom_feed = rates(upper_feed), rates(lower_feed)
    # The upward phase from the preceding iterate enters each stage from below.
    # A top-down sweep updates the downward phase immediately.
    upward = [bottom_feed] * n
    tolerance = 1e-9 * max(total, _ZERO_FLOW)
    for iteration in range(1, 301):
        down_in = top_feed
        rising, falling = [], []
        for stage, up_in in enumerate((*upward[1:], bottom_feed), 1):
            mixed = [g + l for g, l in zip(up_in, down_in)]
            flow = math.fsum(mixed)
            rise, fall = split(mixed, flow, stage) if flow > 0 else (None, None)
            rising.append(_scaled(rise, flow * rise.F) if rise else _empty(T, P))
            falling.append(_scaled(fall, flow * fall.F) if fall else _empty(T, P))
            down_in = rates(falling[-1])
        updated = [rates(stream) for stream in rising]
        error = max(abs(a - b) for stage, old in zip(updated, upward) for a, b in zip(stage, old))
        top, bottom = rising[0], falling[-1]
        balance = max(abs(a + b - c - d) for a, b, c, d in zip(top_feed, bottom_feed, rates(top), rates(bottom)))
        if error <= tolerance and balance <= tolerance:
            duty = sum(s.F * (s.H or 0) for s in (top, bottom)) - sum(
                s.F * (s.H or 0) for s in (upper_feed, lower_feed))
            return dict(zip(outlet_ports, (top, bottom))), {
                "duty": _q(duty, "W"), "temperature": _q(T, "K"), "pressure": _q(P, "Pa"),
                "iterations": _q(iteration, "1"),
                _PROFILE: {"axis": {"name": "stage", "unit": "1", "values": list(range(1, n + 1))},
                           "series": {f"{port}_flow": {"unit": "mol/s", "values": [s.F for s in values]}
                                      for port, values in zip(outlet_ports, (rising, falling))}},
            }
        upward = updated
    raise _InputError(_error("column_not_converged", "unit", u.id, target=u.id,
                             iterations=300, reason="iteration limit"))


def _inlet_names(u: Unit, fs: Flowsheet) -> dict[str, str]:
    """Inlet port → stream id, for traces."""
    return {s.to.port: s.id for s in fs.streams if s.to.unit == u.id}


def _pressure_step(u: Unit, P_in: float, P: float) -> dict[str, Any]:
    key = ("common.pressure_spec" if "pressure" in u.specs
           else "common.pressure_drop" if "pressure_drop" in u.specs else "common.pressure_same")
    return _tr.step(key, {"pressure_in": _tr.q(P_in, "Pa"), "pressure_drop": _tr.q(P_in - P, "Pa"),
                          "pressure": _tr.q(P, "Pa")})


def _spec_step(spec: dict[str, float], feed: _State, T: float, VF: float | None,
               H: float) -> dict[str, Any]:
    """The P–T, P–H or P–VF flash that fixes the outlet state of a heater or flash."""
    result = {"temperature": _tr.q(T, "K"), "vapor_fraction": _tr.q(VF or 0.0, "1"),
              "enthalpy_out": _tr.q(H, "J/mol")}
    if "T" in spec:
        return _tr.step("common.flash_pt", {"pressure": _tr.q(spec["P"], "Pa"), **result})
    if "VF" in spec:
        return _tr.step("common.flash_pvf", {"pressure": _tr.q(spec["P"], "Pa"), **result})
    return _tr.step("common.flash_duty", {
        "duty": _tr.q(feed.F * (spec["H"] - feed.H), "W"),  # type: ignore[operator]
        "molar_flow": _tr.q(feed.F, "mol/s"), "enthalpy_in": _tr.q(feed.H or 0.0, "J/mol"),
        "pressure": _tr.q(spec["P"], "Pa"), **result})


def _energy_step(feed: _State, H_out: float, duty: float) -> dict[str, Any]:
    return _tr.step("common.energy_balance", {
        "molar_flow": _tr.q(feed.F, "mol/s"), "enthalpy_in": _tr.q(feed.H or 0.0, "J/mol"),
        "enthalpy_out": _tr.q(H_out, "J/mol"), "duty": _tr.q(duty, "W")})


def _flash_trace(u: Unit, feed: _State, P: float, spec: dict[str, float], overall: _State,
                 vap: _State | None, liq: _State | None, duty: float, th: _Thermo) -> dict[str, Any]:
    """Pressure, phase-equilibrium state, K-values, Rachford–Rice, balances (T130)."""
    steps = [_pressure_step(u, feed.P, P),
             _spec_step(spec, feed, overall.T, overall.VF, overall.H)]  # type: ignore[arg-type]
    family = _tr.k_value_family(th.package)
    VF = overall.VF or 0.0
    if vap is not None and liq is not None and th.package != "IAPWS97":
        idx = [k for k, z in enumerate(feed.zs or []) if z > 0 and liq.zs[k] > 0 and vap.zs[k] > 0]  # type: ignore[index]
        ks = [vap.zs[k] / liq.zs[k] for k in idx]  # type: ignore[index]
        zs = [feed.zs[k] for k in idx]  # type: ignore[index]
        steps.append(_tr.step(f"flash.k_values_{family}", None, _tr.table(
            [("z", "1"), ("x", "1"), ("y", "1"), ("K", "1")],
            [(th.ids[k], [feed.zs[k], liq.zs[k], vap.zs[k], K])  # type: ignore[index]
             for k, K in zip(idx, ks)])))
        rows, beta = _tr.rachford_rice(zs, ks)
        if beta is not None:
            steps.append(_tr.step("flash.rachford_rice", {"vapor_fraction": _tr.q(beta, "1")},
                                  _tr.table([("beta", "1"), ("f", "1"), ("df", "1")], rows)))
    elif vap is None or liq is None:
        steps.append(_tr.step("flash.single_phase_vapor" if VF >= 1 else "flash.single_phase_liquid",
                              {"vapor_fraction": _tr.q(VF, "1")}))
    steps.append(_tr.step("flash.material_balance", {
        "molar_flow": _tr.q(feed.F, "mol/s"), "vapor_fraction": _tr.q(VF, "1"),
        "vapor_flow": _tr.q(feed.F * VF, "mol/s"), "liquid_flow": _tr.q(feed.F * (1 - VF), "mol/s")}))
    steps.append(_energy_step(feed, overall.H, duty))  # type: ignore[arg-type]
    refs = ["felder", "seader_flash", "rachford_rice", _tr.PACKAGE_REFERENCES.get(th.package, "")]
    return _tr.trace(steps, [r for r in refs if r])


def _pressure_up(u: Unit, P_in: float) -> float:
    if "pressure" in u.specs:
        return u.specs["pressure"].value
    return P_in + u.specs["pressure_increase"].value


def _add_driver_rating(u: Unit, results: dict) -> None:
    """Apply the design factor to shaft load, then account for driver losses."""
    shaft = max(0.0, results["power"]["value"]) * u.specs["shaft_design_factor"].value
    results["rated_shaft_power"] = _q(shaft, "W")
    results["rated_driver_input_power"] = _q(shaft / u.specs["driver_efficiency"].value, "W")


def _npsh(u: Unit, feed: _State, th: _Thermo) -> dict[str, Any]:
    """Net positive suction head available at the inlet, (P_in − P_bubble)/(ρ g), without the velocity head: the same
    expression as the pump with a curve (unit_models/pressure.py). Nothing where the liquid has no bubble point."""
    if u.options.get("npsh") is not True or feed.F <= _ZERO_FLOW or (feed.VF or 0.0) > 1e-9:
        return {}
    try:
        bubble = float(th.flash_raw(feed.zs, T=feed.T, VF=0.0).P)
    except Exception:  # noqa: BLE001 — above the critical temperature of a light component
        return {}
    molar_mass = sum(z * m / 1000 for z, m in zip(feed.zs, th.constants.MWs))
    density = molar_mass / th.liquid_volume(feed.zs, feed.T, feed.P)
    return {"npsh_available": _q((feed.P - bubble) / (density * 9.80665), "m")}


def _solve_pump(u, inlets, outs, th, fs):
    """Shaft power W = F·V_L·ΔP / η, V_L from liquid-volume correlations (incompressible
    liquid; e.g. McCabe, Smith & Harriott, *Unit Operations of Chemical Engineering*,
    7th ed., §8). The outlet follows from the energy balance H_out = H_in + W/F."""
    feed = inlets["in"]
    if u.options.get("switched_off") is True:
        # The specifications stay in the file for the day it runs again.
        return {"out": feed}, {"power": _q(0.0, "W"), "pressure_increase": _q(0.0, "Pa"),
                               **({"temperature": _q(feed.T, "K")} if feed.F > _ZERO_FLOW else {}), **_npsh(u, feed, th)}
    ratio = u.specs.get("pressure_ratio")
    shaft = u.specs.get("shaft_power")
    eta = u.specs["efficiency"].value if "efficiency" in u.specs else 0.75
    P = feed.P if shaft else feed.P * ratio.value if ratio else _pressure_up(u, feed.P)
    mode_result = ({"pressure_ratio": _q(ratio.value, "1")} if ratio else
                   {"shaft_power": _q(shaft.value, "W")} if shaft else {})
    if ratio and not math.isfinite(P):
        raise _InputError(_error("calculation_failed", "unit", u.id, target=u.id,
                                 detail="Pump outlet pressure is outside the finite numeric range"))
    if feed.F <= _ZERO_FLOW:
        if shaft:
            raise _InputError(_error("calculation_failed", "unit", u.id, target=u.id,
                                     detail="Specified shaft power requires a flowing liquid inlet"))
        return {"out": _empty(feed.T, P)}, {"power": _q(0.0, "W"), **mode_result}
    if (feed.VF or 0.0) > 1e-9:
        raise _InputError(_error("pump_vapor_inlet", "unit", u.id, target=u.id,
                                 vapor_fraction=round(feed.VF or 0.0, 4)))
    V = th.liquid_volume(feed.zs, feed.T, feed.P)  # type: ignore[arg-type]
    if shaft:
        power = shaft.value
        P += power * eta / (feed.F * V)
    else:
        power = feed.F * V * (P - feed.P) / eta
    if mode_result and (not math.isfinite(P) or not math.isfinite(power)):
        raise _InputError(_error("calculation_failed", "unit", u.id, target=u.id,
                                 detail="Pump pressure or shaft power is outside the finite numeric range"))
    H = feed.H + power / feed.F
    out = _scaled(th.flash(feed.zs, P=P, H=H), feed.F)
    trace = (_ut._pump, u, feed, out, V, eta, power, H)
    if mode_result:
        mode = next(iter(mode_result))
        trace = _ut._pump(*trace[1:])
        trace["steps"][0] = _tr.step(f"pump.{mode}", {
            **mode_result, "pressure_in": _q(feed.P, "Pa"), "pressure": _q(P, "Pa"),
        })
    return {"out": out}, {
        **_wrong_way(u, P < feed.P * (1 - 1e-9)),
        **mode_result,
        _TRACE: trace,
        "power": _q(power, "W"),
        "pressure_increase": _q(P - feed.P, "Pa"),
        "temperature": _q(out.T, "K"),
        "efficiency": _q(eta, "1"),
        **_npsh(u, feed, th),
    }


def _solve_compressor(u, inlets, outs, th, fs):
    """Isentropic outlet from S(P_out) = S_in, then W = F·(H_s − H_in)/η_s
    (Smith, Van Ness & Abbott, *Introduction to Chemical Engineering Thermodynamics*, ch. 7)."""
    feed = inlets["in"]
    P = _pressure_up(u, feed.P)
    eta = u.specs["efficiency"].value if "efficiency" in u.specs else 0.75
    if feed.F <= _ZERO_FLOW:
        return {"out": _empty(feed.T, P)}, {"power": _q(0.0, "W")}
    if (feed.VF if feed.VF is not None else 1.0) < 1 - 1e-9:
        raise _InputError(_error("compressor_liquid_inlet", "unit", u.id, target=u.id,
                                 vapor_fraction=round(feed.VF or 0.0, 4)))
    out, power, iso = _isentropic_machine(th, feed, P, 1 / eta)
    return {"out": out}, {
        **_wrong_way(u, P < feed.P * (1 - 1e-9)),
        _TRACE: (_ut._isentropic, u, feed, out, eta, power, iso, False),
        "power": _q(power, "W"),
        "temperature": _q(out.T, "K"),
        "isentropic_temperature": _q(iso[1], "K"),
        "pressure_increase": _q(P - feed.P, "Pa"),
        "efficiency": _q(eta, "1"),
    }


def _isentropic_machine(th, feed, P, enthalpy_factor):
    S_in = th.entropy(feed.zs, feed.T, feed.P, gas=feed.VF is not None and feed.VF >= 1.0 - 1e-9)
    iso = th.flash_raw(feed.zs, P=P, S=S_in)  # type: ignore[arg-type]
    H_iso = iso.H()
    dH = (H_iso - feed.H) * enthalpy_factor
    H = feed.H + dH
    out = _scaled(th.flash(feed.zs, P=P, H=H), feed.F)
    return out, feed.F * dH, (S_in, iso.T, H_iso, dH, H)


def _gas_machine_inlet(u, feed):
    if (feed.VF or 0.0) < 1 - 1e-8:
        raise _InputError(_error("pressure_gas_required", "unit", u.id, target=u.id))


def _solve_expander(u, inlets, outs, th, fs):
    feed = inlets["in"]
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    if P > feed.P:
        raise _InputError(_error("expander_pressure", "unit", u.id, target=u.id))
    if feed.F <= _ZERO_FLOW:
        return {"out": _empty(feed.T, P)}, {"power": _q(0.0, "W")}
    _gas_machine_inlet(u, feed)
    eta = u.specs["efficiency"].value if "efficiency" in u.specs else 0.75
    out, power, iso = _isentropic_machine(th, feed, P, eta)
    return {"out": out}, {_TRACE: (_ut._isentropic, u, feed, out, eta, -power, iso, True),
                         "power": _q(-power, "W"), "pressure_drop": _q(feed.P - P, "Pa"),
                         "temperature": _q(out.T, "K"), "isentropic_temperature": _q(iso[1], "K"),
                         "efficiency": _q(eta, "1")}


def _solve_advanced_compressor(u, inlets, outs, th, fs):
    feed = inlets["in"]
    P = _pressure_up(u, feed.P)
    if P < feed.P:
        raise _InputError(_error("compressor_pressure", "unit", u.id, target=u.id))
    if feed.F <= _ZERO_FLOW:
        return {"out": _empty(feed.T, P)}, {"power": _q(0.0, "W")}
    _gas_machine_inlet(u, feed)
    eta = u.specs["efficiency"].value if "efficiency" in u.specs else 0.75
    if u.type == "polytropic_compressor":
        def gas_volume(pressure, enthalpy):
            state = th.flash_raw(feed.zs, P=pressure, H=enthalpy)
            gas = state.liquid0 if _supercritical(state) else state.gas
            if gas is None or _vapor_fraction(state) < 1 - 1e-8:
                raise _InputError(_error("pressure_gas_required", "unit", u.id, target=u.id))
            return gas.V()

        H = polytropic_enthalpy(feed.H, feed.P, P, eta, gas_volume)
        out = _scaled(th.flash(feed.zs, P=P, H=H), feed.F)
        power = feed.F * (H - feed.H)
        results = {_TRACE: (_ut._polytropic, u, feed, out, eta, power, H)}
    else:
        stages = int(u.specs["number_of_stages"].value)
        target = u.specs["intercool_temperature"].value
        out, power, cooling = feed, 0.0, 0.0
        rows = []
        for stage in range(1, stages + 1):
            stage_pressure = feed.P * (P / feed.P)**(stage / stages) if stage < stages else P
            inlet = out
            out, stage_power, iso = _isentropic_machine(th, out, stage_pressure, 1 / eta)
            power += stage_power
            hot, stage_cooling = out, 0.0
            if stage < stages and out.T > target:
                cooled = _scaled(th.flash(feed.zs, P=stage_pressure, T=target), feed.F)
                _gas_machine_inlet(u, cooled)
                stage_cooling = feed.F * (out.H - cooled.H)
                cooling += stage_cooling
                out = cooled
            rows.append((str(stage), [inlet.P, stage_pressure, inlet.H, iso[2], iso[4], hot.T,
                                      out.T, stage_power, stage_cooling]))
        results = {_TRACE: (_ut._multistage, u, feed, out, eta, target, power, cooling, rows),
                   "intercooling_duty": _q(cooling, "W"), "number_of_stages": _q(stages, "1")}
    return {"out": out}, {**results, "power": _q(power, "W"), "temperature": _q(out.T, "K"),
                         "pressure_increase": _q(P - feed.P, "Pa"), "efficiency": _q(eta, "1")}


def _check_pipe_options(u: Unit) -> list[Issue]:
    """Fittings (T206) by the names of the 2-K and 3-K tables, and the two-phase correlation."""
    from fluids.fittings import Darby, Hooper

    from ..piping import TWO_PHASE_METHODS

    issues: list[Issue] = []
    fittings = u.options.get("fittings")
    if fittings is not None:
        tables = {"2K": Hooper, "3K": Darby}
        ok = isinstance(fittings, list) and all(
            isinstance(f, dict) and f.get("method", "2K") in tables and f.get("name") in tables[f.get("method", "2K")]
            and isinstance(f.get("count", 1), int) and not isinstance(f.get("count", 1), bool) and 0 <= f.get("count", 1) <= 1000
            for f in fittings)
        if not ok:
            issues.append(_error("invalid_option", "unit", u.id, target=u.id, option="fittings"))
    method = u.options.get("two_phase_method")
    if method is not None and method not in TWO_PHASE_METHODS:
        issues.append(_error("invalid_option", "unit", u.id, target=u.id, option="two_phase_method"))
    return issues


def _solve_pipe(u, inlets, outs, th, fs):
    """Pressure drop of a line for liquid, gas or two-phase flow (T117, T204): `piping.line_drop`
    with the optional rise `pipe_elevation` and fittings `options.fittings` (T206)."""
    from ..diagrams import DiagramError
    from ..piping import line_drop

    feed = inlets["in"]
    if feed.F <= _ZERO_FLOW:
        return {"out": _empty(feed.T, feed.P)}, {"pressure_drop": _q(0.0, "Pa")}
    spec = u.specs
    diameter = spec["pipe_diameter"].value
    length = spec["pipe_length"].value
    roughness = spec["pipe_roughness"].value if "pipe_roughness" in spec else 0.0
    rise = spec["pipe_elevation"].value if "pipe_elevation" in spec else 0.0
    if roughness >= diameter:
        raise _InputError(_error("out_of_range", "unit", u.id, target=u.id,
                                 spec="pipe_roughness", min=0, max=diameter))
    if abs(rise) > length:
        raise _InputError(_error("out_of_range", "unit", u.id, target=u.id,
                                 spec="pipe_elevation", min=-length, max=length))
    fittings = [(str(f.get("method", "2K")), str(f.get("name")), int(f.get("count", 1)))
                for f in u.options.get("fittings") or [] if isinstance(f, dict)]
    mw = sum(z * m for z, m in zip(feed.zs, th.constants.MWs))
    mass_flow = feed.F * mw / 1000
    method = str(u.options.get("two_phase_method", "Beggs-Brill"))
    try:
        r = line_drop(th, feed.zs, feed.T, feed.P, mass_flow, length=length, diameter=diameter,
                      roughness=roughness, rise=rise, fittings=fittings, H=feed.H, method=method)
    except DiagramError as exc:
        if exc.code == "pipe_missing_properties":
            raise _InputError(_error("pipe_missing_properties", "unit", u.id, target=u.id)) from exc
        if exc.code in ("pipe_pressure", "pipe_fitting_unknown"):
            raise _InputError(_error(exc.code, "unit", u.id, target=u.id, **exc.params)) from exc
        raise
    P = feed.P - r["pressure_drop"]
    _require_positive_pressure(u, P)
    out = _scaled(th.flash(feed.zs, P=P, H=feed.H), feed.F)
    results = {"pressure_drop": _q(r["pressure_drop"], "Pa"), "velocity": _q(r["velocity_in"], "m/s"), "roughness": _q(roughness, "m")}
    results[_TRACE] = (_ut._pipe, feed, out, spec, mass_flow, method, r, results["pressure_drop"])
    if r["reynolds"] is not None:
        results.update(reynolds=_q(r["reynolds"], "1"), darcy_factor=_q(r["darcy_factor"], "1"))
    if rise:
        results["static_pressure_drop"] = _q(r["elevation"], "Pa")
    if fittings:
        results.update(fittings_pressure_drop=_q(r["fittings"], "Pa"), fittings_k=_q(r["fittings_k"], "1"))
    if r["velocity_max"] > r["erosional_velocity"]:
        results[_WARNINGS] = [_issue(Severity.WARNING, "pipe_erosional", "unit", u.id, target=u.id)]
    return {"out": out}, results


_HX_ZONES = 10  # default number of equal-duty zones (options.zones)
_HX_TABLE = 40  # points of the tabulated heat curves used while rating


def _lmtd(a: float, b: float) -> float:
    return (a - b) / math.log(a / b) if abs(a - b) > 1e-9 * max(a, b) else 0.5 * (a + b)


def _zone_ua(qs: list[float], t_hot: list[float], t_cold: list[float]) -> tuple[float, float, int]:
    """Zoned UA = Σ ΔQ_k / LMTD_k over a counter-current grid (q from the cold end).
    Returns (UA, minimum approach, index of the pinch); UA = inf if the curves touch or cross."""
    dts = [h - c for h, c in zip(t_hot, t_cold)]
    k_min = min(range(len(dts)), key=dts.__getitem__)
    if dts[k_min] <= 0:
        return math.inf, dts[k_min], k_min
    ua = sum((qs[k + 1] - qs[k]) / _lmtd(dts[k], dts[k + 1]) for k in range(len(qs) - 1))
    return ua, dts[k_min], k_min


def _solve_heat_exchanger(u, inlets, outs, th, fs):
    """Two-stream exchanger, energy balance Q = ΔH_hot = −ΔH_cold (see _hx_core).

    With `options.geometry` (T24, D030) the exchanger is a shell-and-tube unit: U from film
    coefficients at the mean temperatures, A from the tubes, F for 1 shell / 2N tube passes. Without
    a thermal specification it is rated (U·A·F = zoned UA); with one, the over-design is
    reported. Pressure drops from the geometry apply where none is specified (re-solved
    until they settle)."""
    hot, cold = inlets["hot_in"], inlets["cold_in"]
    if hot.F <= _ZERO_FLOW or cold.F <= _ZERO_FLOW:
        raise _InputError(_error("hx_empty_side", "unit", u.id, target=u.id))
    given_h = u.specs["hot_pressure_drop"].value if "hot_pressure_drop" in u.specs else None
    given_c = u.specs["cold_pressure_drop"].value if "cold_pressure_drop" in u.specs else None
    if "geometry" not in u.options:
        outlets, results = _hx_core(u, hot, cold, th, given_h or 0.0, given_c or 0.0, None)
    else:
        typed = exchanger_types.is_typed(u.options["geometry"])
        geom = (exchanger_types if typed else hx_geometry).parse(u.options["geometry"])
        dp_h, dp_c = given_h or 0.0, given_c or 0.0
        for _ in range(4):
            outlets, results = _hx_core(u, hot, cold, th, dp_h, dp_c, geom)
            sides = ("hot", "cold") if typed else ("tube", "shell") if geom.tube_side == "hot" else ("shell", "tube")
            calc_h, calc_c = (results[f"pressure_drop_{side}"]["value"] for side in sides)
            new_h = given_h if given_h is not None else calc_h
            new_c = given_c if given_c is not None else calc_c
            if abs(new_h - dp_h) <= 1e-3 * max(new_h, 1.0) and abs(new_c - dp_c) <= 1e-3 * max(new_c, 1.0):
                break
            dp_h, dp_c = new_h, new_c
    results[_TRACE] = (_ut._exchanger, u, hot, cold, outlets["hot_out"], outlets["cold_out"], results, results[_PROFILE])
    return outlets, results


def _hx_core(u, hot, cold, th, dp_hot, dp_cold, geom):
    """Two-stream exchanger, energy balance Q = ΔH_hot = −ΔH_cold. Counter-current, or
    co-current with `options.flow` = "co_current" (T159D): then q runs from the common inlet end.

    Zone analysis (D028): the duty is split into `options.zones` equal parts, plus extra
    boundaries at each side's bubble and dew points; each side is flashed at the boundaries
    (pressure linear in duty), so phase changes inside the exchanger show up in the heat
    curves. Reports the minimum internal approach (pinch),
    UA = Σ ΔQ_k/LMTD_k and the T–Q profile. A temperature cross anywhere inside is an
    error. Rating (given UA or U·A) solves zoned UA(Q) = UA; with one zone this is the
    classic end-temperature LMTD method."""
    Ph, Pc = hot.P - dp_hot, cold.P - dp_cold
    _require_positive_pressure(u, min(Ph, Pc))
    zones = int(u.options.get("zones", _HX_ZONES))
    co_current = u.options.get("flow") == "co_current"

    def outlets(Q: float) -> tuple[_State, _State]:
        ho = _scaled(th.flash(hot.zs, P=Ph, H=hot.H - Q / hot.F), hot.F)  # type: ignore[arg-type, operator]
        co = _scaled(th.flash(cold.zs, P=Pc, H=cold.H + Q / cold.F), cold.F)  # type: ignore[arg-type, operator]
        return ho, co

    def phase_boundaries(side: _State, P_out: float) -> list[float]:
        """Molar enthalpies at the bubble and dew points (mean pressure) where they exist."""
        out = []
        for vf in (0.0, 1.0):
            try:
                out.append(th.flash(side.zs, P=0.5 * (side.P + P_out), VF=vf).H)  # type: ignore[arg-type, operator]
            except Exception:  # noqa: BLE001 — no such point (e.g. supercritical): no extra grid point
                pass
        return out

    hot_bounds, cold_bounds = phase_boundaries(hot, Ph), phase_boundaries(cold, Pc)

    def curves(Q: float, ho: _State, co: _State) -> tuple[list[float], list[float], list[float]]:
        """Grid from the cold end (hot outlet / cold inlet, q = 0) to the hot end (q = Q):
        N equal zones plus the bubble and dew points of either side that fall inside.
        Co-current: from the inlet end to the outlet end."""
        qs = [Q * k / zones for k in range(zones + 1)]
        extra = [hot.F * (hot.H - h) if co_current else hot.F * (h - (hot.H - Q / hot.F))  # type: ignore[operator]
                 for h in hot_bounds]
        extra += [cold.F * (h - cold.H) for h in cold_bounds]  # type: ignore[operator]
        tol = 1e-6 * Q
        for x in extra:
            if tol < x < Q - tol and all(abs(x - y) > tol for y in qs):
                qs.append(x)
        qs.sort()
        t_hot, t_cold = [hot.T if co_current else ho.T], [cold.T]
        for k, qk in enumerate(qs[1:-1], start=1):
            # At zero duty the pressure grid still spans the exchanger.
            f = qk / Q if Q else k / zones
            left = qk if co_current else Q - qk  # heat the hot side has given off here
            hot_fraction = f if co_current else 1 - f
            t_hot.append(th.flash(hot.zs, P=hot.P - (hot.P - Ph) * hot_fraction,  # type: ignore[arg-type]
                                  H=hot.H - left / hot.F).T)  # type: ignore[operator]
            t_cold.append(th.flash(cold.zs, P=cold.P - (cold.P - Pc) * f,  # type: ignore[arg-type]
                                   H=cold.H + qk / cold.F).T)  # type: ignore[operator]
        t_hot.append(ho.T if co_current else hot.T)  # type: ignore[arg-type]
        t_cold.append(co.T)  # type: ignore[arg-type]
        return qs, t_hot, t_cold  # type: ignore[return-value]

    if "hot_outlet_temperature" in u.specs:
        h_out = _scaled(th.flash(hot.zs, T=u.specs["hot_outlet_temperature"].value, P=Ph), hot.F)  # type: ignore[arg-type]
        Q = hot.F * (hot.H - h_out.H)  # type: ignore[operator]
        c_out = _scaled(th.flash(cold.zs, P=Pc, H=cold.H + Q / cold.F), cold.F)  # type: ignore[arg-type, operator]
    elif "cold_outlet_temperature" in u.specs:
        c_out = _scaled(th.flash(cold.zs, T=u.specs["cold_outlet_temperature"].value, P=Pc), cold.F)  # type: ignore[arg-type]
        Q = cold.F * (c_out.H - cold.H)  # type: ignore[operator]
        h_out = _scaled(th.flash(hot.zs, P=Ph, H=hot.H - Q / hot.F), hot.F)  # type: ignore[arg-type, operator]
    elif "duty" in u.specs:
        Q = u.specs["duty"].value
        h_out, c_out = outlets(Q)
    elif geom is None:
        UA = (u.specs["ua"].value if "ua" in u.specs
              else u.specs["u_overall"].value * u.specs["area"].value)
        Q = _rate_heat_exchanger(u, UA, hot, cold, Ph, Pc, th, zones, outlets, curves)
        h_out, c_out = outlets(Q)
    else:
        # Geometry rating: U depends on the mean temperatures and F on the end temperatures.
        h_out, c_out = hot, cold
        UA = math.nan
        for _ in range(40):
            g = _hx_geometry_results(u, geom, hot, cold, h_out, c_out, Ph, Pc, th, final=False)
            UA_new = g["u"] * geom.area
            if abs(UA_new - UA) <= 1e-7 * UA_new:
                break
            UA = UA_new
            Q = _rate_heat_exchanger(u, UA, hot, cold, Ph, Pc, th, zones, outlets, curves,
                                     geom.tube_passes)
            h_out, c_out = outlets(Q)
        else:
            raise _InputError(_error("hx_geometry_not_converged", "unit", u.id, target=u.id))
    # Counter-current: hot inlet against cold outlet and hot outlet against cold inlet;
    # co-current: the inlets and the outlets against each other.
    dT_hot_end = hot.T - (cold.T if co_current else c_out.T)
    dT_cold_end = h_out.T - (c_out.T if co_current else cold.T)
    if co_current and (Q < 0 or min(dT_hot_end, dT_cold_end) <= 0):
        raise _InputError(_error("co_current_cross", "unit", u.id, target=u.id,
                                 inlet=round(dT_hot_end, 2), outlet=round(dT_cold_end, 2)))
    if Q < 0 or min(dT_hot_end, dT_cold_end) <= 0:
        raise _InputError(_error("temperature_cross", "unit", u.id, target=u.id,
                                 hot_end=round(dT_hot_end, 2), cold_end=round(dT_cold_end, 2)))
    qs, t_hot, t_cold = curves(Q, h_out, c_out)
    ua, dt_min, k_min = _zone_ua(qs, t_hot, t_cold)
    if dt_min <= 0:
        position = qs[k_min] / Q if Q else k_min / zones
        raise _InputError(_error("internal_temperature_cross", "unit", u.id, target=u.id,
                                 approach=round(dt_min, 2), at=f"{position:.0%}"))
    if Q:
        mean_difference = Q / ua
    else:
        # Q/UA is 0/0. Its limit uses the same zone differences with unit duty.
        unit_duty_ua, _, _ = _zone_ua([k / zones for k in range(zones + 1)], t_hot, t_cold)
        mean_difference = 1 / unit_duty_ua
    results: dict[str, Any] = {
        "duty": _q(Q, "W"),
        "hot_outlet_temperature": _q(h_out.T, "K"),
        "cold_outlet_temperature": _q(c_out.T, "K"),
        "approach_inlet_end" if co_current else "approach_hot_end": _q(dT_hot_end, "K"),
        "approach_outlet_end" if co_current else "approach_cold_end": _q(dT_cold_end, "K"),
        "minimum_approach": _q(dt_min, "K"),
        "lmtd": _q(_lmtd(dT_hot_end, dT_cold_end), "K"),
        "mean_temperature_difference": _q(mean_difference, "K"),
        "ua": _q(ua, "W/K"),
        "zones": _q(float(len(qs) - 1), "1"),
        _PROFILE: {
            "axis": {"name": "duty", "unit": "W", "values": qs},
            "series": {
                "hot_temperature": {"unit": "K", "values": t_hot},
                "cold_temperature": {"unit": "K", "values": t_cold},
            },
        },
    }
    if geom is not None:
        g = _hx_geometry_results(u, geom, hot, cold, h_out, c_out, Ph, Pc, th, final=True)
        results.update(exchanger_types.results(g, geom.area, ua, g["f"]) if "hot" in g else {
            "area": _q(geom.area, "m2"),
            "u_overall": _q(g["u"], "W/m2/K"),
            "f_correction": _q(g["f"], "1"),
            "overdesign": _q(g["u"] * geom.area * g["f"] / ua - 1, "1"),
            "h_tube": _q(g["tube"]["h"], "W/m2/K"),
            "h_shell": _q(g["shell"]["h"], "W/m2/K"),
            "velocity_tube": _q(g["tube"]["velocity"], "m/s"),
            "velocity_shell": _q(g["shell"]["velocity"], "m/s"),
            "reynolds_tube": _q(g["tube"]["reynolds"], "1"),
            "reynolds_shell": _q(g["shell"]["reynolds"], "1"),
            "pressure_drop_tube": _q(g["tube"]["pressure_drop"], "Pa"),
            "pressure_drop_shell": _q(g["shell"]["pressure_drop"], "Pa"),
            "baffles": _q(float(geom.baffles), "1"),
        })
        if g["warnings"]:
            results[_WARNINGS] = g["warnings"]
    return {"hot_out": h_out, "cold_out": c_out}, results


def _side_fluid(th, side: _State, T: float, P: float) -> tuple[hx_geometry.Fluid, bool]:
    """Mass flow and transport properties of one side at (T, P); True if two-phase there.
    Liquids: pure-component correlations of `thermo` (Cp, liquid volume, μ by log mixing,
    k); gases: the package's gas phase for ρ and Cp, `thermo` mixing rules for μ and k."""
    zs = side.zs
    mws = th.constants.MWs
    mw = sum(z * m for z, m in zip(zs, mws))  # g/mol
    ws = [z * m / mw for z, m in zip(zs, mws)]
    res = th.flash_raw(zs, T=T, P=P)
    vf = _vapor_fraction(res)
    props = th.props
    if vf >= 0.5:
        gas = res.gas or res.liquid0  # `thermo` calls some dense gases a liquid, see `_supercritical`
        rho, cp = gas.rho_mass(), gas.Cp_mass()
        mu = props.ViscosityGasMixture.mixture_property(T, P, zs, ws)
        k = props.ThermalConductivityGasMixture.mixture_property(T, P, zs, ws)
    else:
        rho = mw / 1000 / th.liquid_volume(zs, T, P)
        cp = (res.liquid0.Cp_mass() if th.package == "IAPWS97"
              else props.HeatCapacityLiquidMixture.mixture_property(T, P, zs, ws) / mw * 1000)
        mu = props.ViscosityLiquidMixture.mixture_property(T, P, zs, ws)
        k = props.ThermalConductivityLiquidMixture.mixture_property(T, P, zs, ws)
    if not all(isinstance(v, (int, float)) and v > 0 for v in (rho, cp, mu, k)):
        raise ValueError("missing transport properties")
    return hx_geometry.Fluid(m=side.F * mw / 1000, rho=rho, cp=cp, mu=mu, k=k), 0.001 < vf < 0.999


def _hx_geometry_results(u, geom, hot, cold, h_out, c_out, Ph, Pc, th, final: bool) -> dict[str, Any]:
    """Film coefficients, U, F and pressure drops at the mean temperature of each side."""
    try:
        fh, two_h = _side_fluid(th, hot, 0.5 * (hot.T + h_out.T), 0.5 * (hot.P + Ph))
        fc, two_c = _side_fluid(th, cold, 0.5 * (cold.T + c_out.T), 0.5 * (cold.P + Pc))
    except (ValueError, TypeError) as exc:
        raise _InputError(_error("missing_transport_properties", "unit", u.id, target=u.id)) from exc
    typed = not isinstance(geom, hx_geometry.Geometry)
    if typed:
        rated = geom.rate(fh, fc)
        U = rated["u"]
    else:
        tube_hot = geom.tube_side == "hot"
        tube = hx_geometry.tube_side(fh if tube_hot else fc, geom, heating=not tube_hot)
        shell = hx_geometry.shell_side(fc if tube_hot else fh, geom)
        U = hx_geometry.overall_u(geom, tube["h"], shell["h"])
    F: float | None = 1.0
    if final:
        F = hx_geometry.f_correction(hot.T, h_out.T, cold.T, c_out.T, geom.tube_passes)
        if F is None:
            raise _InputError(_error("hx_f_infeasible", "unit", u.id, target=u.id,
                                     passes=geom.tube_passes))
    warnings: list[Issue] = []
    if final:
        for name, two in (("hot", two_h), ("cold", two_c)):
            if two:
                warnings.append(_issue(Severity.WARNING, "geometry_two_phase", "unit", u.id,
                                       target=u.id, side=name))
        if F < 0.75:
            warnings.append(_issue(Severity.WARNING, "low_f_correction", "unit", u.id,
                                   target=u.id, f=round(F, 3)))
    if typed:
        for found in rated["issues"]:
            warnings.append(Issue(found.severity, found.code, found.message_key, Target("unit", u.id), {**found.params, "target": u.id, "unit": u.id}))
        return {**rated, "f": F, "warnings": warnings}
    return {"u": U, "f": F, "tube": tube, "shell": shell, "warnings": warnings}


def _rate_heat_exchanger(u, UA, hot, cold, Ph, Pc, th, zones, outlets, curves,
                         passes: int = 1) -> float:
    """Duty for a given UA (for 2N tube passes: zoned UA / F(end temperatures) = UA). Tabulated heat curves (T against duty, _HX_TABLE points each)
    give a cheap zoned UA(Q) for bracketing; a few exact secant steps then make the
    reported zoned UA equal the specification."""
    from scipy.optimize import brentq

    co_current = u.options.get("flow") == "co_current"
    if hot.T <= cold.T:
        raise _InputError(_error("temperature_cross", "unit", u.id, target=u.id,
                                 hot_end=round(hot.T - cold.T, 2), cold_end=round(hot.T - cold.T, 2)))
    # Largest duty without an end cross: neither stream passes the other's inlet T.
    hot_lim = hot.F * (hot.H - th.flash(hot.zs, T=cold.T, P=Ph).H)  # type: ignore[arg-type, operator]
    cold_lim = cold.F * (th.flash(cold.zs, T=hot.T, P=Pc).H - cold.H)  # type: ignore[arg-type, operator]
    hi = min(hot_lim, cold_lim) * (1 - 1e-9)
    # Tabulated curves over [0, hi]: hot by heat released from its inlet, cold by heat absorbed.
    grid = [hi * k / (_HX_TABLE - 1) for k in range(_HX_TABLE)]
    tab_hot = [float(hot.T)] + [th.flash(hot.zs, P=hot.P - (hot.P - Ph) * r / hi,  # type: ignore[arg-type]
                                         H=hot.H - r / hot.F).T for r in grid[1:]]  # type: ignore[operator]
    tab_cold = [float(cold.T)] + [th.flash(cold.zs, P=cold.P - (cold.P - Pc) * a / hi,  # type: ignore[arg-type]
                                           H=cold.H + a / cold.F).T for a in grid[1:]]  # type: ignore[operator]

    def interp(table: list[float], x: float) -> float:
        pos = min(max(x / hi, 0.0), 1.0) * (_HX_TABLE - 1)
        k = min(int(pos), _HX_TABLE - 2)
        return table[k] + (table[k + 1] - table[k]) * (pos - k)

    def required(ua: float, t_hot_out: float, t_cold_out: float) -> float:
        if passes == 1 or not math.isfinite(ua):
            return ua
        F = hx_geometry.f_correction(hot.T, t_hot_out, cold.T, t_cold_out, passes)
        return ua / F if F else math.inf

    def approx(Q: float) -> float:
        qs = [Q * k / zones for k in range(zones + 1)]
        t_hot = [interp(tab_hot, q if co_current else Q - q) for q in qs]
        t_cold = [interp(tab_cold, q) for q in qs]
        ua, _, _ = _zone_ua(qs, t_hot, t_cold)
        # Bounded: the interpolation of `brentq` can end at `lo` next to a huge value.
        return min(required(ua, t_hot[0], t_cold[-1]) / UA - 1, 1.0)

    lo = hi * 1e-9
    Q = brentq(approx, lo, hi, xtol=1e-7 * hi) if approx(hi) > 0 else hi

    def exact(Q: float) -> float:
        ho, co = outlets(Q)
        if ho.T <= cold.T or co.T >= hot.T:
            return math.inf
        return required(_zone_ua(*curves(Q, ho, co))[0], ho.T, co.T) - UA

    # Secant refinement on the exact zoned UA (curve interpolation and pressure profile).
    q0, f0 = Q, exact(Q)
    if math.isfinite(f0):
        q1 = Q * (1 - 1e-4)
        f1 = exact(q1)
        for _ in range(8):
            if abs(f1) <= 1e-9 * UA or not math.isfinite(f1) or f1 == f0:
                break
            q0, f0, q1 = q1, f1, q1 - f1 * (q1 - q0) / (f1 - f0)
            q1 = min(max(q1, lo), hi)
            f1 = exact(q1)
        best, error = (q1, f1) if math.isfinite(f1) and abs(f1) <= abs(f0) else (q0, f0)
        if abs(error) <= 1e-6 * UA:
            return best
    # Near a pinch the UA rises too steeply for the secant: bracket the root and bisect.
    for step in (1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2):
        a, b = Q * (1 - step), min(Q * (1 + step), hi)
        if exact(a) <= 0 <= exact(b):
            return brentq(lambda x: max(min(exact(x) / UA, 1.0), -1.0), a, b, xtol=1e-13 * hi, rtol=1e-14)
    return q0 if math.isfinite(f0) else Q


def _solve_conversion_reactor(u, inlets, outs, th, fs):
    """Fixed-conversion reactions applied in order: ξ_r = X_r·n_key/(−ν_key). Energy balance
    on a formation-enthalpy basis, H + Σ z_i ΔHf_i (ideal gas, 298.15 K)."""
    feed = inlets["in"]
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    if feed.F <= _ZERO_FLOW:
        return {"out": _empty(feed.T, P)}, {"duty": _q(0.0, "W")}
    index = {cid: k for k, cid in enumerate(th.ids)}
    flows = [feed.F * z for z in feed.zs]  # type: ignore[union-attr]
    flows_in = flows.copy()
    summary = []
    results: dict[str, dict[str, Any]] = {}
    mws = th.constants.MWs
    for k, r in enumerate(u.options["reactions"], start=1):
        stoich = {c: float(v) for c, v in r["stoichiometry"].items()}
        mass = sum(v * mws[index[c]] for c, v in stoich.items())
        scale = sum(abs(v) * mws[index[c]] for c, v in stoich.items())
        if abs(mass) > 1e-3 * scale:
            raise _InputError(_error("unbalanced_reaction", "unit", u.id, target=u.id, reaction=k,
                                     imbalance=round(mass, 4)))
        key = r["key"]
        extent = float(r["conversion"]) * flows[index[key]] / -stoich[key]
        summary.append((str(k), [float(r["conversion"]), flows[index[key]], -stoich[key], extent]))
        for c, v in stoich.items():
            flows[index[c]] += v * extent
        if min(flows) < -1e-9 * feed.F:
            raise _InputError(_error("reaction_overconsumes", "unit", u.id, target=u.id, reaction=k))
        flows = [max(0.0, f) for f in flows]
        results[f"extent_{k}"] = _q(extent, "mol/s")
    F = sum(flows)
    zs = [f / F for f in flows]
    H_in = feed.F * (feed.H + th.Hf(feed.zs))  # type: ignore[arg-type, operator]
    if "temperature" in u.specs:
        out = _scaled(th.flash(zs, T=u.specs["temperature"].value, P=P), F)
        H_out = F * (out.H + th.Hf(zs))
        duty = H_out - H_in
    else:
        duty = u.specs["duty"].value
        H_out = H_in + duty
        out = _scaled(th.flash(zs, P=P, H=H_out / F - th.Hf(zs)), F)
    results.update({
        "duty": _q(duty, "W"),
        "temperature": _q(out.T, "K"),
        "pressure": _q(P, "Pa"),
        "vapor_fraction": _q(out.VF, "1"),
    })
    results[_TRACE] = (_ut._reactor, u, feed, out, th.ids, flows_in, flows, H_in, H_out, results, summary)
    return {"out": out}, results


def _solve_component_splitter(u, inlets, outs, th, fs):
    """Specified split of each component: `recoveries` is the fraction of the component's feed
    that leaves at the top (0 if not listed). A black-box separation for material balances
    (e.g. Seider et al., *Product and Process Design Principles*); it does not check whether the
    split is possible. Both products leave at the same T and P; the duty closes the energy balance."""
    feed = inlets["in"]
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    T = u.specs["temperature"].value if "temperature" in u.specs else feed.T
    outlets = {"top": _empty(T, P), "bottom": _empty(T, P)}
    if feed.F <= _ZERO_FLOW:
        return outlets, {"duty": _q(0.0, "W")}
    recoveries = u.options["recoveries"]
    rates = [feed.F * z for z in feed.zs]
    top = [n * float(recoveries.get(cid, 0.0)) for n, cid in zip(rates, th.ids)]
    H_out = 0.0
    bottom = [n - m for n, m in zip(rates, top)]
    for port, flows in (("top", top), ("bottom", bottom)):
        F = math.fsum(flows)
        if F > _ZERO_FLOW:
            outlets[port] = _scaled(th.flash([n / F for n in flows], T=T, P=P), F)
            H_out += F * outlets[port].H
    duty = H_out - feed.F * feed.H
    return outlets, {_TRACE: (_ut._component_split, u, feed, outlets, th.ids, rates, top, bottom, T, P, H_out, duty),
                     "duty": _q(duty, "W"),
                     "temperature": _q(T, "K"), "pressure": _q(P, "Pa")}


def _solve_yield_reactor(u, inlets, outs, th, fs):
    """Specified product yields, kg of component per kg of feed (e.g. cracking or pyrolysis data
    without a known stoichiometry). The yields cover the whole outlet, unreacted feed included.
    Mass is conserved by their sum; an element that does not balance is reported as a warning.
    Energy balance on a formation-enthalpy basis, as in the conversion reactor."""
    feed = inlets["in"]
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    if feed.F <= _ZERO_FLOW:
        return {"out": _empty(feed.T, P)}, {"duty": _q(0.0, "W")}
    mws = th.constants.MWs
    mass = feed.F * sum(z * m for z, m in zip(feed.zs, mws))
    yields = u.options["yields"]
    total = math.fsum(yields.values())  # 1 within _YIELD_TOLERANCE, checked before the run
    flows = [mass * float(yields.get(cid, 0.0)) / total / m for cid, m in zip(th.ids, mws)]
    F = math.fsum(flows)
    zs = [n / F for n in flows]
    atoms = th.constants.atomss
    warnings = []
    if atoms is not None and all(atoms):
        for element in sorted({e for formula in atoms for e in formula}):
            entering = math.fsum(feed.F * z * a.get(element, 0) for z, a in zip(feed.zs, atoms))
            leaving = math.fsum(n * a.get(element, 0) for n, a in zip(flows, atoms))
            scale = max(entering, leaving)
            if scale > _ZERO_FLOW and abs(leaving - entering) > 1e-2 * scale:
                percent = 100 * (leaving - entering) / scale
                warnings.append(_issue(Severity.WARNING, "yield_elements", "unit", u.id, target=u.id,
                                       element=element, percent=float(f"{percent:.3g}")))
    H_in = feed.F * (feed.H + th.Hf(feed.zs))
    if "temperature" in u.specs:
        out = _scaled(th.flash(zs, T=u.specs["temperature"].value, P=P), F)
        duty = F * (out.H + th.Hf(zs)) - H_in
    else:
        duty = u.specs["duty"].value
        out = _scaled(th.flash(zs, P=P, H=(H_in + duty) / F - th.Hf(zs)), F)
    return {"out": out}, {"duty": _q(duty, "W"), "temperature": _q(out.T, "K"), "pressure": _q(P, "Pa"),
                          "vapor_fraction": _q(out.VF, "1"), _WARNINGS: warnings}


def _solve_shortcut_column(u, inlets, outs, th, fs):
    """Fenske–Underwood–Gilliland shortcut design with a total condenser.

    Optional `condenser_temperature`: the distillate leaves the condenser at this temperature
    (sub-cooled, or two-phase for a partial condenser when it carries light gases — route it
    through a flash drum to split vapour and liquid distillate). The reflux is always liquid (T1292):
    the liquid of the drum, or the liquid in equilibrium at the dew point where the distillate has
    none. The overhead vapour is then distillate + reflux and the condenser duty is
    D·h_D + R·D·h_reflux − (R + 1)·D·h_dew,overhead.
    Optional `pressure_drop`: `pressure` is then the top pressure, the bottoms leave at
    pressure + pressure_drop, and volatilities and the feed condition use the mean pressure.

    Constant relative volatilities α_i = K_i/K_HK from a flash of the feed composition at
    column pressure and vapour fraction 0.5; Fenske for N_min and non-key distribution;
    Underwood (one root between the keys) for R_min; Gilliland's correlation in the form of
    Molokanov et al. (1972) for N; Kirkbride (1944) for the feed stage. See Seader, Henley &
    Roper, *Separation Process Principles*, 3rd ed., Wiley (2011), ch. 9.
    """
    feed = inlets["in"]
    P = u.specs["pressure"].value if "pressure" in u.specs else feed.P  # top (condenser)
    dP = u.specs["pressure_drop"].value if "pressure_drop" in u.specs else 0.0
    P_b, P_m = P + dP, P + dP / 2  # bottoms (reboiler) and mean column pressure
    _require_positive_pressure(u, P)
    if feed.F <= _ZERO_FLOW:
        raise _InputError(_error("column_empty_feed", "unit", u.id, target=u.id))
    ids = th.ids
    z = list(feed.zs)  # type: ignore[arg-type]
    lk, hk = ids.index(u.options["light_key"]), ids.index(u.options["heavy_key"])
    r_lk, r_hk = u.specs["lk_recovery"].value, u.specs["hk_recovery"].value
    factor = u.specs["reflux_ratio_factor"].value

    mid = th.flash_raw(z, P=P_m, VF=0.5)
    if mid.gas is None or mid.liquid0 is None:
        raise _InputError(_error("column_no_two_phase", "unit", u.id, target=u.id))
    K = [y / x if x > 0 else math.inf for y, x in zip(mid.gas.zs, mid.liquid0.zs)]
    alpha = [k / K[hk] for k in K]
    if alpha[lk] <= 1:
        raise _InputError(_error("keys_not_volatile", "unit", u.id, target=u.id))

    # Fenske: minimum stages and distribution of all components at total reflux.
    n_min = math.log((r_lk / (1 - r_lk)) * (r_hk / (1 - r_hk))) / math.log(alpha[lk])
    ratio_hk = (1 - r_hk) / r_hk  # d/b of the heavy key
    f = [feed.F * zi for zi in z]
    def overhead(fi: float, a: float) -> float:
        if fi <= 0:
            return 0.0  # absent component (α may be inf or nan here)
        if math.isinf(a):
            return fi  # non-condensable at column conditions: all overhead
        s = a ** n_min * ratio_hk
        return fi if math.isinf(s) else fi * s / (1 + s)

    d = [overhead(fi, a) for fi, a in zip(f, alpha)]
    b = [max(fi - di, 0.0) for fi, di in zip(f, d)]  # no round-off negatives (α → ∞ for gases)
    D, B = sum(d), sum(b)
    xD, xB = [di / D for di in d], [bi / B for bi in b]

    # Feed thermal condition q (liquid fraction after letdown to column pressure).
    q = 1 - th.flash(z, P=P_m, H=feed.H).VF  # type: ignore[arg-type, operator]

    # Underwood: Σ α_i z_i / (α_i − θ) = 1 − q with 1 < θ < α_LK (bisection).
    def underwood(theta: float) -> float:
        return sum(a * zi / (a - theta) for a, zi in zip(alpha, z) if zi > 0) - (1 - q)

    lo, hi = 1.0 + 1e-9, alpha[lk] - 1e-9
    for _ in range(200):
        theta = (lo + hi) / 2
        if underwood(theta) > 0:
            hi = theta
        else:
            lo = theta
    r_min = sum(a * x / (a - theta) for a, x in zip(alpha, xD) if x > 0) - 1
    if r_min <= 0:
        raise _InputError(_error("column_rmin_invalid", "unit", u.id, target=u.id))
    R = factor * r_min

    # Gilliland (Molokanov form).
    X = (R - r_min) / (R + 1)
    Y = 1 - math.exp((1 + 54.4 * X) / (11 + 117.2 * X) * (X - 1) / math.sqrt(X))
    n = (n_min + Y) / (1 - Y)

    # Kirkbride: N_R/N_S = [(z_HK/z_LK)(x_B,LK/x_D,HK)² (B/D)]^0.206.
    ratio = ((z[hk] / z[lk]) * (xB[lk] / xD[hk]) ** 2 * (B / D)) ** 0.206
    feed_stage = n * ratio / (1 + ratio)

    if "condenser_temperature" in u.specs:
        # Condenser at a given temperature (e.g. a partial condenser with a reflux drum): the
        # distillate leaves at that T and may be two-phase; the reflux is taken at the same state.
        dist = th.flash(xD, T=u.specs["condenser_temperature"].value, P=P)
    else:
        try:
            dist = th.flash(xD, P=P, VF=0.0)
        except Exception as exc:  # noqa: BLE001 — e.g. dissolved H2/CH4: no bubble point at P
            raise _InputError(_error("column_distillate_not_condensable", "unit", u.id,
                                     target=u.id)) from exc
    bott = th.flash(xB, P=P_b, VF=0.0)
    dew = th.flash(xD, P=P, VF=1.0)
    reflux_H = dist.H
    if "condenser_temperature" in u.specs and dist.VF:
        raw = th.flash_raw(xD, T=dist.T, P=P) if dist.VF < 1 else th.flash_raw(xD, P=P, VF=1.0)
        if raw.liquid0 is None:
            raise _InputError(_error("column_no_reflux", "unit", u.id, target=u.id))
        # below the dew point the whole liquid, which can be two liquids
        xR = [max(z - dist.VF * y, 0.0) / (1 - dist.VF) for z, y in zip(xD, raw.gas.zs)] if dist.VF < 1 else list(raw.liquid0.zs)
        reflux_H = th.flash(xR, P=P, T=raw.T).H if dist.VF < 1 else th.flash(xR, P=P, VF=0.0).H
        dew = th.flash([(a + R * b) / (R + 1) for a, b in zip(xD, xR)], P=P, VF=1.0)
    q_cond = -D * ((R + 1) * dew.H - dist.H - R * reflux_H)  # type: ignore[operator]
    q_reb = D * dist.H + B * bott.H - feed.F * feed.H - q_cond  # type: ignore[operator]

    products = {"distillate": _scaled(dist, D), "bottoms": _scaled(bott, B)}
    results = {
        "minimum_stages": _q(n_min, "1"),
        "stages": _q(n, "1"),
        "feed_stage": _q(feed_stage, "1"),
        "minimum_reflux_ratio": _q(r_min, "1"),
        "reflux_ratio": _q(R, "1"),
        "relative_volatility": _q(alpha[lk], "1"),
        "condenser_duty": _q(q_cond, "W"),
        "reboiler_duty": _q(q_reb, "W"),
        "pressure": _q(P, "Pa"),
    }
    results[_TRACE] = (_ut._shortcut, feed, products, results, th.ids, f, d, b, alpha, lk, hk,
                       r_lk, r_hk, P_m, q, theta, factor, X, Y, ratio, dew.H, reflux_H)
    return products, results


def _solve_kinetic_reactor(u, inlets, outs, th, fs):
    """CSTR or PFR with a kinetic rate law (see kinetics.py). Without a volume, the reactor is integrated
    over the catalyst mass."""
    feed = inlets["in"]
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    if feed.F <= _ZERO_FLOW:
        return {"out": _empty(feed.T, P)}, {"duty": _q(0.0, "W")}
    index = {cid: k for k, cid in enumerate(th.ids)}
    mws = th.constants.MWs
    for k, r in enumerate(u.options["reactions"], start=1):
        mass = sum(float(v) * mws[index[c]] for c, v in r["stoichiometry"].items())
        scale = sum(abs(float(v)) * mws[index[c]] for c, v in r["stoichiometry"].items())
        if abs(mass) > 1e-3 * scale:
            raise _InputError(_error("unbalanced_reaction", "unit", u.id, target=u.id, reaction=k,
                                     imbalance=round(mass, 4)))
    laws = parse_rate_laws(u.options["reactions"], th.ids, th)
    phase = u.options.get("phase", "gas")
    has_volume = "volume" in u.specs
    W = u.specs["catalyst_mass"].value if "catalyst_mass" in u.specs else 0.0
    V = u.specs["volume"].value if has_volume else W
    density = W / V  # 1 when the catalyst mass itself is the independent variable
    flows_in = [feed.F * z for z in feed.zs]  # type: ignore[union-attr]
    H_in = feed.F * (feed.H + th.Hf(feed.zs))  # type: ignore[arg-type, operator]
    T_fixed = u.specs["temperature"].value if "temperature" in u.specs else None
    Q = u.specs["duty"].value if "duty" in u.specs else 0.0

    def T_energy(flows: list[float], H_total: float) -> float:
        F = sum(flows)
        z = [f / F for f in flows]
        return th.flash(z, P=P, H=H_total / F - th.Hf(z)).T

    try:
        if not th.in_loop:  # the first passes of a recycle can lack what it brings back later
            check_feed(laws, th.ids, flows_in)
        if u.type == "cstr":
            # Several steady states need a temperature that follows from the heat of reaction. While a recycle
            # iterates, only the wanted state counts, so the search is left out there (D643).
            free = T_fixed is None
            sol = solve_cstr(th, laws, flows_in, P, V, phase,
                             (lambda fl: T_energy(fl, H_in + Q)) if free else (lambda fl: T_fixed), density,
                             seek=free and not th.in_loop, hot=free and u.options.get("steady_state") == "hot")
        else:
            sol = solve_pfr(th, laws, flows_in, P, V, phase,
                            (lambda fl, v: T_fixed) if T_fixed is not None
                            else (lambda fl, v: T_energy(fl, H_in + Q * v / V)), density)
    except (KineticsError, EquilibriumError) as exc:
        raise _InputError(_error(exc.code, "unit", u.id, target=u.id, **exc.params)) from exc
    F = sum(sol.flows)
    zs = [f / F for f in sol.flows]
    out = _scaled(th.flash(zs, T=sol.T, P=P), F)
    H_out = F * (out.H + th.Hf(zs))
    duty = H_out - H_in
    results: dict[str, Any] = {f"extent_{k + 1}": _q(e, "mol/s") for k, e in enumerate(sol.extents)}
    results.update({
        "duty": _q(duty, "W"),
        "temperature": _q(out.T, "K"),
        "pressure": _q(P, "Pa"),
        "vapor_fraction": _q(out.VF, "1"),
    })
    if len(sol.states) > 1:
        results[_WARNINGS] = [_issue(Severity.WARNING, "reactor_steady_states", "unit", u.id, target=u.id, count=len(sol.states),
                                     temperatures=", ".join(f"{T:.1f} K" for T in sol.states), shown=f"{out.T:.1f} K")]
    if has_volume:
        results["space_time"] = _q(V / (feed.F * molar_volume(th, phase, feed.T, P, feed.zs)), "s")
    if sol.profile is not None:
        prof = sol.profile
        results[_PROFILE] = {
            "axis": {"name": "volume" if has_volume else "catalyst_mass", "unit": "m3" if has_volume else "kg",
                     "values": prof["volume"]},
            "series": {
                "temperature": {"unit": "K", "values": prof["temperature"]},
                **{f"x_{cid}": {"unit": "1", "values": [z[k] for z in prof["z"]]} for k, cid in enumerate(th.ids)},
            },
        }
    results[_TRACE] = (_ut._reactor, u, feed, out, th.ids, flows_in, sol.flows, H_in, H_out,
                       results, (V, W, has_volume, phase, len(sol.profile["volume"]) if sol.profile else 0))
    return {"out": out}, results


def _solve_equilibrium_reactor(u, inlets, outs, th, fs):
    """Chemical equilibrium in the gas or liquid phase (see equilibrium.py)."""
    feed = inlets["in"]
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    if feed.F <= _ZERO_FLOW:
        return {"out": _empty(feed.T, P)}, {"duty": _q(0.0, "W")}
    index = {cid: k for k, cid in enumerate(th.ids)}
    mws = th.constants.MWs
    nus = []
    for k, r in enumerate(u.options["reactions"], start=1):
        nu = [0.0] * len(th.ids)
        for c, v in r["stoichiometry"].items():
            nu[index[c]] = float(v)
        if abs(sum(n * w for n, w in zip(nu, mws))) > 1e-3 * sum(abs(n) * w for n, w in zip(nu, mws)):
            raise _InputError(_error("unbalanced_reaction", "unit", u.id, target=u.id, reaction=k,
                                     imbalance=round(sum(n * w for n, w in zip(nu, mws)), 4)))
        nus.append(nu)
    flows_in = [feed.F * z for z in feed.zs]  # type: ignore[union-attr]
    H_in = feed.F * (feed.H + th.Hf(feed.zs))  # type: ignore[arg-type, operator]
    phase = u.options.get("phase", "gas")
    correlations = [r.get("ln_k") for r in u.options["reactions"]]

    def outlet(T: float) -> tuple[list[float], list[float], _State]:
        xi = solve_equilibrium(th, nus, flows_in, P, T, phase, correlations)
        flows = [max(f + sum(nu[i] * x for nu, x in zip(nus, xi)), 0.0) for i, f in enumerate(flows_in)]
        F = sum(flows)
        zs = [f / F for f in flows]
        return xi, flows, _scaled(th.flash(zs, T=T, P=P), F)

    try:
        if "temperature" in u.specs:
            T = u.specs["temperature"].value
        else:
            Q = u.specs["duty"].value

            def energy(T: float) -> float:
                _, _, out = outlet(T)
                return out.F * (out.H + th.Hf(out.zs)) - H_in - Q  # type: ignore[operator, arg-type]

            T = solve_adiabatic(energy, feed.T)
        xi, flows, out = outlet(T)
    except EquilibriumError as exc:
        raise _InputError(_error(exc.code, "unit", u.id, target=u.id, **exc.params)) from exc
    H_out = out.F * (out.H + th.Hf(out.zs))
    duty = H_out - H_in
    results: dict[str, Any] = {}
    for k, (x, nu) in enumerate(zip(xi, nus), start=1):
        results[f"extent_{k}"] = _q(x, "mol/s")
        results[f"equilibrium_constant_{k}"] = _q(
            math.exp(phase_ln_k(th, nu, T, P, phase, correlations[k - 1])), "1")
    issues: list[Issue] = []
    if (phase == "liquid" and out.VF > 0.01) or (phase == "gas" and out.VF < 0.99):
        issues.append(_issue(Severity.WARNING, "equilibrium_phase_mismatch", "unit", u.id,
                             target=u.id, phase=phase, vapor_fraction=round(out.VF, 3)))
    results.update({
        "duty": _q(duty, "W"),
        "temperature": _q(T, "K"),
        "pressure": _q(P, "Pa"),
        "vapor_fraction": _q(out.VF, "1"),
    })
    if issues:
        results[_WARNINGS] = issues
    results[_TRACE] = (_ut._reactor, u, feed, out, th.ids, flows_in, flows, H_in, H_out, results, phase)
    return {"out": out}, results


def _solve_gibbs_reactor(u, inlets, outs, th, fs):
    feed = inlets["in"]
    T = u.specs["temperature"].value
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    if feed.F <= _ZERO_FLOW:
        return {"out": _empty(T, P)}, {"duty": _q(0.0, "W")}

    def formation_enthalpy(zs):
        active = [(z, hf) for z, hf in zip(zs, th.constants.Hfgs) if z > 0]
        if any(hf is None for _, hf in active):
            raise EquilibriumError("missing_formation_data")
        return sum(z * hf for z, hf in active)

    try:
        outlet_flows = equilibrium_flows(th, [feed.F * z for z in feed.zs], T, P)
        total = sum(outlet_flows)
        zs = [flow / total for flow in outlet_flows]
        outlet = _scaled(th.flash(zs, T=T, P=P), total)
        if outlet.VF < 1.0 - 1e-7:
            raise EquilibriumError("gibbs_gas_only")
        duty = (total * (outlet.H + formation_enthalpy(zs))
                - feed.F * (feed.H + formation_enthalpy(feed.zs)))
    except EquilibriumError as exc:
        raise _InputError(_error(exc.code, "unit", u.id, target=u.id, **exc.params)) from exc
    return {"out": outlet}, {"duty": _q(duty, "W"), "temperature": _q(T, "K"),
                             "pressure": _q(P, "Pa"), "vapor_fraction": _q(outlet.VF, "1")}


_column_target_cache = ContextVar("column_target_cache", default=None)


@contextmanager
def reuse_column_targets():
    """Keep successful cold column targets for one synthesis evaluation."""
    token = _column_target_cache.set({})
    try:
        yield
    finally:
        _column_target_cache.reset(token)


def _column_target_key(u, inlets, outs, th):
    return json.dumps([
        [component.model_dump(mode="json") for component in th._fs.components],
        th._fs.thermo.model_dump(mode="json"),
        {port: vars(state) for port, state in inlets.items()},
        sorted(outs),
        {name: spec.model_dump(mode="json") for name, spec in u.specs.items()},
        u.options,
    ], sort_keys=True)


_COLUMN_LOSS = ("heat_loss_area", "heat_loss_coefficient", "ambient_temperature")
_COLUMN_SURROUNDINGS = ("condenser_subcooling", "condenser_pressure_drop", "reflux_pump_pressure",
                        "bottoms_pump_pressure", *_COLUMN_LOSS)
_PUMP_EFFICIENCY = 0.75  # the default of the pump


def _column_surroundings(u, P):
    """Arguments of `solve_column` for what stands around the stages (T1554, D1007)."""
    value = {name: u.specs[name].value for name in _COLUMN_SURROUNDINGS if name in u.specs}
    drop = value.get("condenser_pressure_drop", 0.0)
    if drop >= P:
        raise _InputError(_error("out_of_range", "unit", u.id, target=u.id, spec="condenser_pressure_drop", min=0, max=P))
    for name in ("reflux_pump_pressure", "bottoms_pump_pressure"):
        if value.get(name, P) < P:
            raise _InputError(_error("out_of_range", "unit", u.id, target=u.id, spec=name, min=P, max=None))
    if "heat_loss_area" in value and u.specs["number_of_stages"].value < 3:
        raise _InputError(_error("out_of_range", "unit", u.id, target=u.id, spec="number_of_stages", min=3, max=None))
    return {"subcooling": value.get("condenser_subcooling", 0.0), "condenser_drop": drop,
            "reflux_pump": value.get("reflux_pump_pressure"), "pump_efficiency": _PUMP_EFFICIENCY,
            "loss": (value["heat_loss_area"] * value["heat_loss_coefficient"], value["ambient_temperature"])
            if "heat_loss_area" in value else None}


def _solve_distillation_column(u, inlets, outs, th, fs):
    """Rigorous column by the bubble-point method (see column.py)."""
    P = u.specs["pressure"].value if "pressure" in u.specs else inlets["in"].P
    _require_positive_pressure(u, P)
    feeds = []
    for port, name in _COLUMN_FEED_SPECS.items():
        feed = inlets.get(port)
        if feed is not None and feed.F > _ZERO_FLOW:
            assert feed.zs is not None and feed.H is not None
            feeds.append(ColumnFeed(int(u.specs[name].value), feed.F, feed.zs, feed.H))
    if not feeds:
        raise _InputError(_error("column_empty_feed", "unit", u.id, target=u.id))
    if len(th.ids) < 2:
        raise _InputError(_error("column_needs_two_components", "unit", u.id, target=u.id))
    metric = u.options.get("column_target_metric", "fixed")
    D = u.specs["distillate_rate"].value if metric != "recovery" else 0.0
    R = u.specs["reflux_ratio"].value if metric != "purity" else 0.0
    warnings: list[Issue] = []
    total_feed = sum(feed.flow for feed in feeds)
    draws = {
        port: ColumnDraw(int(u.specs[f"{port}_stage"].value), u.specs[f"{port}_rate"].value,
                         port == "vapor_side_draw")
        for port in _COLUMN_DRAW_PORTS if port in outs
    }
    available = total_feed - sum(draw.flow for draw in draws.values())
    if th.in_loop and available > 0 and D >= 0.99 * available:
        # Inside a recycle loop the feed passes through low values while the loop converges:
        # limit D for this pass; if it is still limited at convergence, the warning stays.
        warnings.append(_issue(Severity.WARNING, "column_distillate_limited", "unit", u.id, target=u.id,
                               D=round(D, 4), F=round(available, 4)))
        D = 0.95 * available
    partial = u.options.get("condenser_type", "total") == "partial"
    around = _column_surroundings(u, P)
    first, *extra = feeds

    trials: list[tuple[float, float]] = []  # of the search for a purity or a recovery
    wanted, searched = (None, "1") if metric == "fixed" else (u.specs["column_target_fraction"].value, "1" if metric == "purity" else "mol/s")

    def calculate(reflux, distillate):
        try:
            return solve_column(th, first.composition, first.flow, first.enthalpy, P,
                                int(u.specs["number_of_stages"].value), first.stage, reflux,
                                distillate, partial_condenser=partial, extra_feeds=tuple(extra),
                                side_draws=tuple(draws.values()), **around)
        except ColumnError as exc:
            raise _InputError(_error(exc.code, "unit", u.id, target=u.id, **exc.params),
                              exc.log and (_st.failed_bubble_point, exc.log, trials, wanted, searched)) from exc

    target_results = {}
    if metric == "fixed":
        r = calculate(R, D)
    else:
        from scipy.optimize import brentq

        cache = _column_target_cache.get() if not th.in_loop else None
        cache_key = _column_target_key(u, inlets, outs, th) if cache is not None else None
        profiles = {} if cache is not None else None
        key = th.ids.index(u.options["column_target_component"])
        to_distillate = u.options.get("column_target_product", "distillate") == "distillate"
        component_feed = sum(feed.flow * feed.composition[key] for feed in feeds)
        target = u.specs["column_target_fraction"].value
        lower, upper = (u.specs[k].value for k in _COLUMN_TARGET_BOUNDS[metric])
        if metric == "recovery" and upper >= available:
            raise _InputError(_error("column_target_bounds", "unit", u.id, target=u.id))
        if component_feed <= _ZERO_FLOW:
            raise _InputError(_error("column_target_no_component", "unit", u.id, target=u.id))

        def trial(value):
            if profiles is not None and value in profiles:
                profile, achieved = profiles[value]
            else:
                profile = calculate(value, D) if metric == "purity" else calculate(R, value)
                if to_distillate:
                    fraction = (profile.y if partial else profile.x)[0][key]
                    rate = profile.D
                else:
                    fraction, rate = profile.x[-1][key], profile.B
                achieved = fraction if metric == "purity" else fraction * rate / component_feed
                if profiles is not None:
                    profiles[value] = profile, achieved
            trials.append((value, achieved))
            return profile, achieved

        cached = cache.get(cache_key) if cache is not None else None
        if cached is None:
            if (trial(lower)[1] - target) * (trial(upper)[1] - target) > 0.0:
                raise _InputError(_error("column_target_unreachable", "unit", u.id, target=u.id))
            found = brentq(lambda value: trial(value)[1] - target, lower, upper)
            r, achieved = trial(found)
            if not math.isclose(target, achieved, abs_tol=1e-6, rel_tol=0):
                raise _InputError(_error("column_target_unreachable", "unit", u.id, target=u.id))
            if cache is not None:
                # The outlets share profile arrays with the solver. Keep the
                # cached result private from the rest of the flowsheet.
                cache[cache_key] = copy.deepcopy((r, achieved, found, trials))
        else:
            r, achieved, found, trials = copy.deepcopy(cached)
        name, unit = ("reflux_ratio", "1") if metric == "purity" else ("distillate_rate", "mol/s")
        target_results = {name: _q(found, unit), "column_target_achieved": _q(achieved, "1")}
    warnings += two_liquids(u.id, th, r.T, [P] * len(r.T), r.x)
    N = len(r.T)
    drum = P - around["condenser_drop"]
    dist = (_State(r.T[0], drum, r.D, r.y[0], r.HV[0], 1.0)
            if partial else _State(r.T[0], drum, r.D, r.x[0], r.HL[0], 0.0))
    if around["reflux_pump"] is not None and not partial:
        dist = _scaled(th.flash(r.x[0], P=around["reflux_pump"], H=r.HL[0]), r.D)
    bott = _State(r.T[N - 1], P, r.B, r.x[N - 1], r.HL[N - 1], 0.0)
    power = r.pump_power
    if "bottoms_pump_pressure" in u.specs:
        above = u.specs["bottoms_pump_pressure"].value
        lift = th.liquid_volume(bott.zs, bott.T, P) * (above - P) / _PUMP_EFFICIENCY
        bott = _scaled(th.flash(bott.zs, P=above, H=bott.H + lift), r.B)
        power += lift * r.B
    surroundings = {
        **({"power": _q(power, "W")} if "reflux_pump_pressure" in u.specs or "bottoms_pump_pressure" in u.specs else {}),
        **({"surroundings_duty": _q(-r.heat_loss, "W")} if around["loss"] else {})}
    products = {"distillate": dist, "bottoms": bott}
    for port, draw in draws.items():
        j = draw.stage - 1
        if draw.vapor:
            products[port] = _State(r.T[j], P, draw.flow, r.y[j], r.HV[j], 1.0)
        else:
            products[port] = _State(r.T[j], P, draw.flow, r.x[j], r.HL[j], 0.0)
    reboiler_results = {}
    if u.options.get("reboiler_type") == "thermosiphon":
        fraction = u.specs["reboiler_vapor_fraction"].value
        boilup = r.V[-1]
        circulation = boilup / fraction
        if not math.isfinite(circulation):
            raise _InputError(_error("out_of_range", "unit", u.id, target=u.id,
                                     spec="reboiler_vapor_fraction", min=0, max=1))
        reboiler_results = {"reboiler_circulation_rate": _q(circulation, "mol/s"),
                            "reboiler_liquid_return_rate": _q(circulation - boilup, "mol/s")}
    results = {
        **({_WARNINGS: warnings} if warnings else {}),
        **reboiler_results,
        **target_results,
        **_column_rating(u, th, r, P),
        "condenser_duty": _q(r.Qc, "W"),
        "reboiler_duty": _q(r.Qr, "W"),
        **surroundings,
        "top_temperature": _q(r.T[0], "K"),
        "bottom_temperature": _q(r.T[N - 1], "K"),
        "reflux_rate": _q(r.L[0], "mol/s"),
        "boilup_rate": _q(r.V[N - 1], "mol/s"),
        "iterations": _q(float(r.iterations), "1"),
        "pressure": _q(P, "Pa"),
        _PROFILE: {
            "axis": {"name": "stage", "unit": "1", "values": [float(j + 1) for j in range(N)]},
            "series": {
                "temperature": {"unit": "K", "values": list(r.T)},
                "liquid_flow": {"unit": "mol/s", "values": list(r.L)},
                "vapor_flow": {"unit": "mol/s", "values": list(r.V)},
                **{f"x_{cid}": {"unit": "1", "values": [r.x[j][k] for j in range(N)]}
                   for k, cid in enumerate(th.ids)},
                **{f"y_{cid}": {"unit": "1", "values": [r.y[j][k] for j in range(N)]}
                   for k, cid in enumerate(th.ids)},
            },
        },
    }
    results[_TRACE] = (_ut._rigorous, products, results, feeds, draws, r, partial, trials, wanted, searched)
    return products, results


def _column_rating(u, th, profile, pressure):
    """Active internals, after Smith, Chemical Process Design and Integration (2005), Ch. 11.

    A uniform diameter uses the largest vapour volume rate entering the column
    from below any stage. Condenser and reboiler lie outside the active internals.
    """
    internals = u.options.get("column_internals", "none")
    if internals == "none":
        return {}
    volumetric_flow = max(rate * th.flasher.gas.to(T=temperature, P=pressure, zs=composition).V()
                         for rate, temperature, composition in zip(profile.V[1:], profile.T[1:], profile.y[1:]))
    design_velocity = u.specs["column_vapor_velocity"].value
    diameter = math.sqrt(4 * volumetric_flow / (math.pi * design_velocity))
    stages = len(profile.T) - 2
    result = {"column_diameter": _q(diameter, "m"), "column_internal_stages": _q(stages, "1")}
    if internals == "trays":
        trays = math.ceil(stages / u.specs["column_tray_efficiency"].value)
        result["column_actual_trays"] = _q(trays, "1")
        height = trays * u.specs["column_tray_spacing"].value
    else:
        height = stages * u.specs["column_hetp"].value
    result["column_active_height"] = _q(height, "m")
    return result


def _solve_air_cooler(u, inlets, outs, th, fs):
    from ..air_cooler import _solve_air_cooler as solve

    return solve(u, inlets, outs, th, fs)


_SOLVERS: dict[str, Solver] = {
    "absorber": _solve_contact_column,
    "stripper": _solve_contact_column,
    "liquid_liquid_extractor": _solve_contact_column,
    "distillation_column": _solve_distillation_column,
    "cstr": _solve_kinetic_reactor,
    "equilibrium_reactor": _solve_equilibrium_reactor,
    "gibbs_reactor": _solve_gibbs_reactor,
    "component_splitter": _solve_component_splitter,
    "yield_reactor": _solve_yield_reactor,
    "pfr": _solve_kinetic_reactor,
    "pump": _solve_pump,
    "compressor": _solve_compressor,
    "expander": _solve_expander,
    "polytropic_compressor": _solve_advanced_compressor,
    "multistage_compressor": _solve_advanced_compressor,
    "pipe": _solve_pipe,
    "heat_exchanger": _solve_heat_exchanger,
    "conversion_reactor": _solve_conversion_reactor,
    "shortcut_column": _solve_shortcut_column,
    "feed": _solve_feed,
    "product": _solve_product,
    "mixer": _solve_mixer,
    "splitter": _solve_splitter,
    "filter": _solve_filter,
    "heater": _solve_heater,
    "air_cooler": _solve_air_cooler,
    "valve": _solve_valve,
    "flash": _solve_flash,
    "decanter": _solve_multiphase,
    "three_phase_flash": _solve_multiphase,
    **dict.fromkeys(unit_models.MODELS, unit_models.solve),
}

_adapter.register(ReferenceAdapter())
