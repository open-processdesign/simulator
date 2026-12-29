"""The data that the parts of the sequence prototype exchange (T1371, D769).

    sequences.py  (T1371)  -> Comparison: the problem and every candidate, nothing calculated
    screening.py  (T1372)  fills `screening` of each candidate, or `halted` of the comparison
    evaluate.py   (T1373)  fills `rigorous`; (T1374) fills `cost`, `basis` and `search`
    report.py     (T1375)  fills `verdict` and turns the reasons into text
    web/          (T1376)  shows it and opens `document` or `rigorous.document`

Each part takes a `Comparison` and returns a new one; it never removes a candidate. In JSON it is
`Comparison.to_dict()`, read back with `Comparison.model_validate`. All quantities are SI, money is in
the currency of the basis.

Rules that the models enforce, so that no part can forget them:

- A number stands in a `Figure`, which names the calculation, the input or the publication it comes from.
  The parameters of a `Reason` hold names only, never numbers. There is no reliability score.
- What was left out, failed or was rejected carries a reason, and an elimination also its numbers.
- `not_converged` (the numbers failed) and `infeasible` (the specification cannot be met) are two results.
  A candidate that did not converge can be `undecided`, but never `rejected`.
- Four-component rigorous results still need validation. Larger problems use screening.
- `origin` is `fixture` for invented test data; the app must not show such a comparison as a result.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from ..models import Flowsheet, Id, StreamState

VERSION = "0.1"
MIN_COMPONENTS, MAX_COMPONENTS = 3, 6
RIGOROUS_COMPONENTS = 3  # rigorous solution and validation of the prototype stop here

#: Reason code -> the parameters it needs (names and ids, no numbers) and the quantities of its figures.
#: Another code is one more line here and one text per language in the report.
REASONS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    # Screening (T1372)
    "within_screening_error": (("best",), ("screening_measure", "best_measure", "screening_error")),
    "best_of_screening": ((), ("screening_measure",)),
    "clearly_worse": (("best",), ("screening_measure", "best_measure", "screening_error")),
    "shortcut_failed": (("unit", "issue"), ()),
    "assumption_not_met": (("unit", "assumption"), ()),
    "screening_not_possible": (("issue",), ()),
    "azeotrope": (("components",), ("temperature", "pressure")),
    "second_liquid": (("components",), ("temperature", "pressure")),
    # Rigorous solution (T1373)
    "targets_met": ((), ()),
    "not_converged": (("unit", "issue"), ()),
    "purity_not_reached": (("component",), ("required", "reached")),
    "recovery_not_reached": (("component",), ("required", "reached")),
    "balance_not_closed": (("balance",), ("error", "tolerance")),
    "outside_rigorous_scope": ((), ()),
    # Cost and search (T1374)
    "lowest_cost": ((), ("annual_cost",)),
    "cost_incomplete": (("unit",), ()),
    "stopped_by_user": ((), ()),
    "budget_used": ((), ()),
    # Verdict (T1375)
    "costlier": (("best",), ("annual_cost", "best_cost", "difference", "uncertainty")),
    "cannot_be_distinguished": (("other",), ("difference", "uncertainty")),
}


class _Part(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(_Part):
    """Where a number comes from."""

    kind: Literal["calculation", "input", "literature"]
    ref: str = Field(min_length=1)  # function of the engine ("adapters.reference:shortcut_column"), name of the input, or citation
    unit: Id | None = None  # the unit or stream of the candidate's document that it was read from
    stream: Id | None = None


class Figure(_Part):
    """A number with its name, unit and source."""

    quantity: str = Field(min_length=1)
    value: FiniteFloat
    unit: str
    source: Source


class Reason(_Part):
    """Why something was kept, left out, failed or decided: a code of `REASONS`, names, and the numbers behind it."""

    code: str
    params: dict[str, str | list[str]] = Field(default_factory=dict)
    figures: list[Figure] = Field(default_factory=list)

    @model_validator(mode="after")
    def _complete(self) -> "Reason":
        if self.code not in REASONS:
            raise ValueError(f"unknown reason {self.code}")
        params, quantities = REASONS[self.code]
        if set(self.params) != set(params):
            raise ValueError(f"reason {self.code} needs the parameters {sorted(params)}, not {sorted(self.params)}")
        missing = sorted(set(quantities) - {f.quantity for f in self.figures})
        if missing:
            raise ValueError(f"reason {self.code} lacks its numbers: {', '.join(missing)}")
        return self


Share = Annotated[FiniteFloat, Field(gt=0, lt=1)]


class Target(_Part):
    """What the product of one component must reach: its mole fraction there and the share of the feed that ends up in it."""

    component: Id
    purity: Share
    recovery: Share

    @property
    def members(self) -> list[str]:
        return [self.component]


class ProductGroup(_Part):
    """An ordered product group. Range bounds are mole fractions of the full product."""

    components: list[Id] = Field(min_length=1)
    purity: Share
    recovery: Share
    composition_ranges: dict[Id, tuple[FiniteFloat, FiniteFloat]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_ranges(self) -> "ProductGroup":
        if any(c not in self.components or not 0 <= low <= high <= 1
               for c, (low, high) in self.composition_ranges.items()):
            raise ValueError("composition ranges require group members and ordered bounds in [0, 1]")
        return self

    @property
    def component(self) -> str:
        """The lightest member identifies this product stream in the comparison."""
        return self.components[0]

    @property
    def members(self) -> list[str]:
        return self.components


class PressureSelection(_Part):
    """Opt in to utility-selected pressures (D982). Temperatures are in K."""

    decomposition_temperature: FiniteFloat | None = Field(default=None, gt=0, strict=True)


class HeatIntegration(_Part):
    """One condenser supplies the other column's reboiler (D983)."""

    donor: Literal["first", "second"] = "second"


