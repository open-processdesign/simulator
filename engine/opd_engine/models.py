"""Pydantic models for the OPD flowsheet format (v0.1).

These mirror `schema/flowsheet.schema.json` (the source of truth). A test keeps the two
in sync by validating every example with both. All quantities are SI (see DECISIONS.md D007).

Structural rules (types, required fields, enums, id patterns) are enforced on parse and
raise `pydantic.ValidationError`. Cross-reference rules (a stream points to an existing
unit, mole fractions sum to 1, …) are user-facing problems and are reported as `Issue`
objects by `check_references`, so the UI can show and highlight them.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from .adapter import Issue, Severity, Target
from .migrate import upgrade

Id = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")]
Fraction = Annotated[float, Field(ge=0.0, le=1.0)]

ThermoPackage = Literal["IDEAL", "PR", "SRK", "NRTL", "WILSON", "UNIQUAC", "UNIFAC", "UNIFAC_DORTMUND", "PCSAFT", "CPA", "IAPWS97", "PITZER", "LKP", "MARGULES", "VANLAAR", "REGULAR", "PRSV", "TCPR", "BWRS", "FLORY", "KVALUE", "GRAYSON", "GERG2008", "PSRK"]
# Models whose enthalpy may be combined with the equilibrium of another method (T343).
EnthalpyPackage = Literal["IDEAL", "PR", "PRSV", "TCPR", "SRK", "PCSAFT", "CPA", "LKP", "BWRS", "GERG2008", "PSRK"]
UnitType = Literal[
    "feed", "product", "mixer", "splitter", "flash", "decanter", "three_phase_flash", "heater", "heat_exchanger",
    "pump", "compressor", "valve", "conversion_reactor", "shortcut_column",
    "distillation_column", "cstr", "pfr", "equilibrium_reactor", "expander",
    "polytropic_compressor", "multistage_compressor", "pipe", "gibbs_reactor", "component_splitter", "yield_reactor",
    "absorber", "stripper", "liquid_liquid_extractor", "air_cooler", "filter", "evaporator", "crystallizer",
    "fired_heater", "multistream_exchanger", "multi_effect_evaporator",
    "packed_bed_reactor", "fluidised_bed_reactor", "trickle_bed_reactor", "gas_liquid_reactor",
    "rated_pump", "rated_compressor", "rated_valve", "line_manifold", "stage_column", "rate_based_column", "reactive_column",
    "gas_cyclone", "bag_filter", "electrostatic_precipitator", "hydrocyclone", "sedimenting_centrifuge", "thickener", "washing_thickeners",
    "gas_membrane", "reverse_osmosis", "adsorption_beds", "freeze_out_drum",
    "crusher", "ball_mill", "screen", "solution_crystallizer", "rotary_dryer", "tunnel_dryer", "batch_dryer",
]
ParameterSource = Literal["database", "user", "literature", "regression", "default"]

FRACTION_TOLERANCE = 1e-6


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Quantity(_Strict):
    value: float
    unit: str


class PetroleumProperties(_Strict):
    mean_boiling_point_K: FiniteFloat = Field(gt=0)
    molar_mass_kg_mol: FiniteFloat = Field(gt=0)
    critical_temperature_K: FiniteFloat = Field(gt=0)
    critical_pressure_Pa: FiniteFloat = Field(gt=101325)
    critical_volume_m3_mol: FiniteFloat = Field(gt=0)
    acentric_factor: FiniteFloat

    @model_validator(mode="after")
    def critical_above_boiling(self):
        if self.critical_temperature_K <= self.mean_boiling_point_K:
            raise ValueError("critical temperature must exceed normal boiling temperature")
        return self


class GasHeatCapacity(_Strict):
    """Cp = c0 + c1 T + c2 T² + … in J/(mol·K), T in K."""

    coefficients: list[FiniteFloat] = Field(min_length=1, max_length=5)
    T_min: FiniteFloat = Field(gt=0)
    T_max: FiniteFloat = Field(gt=0)


class AntoineEquation(_Strict):
    """log10(P/Pa) = A − B / (T/K + C)."""

    A: FiniteFloat
    B: FiniteFloat
    C: FiniteFloat
    T_min: FiniteFloat = Field(gt=0)
    T_max: FiniteFloat = Field(gt=0)


class UserProperties(_Strict):
    """A component the databases do not have (T149). Values left out are estimated."""

    molar_mass_kg_mol: FiniteFloat | None = Field(default=None, gt=0)
    boiling_point_K: FiniteFloat | None = Field(default=None, gt=0)
    critical_temperature_K: FiniteFloat | None = Field(default=None, gt=0)
    critical_pressure_Pa: FiniteFloat | None = Field(default=None, gt=101325)
    critical_volume_m3_mol: FiniteFloat | None = Field(default=None, gt=0)
    acentric_factor: FiniteFloat | None = None
    heat_of_formation_J_mol: FiniteFloat | None = None  # ideal gas, 298.15 K
    gibbs_of_formation_J_mol: FiniteFloat | None = None
    gas_heat_capacity: GasHeatCapacity | None = None
    antoine: AntoineEquation | None = None
    joback_groups: dict[str, Annotated[int, Field(ge=0)]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def ordered_ranges(self):
        for part in (self.gas_heat_capacity, self.antoine):
            if part is not None and part.T_max <= part.T_min:
                raise ValueError("T_max must exceed T_min")
        return self


CorrelatedProperty = Literal[
    "vapor_pressure", "heat_of_vaporization", "gas_heat_capacity", "liquid_heat_capacity", "liquid_density",
    "liquid_viscosity", "gas_viscosity", "liquid_conductivity", "gas_conductivity", "surface_tension",
]


class PropertyCorrelation(_Strict):
    """A temperature equation entered for one property (T186), see `adapters/correlations.py`.

    factor × equation(T in K) is the property in SI units on a molar basis (Pa, J/mol, J/(mol·K),
    mol/m³, Pa·s, W/(m·K), N/m). With coefficients for J/(kmol·K), factor is 0.001."""

    property: CorrelatedProperty
    equation: Literal["DIPPR100", "DIPPR101", "DIPPR102", "DIPPR104", "DIPPR105", "DIPPR106", "DIPPR107", "DIPPR114",
                      "DIPPR116", "DIPPR127", "ANTOINE", "WAGNER25", "WAGNER36"]
    coefficients: list[FiniteFloat] = Field(min_length=1, max_length=7)
    factor: FiniteFloat = Field(default=1.0, gt=0)
    T_min: FiniteFloat = Field(gt=0)
    T_max: FiniteFloat = Field(gt=0)
    reference: str | None = None

    @model_validator(mode="after")
    def ordered_range(self):
        if self.T_max <= self.T_min:
            raise ValueError("T_max must exceed T_min")
        return self


class Component(_Strict):
    id: Id
    name: str
    cas: Annotated[str, Field(pattern=r"^[0-9]{2,7}-[0-9]{2}-[0-9]$")] | None = None
    formula: str | None = None
    petroleum: PetroleumProperties | None = None
    user: UserProperties | None = None
    correlations: list[PropertyCorrelation] = Field(default_factory=list)

    @model_validator(mode="after")
    def one_equation_per_property(self):
        if len({c.property for c in self.correlations}) != len(self.correlations):
            raise ValueError("only one correlation per property")
        return self

    @model_validator(mode="after")
    def one_kind(self):
        if sum(v is not None for v in (self.cas, self.petroleum, self.user)) != 1:
            raise ValueError("component requires exactly one of a CAS number, petroleum or user properties")
        return self


class BinaryParameter(_Strict):
    i: Id
    j: Id
    name: str
    value: float
    source: ParameterSource
    reference: str | None = None


class KPoint(_Strict):
    temperature: FiniteFloat = Field(gt=0)
    k: FiniteFloat = Field(gt=0)


class KValue(_Strict):
    """K = y/x of one component at one pressure (T339–T341): ln K = a + b/T + c ln T + d T + e T², or a table."""

    component: Id
    pressure: FiniteFloat = Field(gt=0)
    coefficients: list[FiniteFloat] | None = Field(default=None, min_length=1, max_length=5)
    t_min: FiniteFloat | None = Field(default=None, gt=0)
    t_max: FiniteFloat | None = Field(default=None, gt=0)
    points: list[KPoint] | None = Field(default=None, min_length=2)
    reference: str | None = None

    @model_validator(mode="after")
    def _one_form(self) -> "KValue":
        if (self.coefficients is None) == (self.points is None):
            raise ValueError("a K-value entry needs either coefficients or points")
        if self.points and len({p.temperature for p in self.points}) < len(self.points):
            raise ValueError("a K-value table has the same temperature twice")
        if self.t_min and self.t_max and self.t_min >= self.t_max:
            raise ValueError("t_min of a K-value entry must be below t_max")
        return self


class Thermo(_Strict):
    package: ThermoPackage
    enthalpy: EnthalpyPackage | None = None  # None: the method's own
    k_values: list[KValue] = Field(default_factory=list)  # used by KVALUE
    binary_parameters: list[BinaryParameter] = Field(default_factory=list)
    henry_components: list[Id] = Field(default_factory=list)  # Henry's law solutes (NRTL, WILSON)


class Unit(_Strict):
    id: Id
    type: UnitType
    label: str | None = None
    specs: dict[str, Quantity] = Field(default_factory=dict)
    options: dict[str, Any] = Field(default_factory=dict)
    thermo: Thermo | None = None  # its own method and parameters; None: those of the flowsheet


class Port(_Strict):
    unit: Id
    port: str


class ParticleSize(_Strict):
    size: FiniteFloat = Field(gt=0)
    passing: Fraction


class SolidFlow(_Strict):
    mass_flow: FiniteFloat = Field(ge=0)
    density: FiniteFloat | None = Field(default=None, gt=0)
    specific_heat: FiniteFloat | None = Field(default=None, gt=0)
    psd: list[ParticleSize] | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def ordered_distribution(self):
        if self.psd and (self.psd[-1].passing != 1 or any(
            a.size >= b.size or a.passing > b.passing for a, b in zip(self.psd, self.psd[1:])
        )):
            raise ValueError("PSD sizes must increase and cumulative fractions must rise to one")
        return self


class StreamState(_Strict):
    temperature: Quantity | None = None
    pressure: Quantity | None = None
    molar_flow: Quantity | None = None
    vapor_fraction: Quantity | None = None
    mole_fractions: dict[str, Fraction] | None = None
    solids: dict[Id, SolidFlow] | None = None


class StreamResult(StreamState):
    """A solved stream: its state plus derived properties (T140); unavailable ones are None."""

    mass_flow: Quantity | None = None
    volumetric_flow: Quantity | None = None
    molar_mass: Quantity | None = None
    density: Quantity | None = None
    molar_enthalpy: Quantity | None = None
    enthalpy_flow: Quantity | None = None
    molar_entropy: Quantity | None = None
    molar_heat_capacity: Quantity | None = None
    viscosity: Quantity | None = None
    mass_fractions: dict[str, Fraction] | None = None
    ph: Quantity | None = None  # of the liquid of a salt solution, with the molality of its ions and molecules (T359)
    ionic_strength: Quantity | None = None
    species: dict[str, Quantity] | None = None


class Stream(_Strict):
    id: Id
    label: str | None = None
    from_: Port = Field(alias="from")
    to: Port
    state: StreamState | None = None


class Series(_Strict):
    unit: str
    values: list[float]


class Axis(_Strict):
    name: str
    unit: str
    values: list[float]


class Profile(_Strict):
    """Values along a unit (e.g. per column stage), all series as long as the axis."""

    axis: Axis
    series: dict[str, Series] = Field(default_factory=dict)


class StudyVariable(_Strict):
    """An input or result; `formula` names a study formula, `plant` a total of utilities or equipment."""

    kind: Literal["unit", "stream", "formula", "plant"]
    id: Id
    field: str = Field(min_length=1)

    def key(self) -> tuple[str, str, str]:
        return self.kind, self.id, self.field


class SetSpec(_Strict):
    source: StudyVariable
    destination: StudyVariable
    factor: FiniteFloat = 1
    offset: FiniteFloat = 0


class AdjustSpec(_Strict):
    variable: StudyVariable
    observe: StudyVariable
    target: Quantity
    lower: FiniteFloat
    upper: FiniteFloat

    @model_validator(mode="after")
    def bounds_in_order(self):
        if self.lower >= self.upper:
            raise ValueError("adjust lower bound must be below its upper bound")
        return self


class SensitivitySpec(_Strict):
    variable: StudyVariable
    values: list[FiniteFloat] = Field(min_length=1, max_length=101)
    observe: list[StudyVariable] = Field(min_length=1, max_length=20)


class FormulaSpec(_Strict):
    """A value calculated from others (SI). With `destination` it writes an input, from inputs only."""

    id: Id
    expression: str = Field(min_length=1, max_length=500)
    variables: dict[str, StudyVariable] = Field(default_factory=dict, max_length=20)
    unit: str = "1"
    destination: StudyVariable | None = None


class BoundedVariable(_Strict):
    integer: bool = False
    variable: StudyVariable
    lower: FiniteFloat
    upper: FiniteFloat

    @model_validator(mode="after")
    def bounds_in_order(self):
        if self.lower >= self.upper:
            raise ValueError("optimiser lower bound must be below its upper bound")
        if self.integer and not (self.lower.is_integer() and self.upper.is_integer()):
            raise ValueError("integer optimiser inputs need whole-number bounds")
        return self


class ConstraintSpec(_Strict):
    observe: StudyVariable
    lower: FiniteFloat | None = None
    upper: FiniteFloat | None = None

    @model_validator(mode="after")
    def has_a_limit(self):
        if self.lower is None and self.upper is None:
            raise ValueError("a constraint needs a lower or an upper limit")
        if self.lower is not None and self.upper is not None and self.lower >= self.upper:
            raise ValueError("a constraint's lower limit must be below its upper limit")
        return self


class OptimizeSpec(_Strict):
    goal: Literal["minimize", "maximize"]
    objective: StudyVariable
    variables: list[BoundedVariable] = Field(min_length=1, max_length=5)
    constraints: list[ConstraintSpec] = Field(default_factory=list, max_length=10)


class Study(_Strict):
    sets: list[SetSpec] = Field(default_factory=list, max_length=20)
    adjust: list[AdjustSpec] = Field(default_factory=list, max_length=10)
    sensitivity: SensitivitySpec | None = None
    formulas: list[FormulaSpec] = Field(default_factory=list, max_length=20)
    optimize: OptimizeSpec | None = None


class TraceColumn(_Strict):
    name: str
    unit: str


class TraceRow(_Strict):
    label: str
    values: list[float]


class TraceTable(_Strict):
    columns: list[TraceColumn]
    rows: list[TraceRow]


class TraceStep(_Strict):
    key: str
    values: dict[str, Quantity] = Field(default_factory=dict)
    table: TraceTable | None = None


class Trace(_Strict):
    """How the engine solved a unit (T130): ordered steps with the numbers it used."""

    references: list[str] = Field(default_factory=list)
    steps: list[TraceStep]


class Balance(_Strict):
    overall: dict[str, Quantity]
    components: dict[str, dict[str, Quantity]]
    solid_components: dict[str, dict[str, Quantity]] | None = None
    units: dict[str, dict[str, Quantity]]


class Results(_Strict):
    engine: str | None = None
    engine_version: str | None = None
    converged: bool | None = None
    timestamp: str | None = None
    streams: dict[str, StreamResult] = Field(default_factory=dict)
    units: dict[str, dict[str, Quantity]] = Field(default_factory=dict)
    balance: Balance | None = None
    profiles: dict[str, Profile] = Field(default_factory=dict)
    study: dict[str, Any] | None = None
    traces: dict[str, Trace] = Field(default_factory=dict)


class Position(BaseModel):
    model_config = ConfigDict(extra="allow")
    x: float
    y: float


class EconomicsInputs(_Strict):
    """Optional cost and cash flow assumptions for the browser economics calculation."""

    currency: str | None = None
    equipment_cost_source: Literal["quoted", "turton"] | None = None
    costed_unit_ids: list[Id] | None = None
    reference_purchase_cost: FiniteFloat | None = None
    reference_cepci: FiniteFloat | None = None
    estimate_cepci: FiniteFloat | None = None
    installation_factor: FiniteFloat | None = None
    other_capex: FiniteFloat | None = None
    annual_opex: FiniteFloat | None = None
    annual_revenue: FiniteFloat | None = None
    operating_years: FiniteFloat | None = None
    discount_rate: FiniteFloat | None = None


class Flowsheet(_Strict):
    format: Literal["opd-flowsheet"] = "opd-flowsheet"
    version: Literal["0.1"] = "0.1"
    name: Annotated[str, Field(min_length=1)]
    description: str | None = None
    components: list[Component]
    thermo: Thermo
    units: list[Unit]
    streams: list[Stream]
    study: Study | None = None
    economics: EconomicsInputs | None = None
    results: Results | None = None
    # Instructor mode (T131): read by the web app only; engines ignore it.
    assignment: dict[str, Any] | None = None
    # Hazard worksheet, alarm limits and report record (D200): checked by hazop.py and alarms.py, not by the solver.
    safety: dict[str, Any] | None = None
    # Instruments and valves of the P&ID drawing (D202): read by the web app only.
    pid: dict[str, Any] | None = None
    # Layers, notes, callouts and dimensions of the drawing (D206): read by the web app only.
    drawing: dict[str, Any] | None = None
    # Parts of the flowsheet drawn as one block (T275, D249): the solver always sees every unit.
    subflowsheets: list[dict[str, Any]] | None = None
    layout: dict[str, Position] = Field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to the on-disk JSON shape: aliases, only fields that were set,
        plus `format` and `version`, which every document must carry."""
        body = self.model_dump(by_alias=True, exclude_none=True, exclude_unset=True)
        return {"format": self.format, "version": self.version, **body}

    def unit(self, unit_id: str) -> Unit | None:
        return next((u for u in self.units if u.id == unit_id), None)

    def stream(self, stream_id: str) -> Stream | None:
        return next((s for s in self.streams if s.id == stream_id), None)


