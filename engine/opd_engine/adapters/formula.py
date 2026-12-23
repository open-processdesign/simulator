"""Arithmetic formulas for studies (T155): numbers, names, + − * / **, and a few functions.

The text is parsed to a syntax tree and only the node types below are evaluated, so a shared
flowsheet file cannot run code. All arithmetic is in floating point, which also keeps powers cheap."""

from __future__ import annotations

import ast
import math
import operator
from collections.abc import Callable

_BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow}
_FUNCTIONS: dict[str, tuple[Callable[..., float], int | None]] = {
    "exp": (math.exp, 1), "ln": (math.log, 1), "log10": (math.log10, 1), "sqrt": (math.sqrt, 1), "abs": (abs, 1),
    "min": (min, None), "max": (max, None),
}
_MAX_LENGTH = 500


class FormulaError(ValueError):
    pass


def compile_formula(text: str) -> tuple[Callable[[dict[str, float]], float], set[str]]:
    """The formula as a function of its named values, and the names it uses."""
    if len(text) > _MAX_LENGTH:
        raise FormulaError(f"a formula can have at most {_MAX_LENGTH} characters")
    try:
        root = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        raise FormulaError(f"cannot read the formula {text!r}") from exc
    names: set[str] = set()

    def check(node: ast.expr) -> None:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
            check(node.left)
            check(node.right)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            check(node.operand)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCTIONS and not node.keywords:
            count = _FUNCTIONS[node.func.id][1]
            if len(node.args) != count if count else len(node.args) < 2:
                raise FormulaError(f"wrong number of values for {node.func.id}")
            for argument in node.args:
                check(argument)
        else:
            raise FormulaError(f"the formula {text!r} uses something other than numbers, names, + - * / ** and "
                               + ", ".join(_FUNCTIONS))

    check(root)

    def value(node: ast.expr, values: dict[str, float]) -> float:
        if isinstance(node, ast.Constant):
            return float(node.value)  # type: ignore[arg-type]
        if isinstance(node, ast.Name):
            return float(values[node.id])
        if isinstance(node, ast.BinOp):
            return _BINARY[type(node.op)](value(node.left, values), value(node.right, values))
        if isinstance(node, ast.UnaryOp):
            inner = value(node.operand, values)
            return -inner if isinstance(node.op, ast.USub) else inner
        assert isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        return _FUNCTIONS[node.func.id][0](*(value(a, values) for a in node.args))

    def evaluate(values: dict[str, float]) -> float:
        try:
            result = value(root, values)
        except (ArithmeticError, ValueError) as exc:
            raise FormulaError(f"the formula {text!r} has no value here: {exc}") from exc
        if isinstance(result, complex) or not math.isfinite(result):
            raise FormulaError(f"the formula {text!r} has no value here")
        return result

    return evaluate, names