class FeedFlash(_Part):
    """Opt in to a same-pressure adiabatic flash ahead of a direct train."""


class Problem(_Part):
    """The separation. Every candidate gets the same feed and the same targets."""

    components: list[Id] = Field(min_length=MIN_COMPONENTS, max_length=MAX_COMPONENTS)  # from light to heavy
    feed: StreamState
    targets: list[Target]  # one per component, in the same order
    pressure: FiniteFloat = Field(gt=0)  # Pa, of every column as generated
    reflux_ratio_factor: FiniteFloat = Field(gt=1)  # R/Rmin of the shortcut columns as generated
    pressure_selection: PressureSelection | None = None
    heat_integration: HeatIntegration | None = None
    feeds: list[StreamState] | None = Field(default=None, min_length=2)
    product_groups: list[ProductGroup] | None = Field(default=None, min_length=2)
    feed_flash: FeedFlash | None = None

    @property
    def product_targets(self) -> list[Target] | list[ProductGroup]:
        return self.targets if self.product_groups is None else self.product_groups

    @property
    def extended(self) -> bool:
        return self.feeds is not None or self.product_groups is not None

    @model_validator(mode="after")
    def _one_target_each(self) -> "Problem":
        if len(set(self.components)) != len(self.components):
            raise ValueError("a component is listed twice")
        if self.product_groups is not None and self.targets:
            raise ValueError("use targets or product_groups")
        if [c for t in self.product_targets for c in t.members] != self.components:
            raise ValueError("targets must follow the components")
        if self.extended and (self.pressure_selection is not None or self.heat_integration is not None):
            raise ValueError("several feeds and product groups require fixed pressures without heat integration")
        if self.heat_integration is not None and len(self.components) != RIGOROUS_COMPONENTS:
            raise ValueError("heat integration requires a three-component sequence")
        if self.feed_flash is not None and (
            len(self.components) != RIGOROUS_COMPONENTS or self.extended
            or self.pressure_selection is not None or self.heat_integration is not None
            or self.feed.pressure is None or self.pressure != self.feed.pressure.value
        ):
            raise ValueError("feed_flash requires a single ternary feed, singleton products and fixed feed pressure")
        return self