def load(source: str | Path | dict[str, Any]) -> Flowsheet:
    """Parse a flowsheet from a dict, a JSON string, or a path to a .opd.json file."""
    if isinstance(source, Path) or (isinstance(source, str) and source.endswith(".json")):
        source = Path(source).read_text(encoding="utf-8")
    if isinstance(source, dict):
        return Flowsheet.model_validate(upgrade(source))
    return Flowsheet.model_validate(upgrade(json.loads(source)))


def _duplicates(ids: list[str]) -> set[str]:
    seen: set[str] = set()
    return {i for i in ids if i in seen or seen.add(i)}


def check_references(doc: Flowsheet) -> list[Issue]:
    """Cross-reference checks that the JSON Schema cannot express.

    Returns user-facing issues; an empty list means the document is consistent.
    Engine-specific checks (missing specs for a unit type) belong to adapters.
    """
    issues: list[Issue] = []

    def err(code: str, kind: str, id_: str | None, **params: Any) -> None:
        issues.append(Issue(Severity.ERROR, code, f"issues.{code}", Target(kind, id_), params))

    for kind, ids in (
        ("component", [c.id for c in doc.components]),
        ("unit", [u.id for u in doc.units]),
        ("stream", [s.id for s in doc.streams]),
    ):
        for dup in sorted(_duplicates(ids)):
            err("duplicate_id", kind, dup, id=dup)

    unit_ids = {u.id for u in doc.units}
    comp_ids = {c.id for c in doc.components}

    for s in doc.streams:
        for end in (s.from_, s.to):
            if end.unit not in unit_ids:
                err("unknown_unit", "stream", s.id, unit=end.unit)
        source = doc.unit(s.from_.unit)
        if source and source.type != "feed" and s.state and s.state.solids:
            if any(solid.mass_flow > 0 for solid in s.state.solids.values()):
                err("invalid_option", "stream", s.id, target=s.id, option="solids on a non-feed stream")
        fractions = s.state.mole_fractions if s.state else None
        if fractions:
            unknown = sorted(set(fractions) - comp_ids)
            if unknown:
                err("unknown_component", "stream", s.id, components=unknown)
            total = sum(fractions.values())
            if abs(total - 1.0) > FRACTION_TOLERANCE:
                err("fractions_not_normalized", "stream", s.id, sum=round(total, 6))

    used_ports: dict[tuple[str, str], str] = {}
    for s in doc.streams:
        for end in (s.from_, s.to):
            key = (end.unit, end.port)
            if key in used_ports and used_ports[key] != s.id:
                err("port_used_twice", "unit", end.unit, port=end.port,
                    streams=[used_ports[key], s.id])
            used_ports.setdefault(key, s.id)

    for thermo, where in ((doc.thermo, ("thermo", None)), *((u.thermo, ("unit", u.id)) for u in doc.units if u.thermo)):
        named = [cid for p in thermo.binary_parameters for cid in (p.i, p.j)] + thermo.henry_components
        for cid in named:
            if cid not in comp_ids:
                err("unknown_component", *where, components=[cid])

    for uid in doc.layout:
        if uid not in unit_ids:
            issues.append(Issue(Severity.WARNING, "layout_orphan", "issues.layout_orphan",
                                Target("unit", uid), {"unit": uid}))
    return issues
