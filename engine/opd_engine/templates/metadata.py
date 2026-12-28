"""T1522. References are repository identifiers, never paths to open from user input."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True, str_min_length=1)


class Limits(Strict):
    lower: FiniteFloat
    upper: FiniteFloat
    source: str


class Variable(Strict):
    kind: Literal["stream", "unit"]
    id: str
    field: str
    unit: str
    # null means the saved value only. No implied operating envelope.
    limits: Limits | None

    def value(self, doc: dict) -> float:
        group = "state" if self.kind == "stream" else "specs"
        owner = next((item for item in doc[self.kind+"s"] if item["id"] == self.id), {})
        quantity = owner.get(group, {}).get(self.field)
        if not isinstance(quantity, dict) or quantity.get("unit") != self.unit:
            raise ValueError(f"Unknown or incompatible input {self.id}.{self.field}")
        value = quantity["value"]
        if self.limits and not self.limits.lower <= value <= self.limits.upper:
            raise ValueError("Saved input outside template limits")
        return value


class Evidence(Strict):
    reference: str
    scope: str
    gaps: list[str] = Field(min_length=1)
    replay: str | None


class Template(Strict):
    version: Literal["1"]
    example: str = Field(pattern=r"^[a-z0-9-]+\.opd\.json$")
    category: Literal["petrochemical", "separation", "energy", "hydrogen", "carbon_capture",
                      "chemical", "refrigeration", "water"]
    source: str
    variables: list[Variable] = Field(min_length=1)
    assumptions: list[str] = Field(min_length=1)
    alternatives: list[str]
    validation: Literal["unverified", "reference_cases"]
    cases: list[str]
    evidence: Evidence | None = None

    @model_validator(mode="after")
    def consistent(self):
        if bool(self.cases) != (self.validation == "reference_cases"):
            raise ValueError("Reference status must agree with the linked cases")
        if self.example in self.alternatives or len(set(self.alternatives)) != len(self.alternatives):
            raise ValueError("Alternatives must be distinct other examples")
        if len({(v.kind, v.id, v.field) for v in self.variables}) != len(self.variables):
            raise ValueError("Duplicate design input")
        for variable in self.variables:
            if variable.limits and variable.limits.lower > variable.limits.upper:
                raise ValueError("Reversed limits")
        return self