class Column(_Part):
    """One sharp split. The light key is the heaviest component of the distillate, the heavy key the lightest of the bottoms."""

    unit: Id
    distillate: list[Id] = Field(min_length=1)
    bottoms: list[Id] = Field(min_length=1)

    @property
    def keys(self) -> tuple[str, str]:
        return self.distillate[-1], self.bottoms[0]


class Product(_Part):
    """A product stream of a solved candidate against its target."""

    component: Id
    stream: Id
    purity: Figure
    recovery: Figure
    components: list[Id] | None = None
    composition: dict[Id, Figure] | None = None


class Screening(_Part):
    """`kept` covers the inconclusive cases too; the reason says which it is."""

    status: Literal["not_run", "kept", "eliminated"] = "not_run"
    reasons: list[Reason] = Field(default_factory=list)
    figures: list[Figure] = Field(default_factory=list)

    @model_validator(mode="after")
    def _explained(self) -> "Screening":
        if self.status != "not_run" and not self.reasons:
            raise ValueError("a screened candidate needs a reason")
        if self.status == "eliminated" and [r.code for r in self.reasons] != ["clearly_worse"]:
            raise ValueError("the screening eliminates only what is clearly worse, and nothing that is inconclusive")
        return self


class Rigorous(_Part):
    """`not_solved`: left out on purpose (screened out, out of scope, stopped); the reason says why."""

    status: Literal["not_run", "solved", "not_converged", "infeasible", "not_solved"] = "not_run"
    reasons: list[Reason] = Field(default_factory=list)
    figures: list[Figure] = Field(default_factory=list)  # duties, balance errors, stages …
    products: list[Product] = Field(default_factory=list)
    document: dict[str, Any] | None = None  # the flowsheet with rigorous columns that gave these numbers, with its results

    @model_validator(mode="after")
    def _explained(self) -> "Rigorous":
        codes = {r.code for r in self.reasons}
        if self.status != "not_run" and not codes:
            raise ValueError("a rigorous result needs a reason")
        if self.status == "solved" and (self.document is None or not self.products or codes != {"targets_met"}):
            raise ValueError("a solved candidate has its document, its products and targets_met")
        if self.status == "not_converged" and not codes <= {"not_converged", "balance_not_closed"}:
            raise ValueError("a numerical failure is not a specification that cannot be met")
        if self.status == "infeasible" and not codes <= {"purity_not_reached", "recovery_not_reached"}:
            raise ValueError("an infeasible specification names what was not reached")
        return self


class HeatIntegrationResult(_Part):
    """The link study beside the stand-alone rigorous sequence."""

    status: Literal["unresolved", "coupled", "cost_incomplete"]
    donor: Id
    receiver: Id
    issues: list[str] = Field(default_factory=list)
    rigorous: Rigorous | None = None
    figures: list[Figure] = Field(default_factory=list)


class FeedFlashResult(_Part):
    """Phase gate and paired finite-stage comparison for one topology (D985)."""

    status: Literal["offered", "refused", "unresolved", "compared", "cost_incomplete"]
    issues: list[str] = Field(default_factory=list)
    rigorous: Rigorous | None = None
    figures: list[Figure] = Field(default_factory=list)
    utility_verdict: Literal["flash_lower", "baseline_lower", "cannot_be_distinguished"] | None = None


class Cost(_Part):
    """Size and cost on the common `Basis`. `uncertainty` is that of `annual_cost`, in the same unit."""

    status: Literal["not_run", "costed", "incomplete", "not_costed"] = "not_run"
    reasons: list[Reason] = Field(default_factory=list)
    annual_cost: Figure | None = None  # utilities and capital charge per year
    uncertainty: Figure | None = None
    figures: list[Figure] = Field(default_factory=list)  # capital, utilities, diameters …

    @model_validator(mode="after")
    def _explained(self) -> "Cost":
        if self.status == "costed":
            if self.annual_cost is None or self.uncertainty is None:
                raise ValueError("a cost needs its value and its uncertainty")
            if self.annual_cost.unit != self.uncertainty.unit or self.uncertainty.value < 0:
                raise ValueError("the uncertainty is a positive amount in the unit of the cost")
        elif self.annual_cost is not None:
            raise ValueError("only a costed candidate has an annual cost")
        if self.status in ("incomplete", "not_costed") and not self.reasons:
            raise ValueError("a missing cost needs a reason")
        return self


