"""Forward automatic differentiation with sparse gradients, and derivative checks (T288).

`jacobian(f, x)` evaluates a function written with ordinary arithmetic and the functions of this
module (`exp`, `log`, `sqrt`, `sin`, `cos`, `tanh`) once and returns its values and its exact
Jacobian. Each number carries its gradient as {variable: derivative}, so a row costs as much as the
variables it depends on, whatever their total number (Griewank and Walther, *Evaluating
Derivatives*, 2nd ed., SIAM, 2008, ch. 3 and 7).

`check(f, x)` compares any Jacobian with central differences at two steps combined by Richardson
extrapolation, D = (4 D(h/2) − D(h))/3, and names the entries that differ. A kink (`abs`, `max`)
or a branch at the point shows as a difference.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import Any


class Dual:
    """A value with its derivatives with respect to the variables it depends on."""

    __slots__ = ("grad", "value")
    __array_priority__ = 1000  # numpy scalars leave the arithmetic to this class

    def __init__(self, value: float, grad: dict[int, float] | None = None) -> None:
        self.value = float(value)
        self.grad = grad or {}

    def _chain(self, value: float, slope: float) -> Dual:
        return Dual(value, {k: slope * d for k, d in self.grad.items()})

    def _combine(self, other: Dual, value: float, a: float, b: float) -> Dual:
        grad = {k: a * d for k, d in self.grad.items()}
        for k, d in other.grad.items():
            grad[k] = grad.get(k, 0.0) + b * d
        return Dual(value, grad)

    def __add__(self, other: Any) -> Dual:
        if isinstance(other, Dual):
            return self._combine(other, self.value + other.value, 1.0, 1.0)
        return Dual(self.value + other, self.grad)

    __radd__ = __add__

    def __neg__(self) -> Dual:
        return self._chain(-self.value, -1.0)

    def __pos__(self) -> Dual:
        return self

    def __sub__(self, other: Any) -> Dual:
        if isinstance(other, Dual):
            return self._combine(other, self.value - other.value, 1.0, -1.0)
        return Dual(self.value - other, self.grad)

    def __rsub__(self, other: float) -> Dual:
        return self._chain(other - self.value, -1.0)

    def __mul__(self, other: Any) -> Dual:
        if isinstance(other, Dual):
            return self._combine(other, self.value * other.value, other.value, self.value)
        return self._chain(self.value * other, float(other))

    __rmul__ = __mul__

    def __truediv__(self, other: Any) -> Dual:
        if isinstance(other, Dual):
            q = self.value / other.value
            return self._combine(other, q, 1.0 / other.value, -q / other.value)
        return self._chain(self.value / other, 1.0 / other)

    def __rtruediv__(self, other: float) -> Dual:
        q = other / self.value
        return self._chain(q, -q / self.value)

    def __pow__(self, other: Any) -> Dual:
        if isinstance(other, Dual):
            value = self.value**other.value
            return self._combine(other, value, other.value * self.value ** (other.value - 1), value * math.log(self.value) if value else 0.0)
        if other == 0:
            return Dual(1.0)
        return self._chain(self.value**other, other * self.value ** (other - 1))

    def __rpow__(self, base: float) -> Dual:
        value = base**self.value
        return self._chain(value, value * math.log(base))

    def __abs__(self) -> Dual:
        return self if self.value >= 0 else -self

    def __float__(self) -> float:
        raise TypeError("a Dual has no float value without losing its derivative; use .value")

    # Comparisons choose branches by value.
    def __lt__(self, other: Any) -> bool:
        return self.value < _value(other)

    def __le__(self, other: Any) -> bool:
        return self.value <= _value(other)

    def __gt__(self, other: Any) -> bool:
        return self.value > _value(other)

    def __ge__(self, other: Any) -> bool:
        return self.value >= _value(other)

    def __repr__(self) -> str:
        return f"Dual({self.value!r}, {self.grad!r})"


def _value(x: Any) -> float:
    return x.value if isinstance(x, Dual) else x


def _function(name: str, slope: Callable[[float, float], float]) -> Callable[[Any], Any]:
    plain = getattr(math, name)

    def apply(x: Any) -> Any:
        if isinstance(x, Dual):
            value = plain(x.value)
            return x._chain(value, slope(x.value, value))
        return plain(x)

    apply.__name__ = name
    apply.__doc__ = f"{name} of a number or a `Dual`."
    return apply


exp = _function("exp", lambda x, y: y)
log = _function("log", lambda x, y: 1.0 / x)
sqrt = _function("sqrt", lambda x, y: 0.5 / y)
sin = _function("sin", lambda x, y: math.cos(x))
cos = _function("cos", lambda x, y: -math.sin(x))
tanh = _function("tanh", lambda x, y: 1.0 - y * y)


def jacobian(f: Callable[[list[Any]], Sequence[Any]], x: Sequence[float]) -> tuple[list[float], Any]:
    """Values of f at x and its Jacobian as a scipy CSR matrix."""
    from scipy.sparse import csr_matrix

    out = f([Dual(v, {k: 1.0}) for k, v in enumerate(x)])
    rows, columns, data = [], [], []
    for i, y in enumerate(out):
        for k, d in (y.grad if isinstance(y, Dual) else {}).items():
            rows.append(i)
            columns.append(k)
            data.append(d)
    return [_value(y) for y in out], csr_matrix((data, (rows, columns)), shape=(len(out), len(x)))


def numerical_jacobian(f: Callable[[list[float]], Sequence[float]], x: Sequence[float], scale: Sequence[float] | None = None,
                       step: float = 1e-3) -> Any:
    """Central differences with one Richardson extrapolation (dense)."""
    import numpy as np

    x = [float(v) for v in x]
    columns = []
    for k, v in enumerate(x):
        h = step * (scale[k] if scale is not None else max(abs(v), 1.0))

        def difference(h: float) -> Any:
            up, down = (np.asarray(f([*x[:k], v + s * h, *x[k + 1:]]), dtype=float) for s in (1, -1))
            return (up - down) / (2 * h)

        columns.append((4 * difference(h / 2) - difference(h)) / 3)
    return np.array(columns).T if columns else np.zeros((0, 0))


def check(f: Callable[[list[float]], Sequence[float]], x: Sequence[float], analytic: Any = None, scale: Sequence[float] | None = None,
          tolerance: float = 1e-6, step: float = 1e-3) -> dict[str, Any]:
    """Compares `analytic` (default: `jacobian(f, x)`) with differences.

    Every row is scaled by its largest scaled entry, so `error` is the share of the row that is wrong.
    """
    import numpy as np

    exact = jacobian(f, x)[1] if analytic is None else analytic
    exact = np.asarray(exact.todense() if hasattr(exact, "todense") else exact, dtype=float)
    size = np.asarray(scale if scale is not None else [max(abs(float(v)), 1.0) for v in x], dtype=float)
    found = numerical_jacobian(f, x, scale, step)
    a, b = exact * size, found * size
    rows = np.maximum(np.max(np.maximum(np.abs(a), np.abs(b)), axis=1, initial=0.0), 1e-300)[:, None]
    error = np.abs(a - b) / rows
    wrong = [{"row": int(i), "column": int(j), "exact": float(exact[i, j]), "numerical": float(found[i, j]), "error": float(error[i, j])}
             for i, j in zip(*np.nonzero(error > tolerance))]
    return {"ok": not wrong, "error": float(error.max(initial=0.0)), "wrong": sorted(wrong, key=lambda w: -w["error"])}