class Verdict(_Part):
    """`accepted`: the best, or not distinguishable from it. `undecided`: the calculations do not allow a judgement."""

    status: Literal["pending", "accepted", "rejected", "undecided"] = "pending"
    reasons: list[Reason] = Field(default_factory=list)

    @model_validator(mode="after")
    def _explained(self) -> "Verdict":
        if self.status != "pending" and not self.reasons:
            raise ValueError("a verdict needs a reason")
        return self


class Candidate(_Part):
    """One sequence. `document` is an ordinary flowsheet with shortcut columns that opens, solves and saves by itself."""

    id: Id
    structure: str  # the splits in the order of the units, e.g. "A/BC, B/C"; A is the lightest component
    columns: list[Column] = Field(min_length=1)
    products: dict[Id, Id]  # component -> its product stream in `document`; the same ids in `rigorous.document`
    document: dict[str, Any]
    validation: Literal["ternary", "not_validated"]
    screening: Screening = Field(default_factory=Screening)
    rigorous: Rigorous = Field(default_factory=Rigorous)
    heat_integration: HeatIntegrationResult | None = None
    feed_flash: FeedFlashResult | None = None
    cost: Cost = Field(default_factory=Cost)
    verdict: Verdict = Field(default_factory=Verdict)

    @model_validator(mode="after")
    def _consistent(self) -> "Candidate":
        Flowsheet.model_validate(self.document)
        if self.rigorous.document is not None:
            Flowsheet.model_validate(self.rigorous.document)
        if self.verdict.status == "rejected" and self.screening.status != "eliminated" and self.rigorous.status in (
                "not_run", "not_converged", "not_solved"):
            raise ValueError("a candidate that was not solved is not rejected for it")
        if self.cost.status == "costed" and self.rigorous.status != "solved":
            raise ValueError("only a rigorously solved candidate has a cost")
        return self


class Basis(_Part):
    """The one economic basis of all candidates, shown with the result."""

    currency: str
    cost_year: int
    cost_index: Figure
    operating_hours: Figure  # per year
    capital_charge: Figure  # share of the capital per year
    utility_prices: list[Figure]


class Search(_Part):
    """What the bounded search used. `stopped`: the best result so far was kept."""

    budget: int = Field(ge=0)  # flowsheet solutions allowed
    used: int = Field(ge=0)
    stopped: Literal["finished", "budget", "user"]


class Comparison(_Part):
    version: Literal["0.1"] = VERSION
    origin: Literal["calculated", "fixture"] = "calculated"
    problem: Problem
    candidates: list[Candidate]
    halted: list[Reason] = Field(default_factory=list)  # azeotropes and second liquids: nothing after them is run
    basis: Basis | None = None
    search: Search | None = None

    @model_validator(mode="after")
    def _consistent(self) -> "Comparison":
        if len({c.id for c in self.candidates}) != len(self.candidates):
            raise ValueError("a candidate id is used twice")
        if self.halted and any(c.screening.status == "eliminated" or (
                c.rigorous.status != "not_run"
                and (c.rigorous.status != "not_solved" or c.rigorous.reasons != self.halted))
                for c in self.candidates):
            raise ValueError("a halted comparison judges no candidate")
        if len(self.problem.components) > 4 and any(
                c.rigorous.status not in ("not_run", "not_solved") for c in self.candidates):
            raise ValueError("rigorous evaluation supports at most four components")
        costed = [c.cost.annual_cost for c in self.candidates if c.cost.annual_cost is not None]
        if costed and self.basis is None:
            raise ValueError("costs need their basis")
        if len({f.unit for f in costed}) > 1:
            raise ValueError("all costs must have the same unit")
        return self

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json", by_alias=True, exclude_none=True)
