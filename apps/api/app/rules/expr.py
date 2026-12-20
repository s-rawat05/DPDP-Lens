"""Safe three-valued (Kleene) expression evaluator for rule conditions.

Rule files contain small boolean expressions (``applies_if`` / ``check``) such as
``form.has_personal_data and not signals.contact_person``. They are evaluated here with a
strict AST whitelist - never with ``eval()`` - and with three-valued logic:

* ``UNKNOWN`` stands for "we do not know yet" (an "unclear" signal, an unanswered context
  question, a conditional necessity waiting for the user's answer).
* ``not UNKNOWN`` is ``UNKNOWN``; ``and`` / ``or`` follow Kleene's strong logic;
  any comparison involving ``UNKNOWN`` is ``UNKNOWN`` (so ``x != true`` stays ``UNKNOWN``).

Allowed syntax: ``and`` / ``or`` / ``not``; comparisons ``== != in not in < <= > >=``;
attribute chains rooted at ``form``, ``signals``, ``context``, ``org``, ``scan``, ``field``;
constants (str, int, bool, None and the lowercase literals ``true`` / ``false`` / ``null``);
lists or tuples of constants. Everything else (calls, subscripts, lambdas, comprehensions,
dunder or private names, arithmetic) is rejected when the expression is parsed.
"""

from __future__ import annotations

import ast
from collections.abc import Iterable, Mapping
from functools import lru_cache
from typing import Any, Final

MAX_EXPR_LENGTH: Final = 1000
MAX_NODES: Final = 200
MAX_DEPTH: Final = 24
MAX_CHAIN: Final = 3  # root + up to 2 attributes, e.g. form.has_personal_data
MAX_STR_CONST: Final = 200
MAX_LIST_ITEMS: Final = 50

ROOTS: Final = frozenset({"form", "signals", "context", "org", "scan", "field"})
LITERAL_NAMES: Final[dict[str, bool | None]] = {"true": True, "false": False, "null": None}

_CMP_OPS: Final = (ast.Eq, ast.NotEq, ast.In, ast.NotIn, ast.Lt, ast.LtE, ast.Gt, ast.GtE)
_SIGNAL_STRINGS: Final[dict[str, bool | None]] = {"true": True, "false": False, "unclear": None}


class ExprError(ValueError):
    """Raised for an expression that is not allowed or cannot be evaluated."""


class _Unknown:
    """Singleton for the third truth value. It has no Python truth value on purpose."""

    _instance: _Unknown | None = None

    def __new__(cls) -> _Unknown:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "UNKNOWN"

    def __bool__(self) -> bool:
        raise TypeError("UNKNOWN has no truth value; compare with `is UNKNOWN`")

    def __copy__(self) -> _Unknown:
        return self

    def __deepcopy__(self, memo: dict[int, Any]) -> _Unknown:
        return self

    def __reduce__(self) -> str:
        return "UNKNOWN"


UNKNOWN: Final = _Unknown()
Unknown = _Unknown
Tri = bool | _Unknown


# ---------------------------------------------------------------- parsing / validation


def _const_ok(value: object) -> bool:
    if value is None or isinstance(value, bool | int):
        return True
    return isinstance(value, str) and len(value) <= MAX_STR_CONST


def _attr_chain(node: ast.Attribute) -> list[str]:
    parts: list[str] = []
    cur: ast.expr = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if not isinstance(cur, ast.Name):
        raise ExprError("Only plain names like form.has_personal_data are allowed.")
    parts.append(cur.id)
    parts.reverse()
    return parts


def _validate(node: ast.AST, depth: int, counter: list[int]) -> None:
    counter[0] += 1
    if counter[0] > MAX_NODES:
        raise ExprError("Expression is too complex.")
    if depth > MAX_DEPTH:
        raise ExprError("Expression is nested too deeply.")
    nxt = depth + 1
    if isinstance(node, ast.BoolOp):
        if not isinstance(node.op, ast.And | ast.Or):
            raise ExprError("Only 'and' / 'or' are allowed.")
        for v in node.values:
            _validate(v, nxt, counter)
    elif isinstance(node, ast.UnaryOp):
        if not isinstance(node.op, ast.Not):
            raise ExprError("Only the 'not' operator is allowed.")
        _validate(node.operand, nxt, counter)
    elif isinstance(node, ast.Compare):
        if not all(isinstance(op, _CMP_OPS) for op in node.ops):
            raise ExprError("Comparison operator not allowed.")
        _validate(node.left, nxt, counter)
        for c in node.comparators:
            _validate(c, nxt, counter)
    elif isinstance(node, ast.Name):
        if node.id not in LITERAL_NAMES:
            raise ExprError(f"Unknown name '{node.id[:40]}'.")
    elif isinstance(node, ast.Attribute):
        chain = _attr_chain(node)
        if chain[0] not in ROOTS:
            raise ExprError(f"Unknown root '{chain[0][:40]}'.")
        if len(chain) > MAX_CHAIN:
            raise ExprError("Attribute chain is too long.")
        if any(p.startswith("_") for p in chain):
            raise ExprError("Private or dunder names are not allowed.")
        counter[0] += len(chain)
    elif isinstance(node, ast.Constant):
        if not _const_ok(node.value):
            raise ExprError("Only str, int, bool and None constants are allowed.")
    elif isinstance(node, ast.List | ast.Tuple):
        if len(node.elts) > MAX_LIST_ITEMS:
            raise ExprError("List is too long.")
        for e in node.elts:
            literal_name = isinstance(e, ast.Name) and e.id in LITERAL_NAMES
            if not (literal_name or (isinstance(e, ast.Constant) and _const_ok(e.value))):
                raise ExprError("Lists may only contain constants.")
            counter[0] += 1
    else:
        raise ExprError(f"'{type(node).__name__}' is not allowed in rule expressions.")


@lru_cache(maxsize=1024)
def parse(expr: str) -> ast.Expression:
    """Parse and validate an expression. Raises ExprError when it is not allowed."""
    if not isinstance(expr, str):
        raise ExprError("Expression must be a string.")
    text = expr.strip()
    if not text:
        raise ExprError("Expression is empty.")
    if len(text) > MAX_EXPR_LENGTH:
        raise ExprError("Expression is too long.")
    try:
        tree = ast.parse(text, mode="eval")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        raise ExprError("Expression is not valid syntax.") from exc
    _validate(tree.body, 0, [0])
    return tree


def referenced_names(expr: str) -> set[str]:
    """Dotted names used by an expression, e.g. {"form.has_personal_data", "signals.contact_person"}."""
    names: set[str] = set()
    stack: list[ast.AST] = [parse(expr).body]
    while stack:
        node = stack.pop()
        if isinstance(node, ast.Attribute):
            names.add(".".join(_attr_chain(node)))  # do not descend: inner nodes are the same chain
            continue
        stack.extend(ast.iter_child_nodes(node))
    return names


def validate_names(expr: str, allowed: Iterable[str]) -> list[str]:
    """Return the names in `expr` that are not in `allowed` (empty list = all known)."""
    allowed_set = set(allowed)
    return sorted(n for n in referenced_names(expr) if n not in allowed_set)


# ---------------------------------------------------------------- evaluation


def _tri(value: object) -> Tri:
    if value is UNKNOWN or value is None:
        return UNKNOWN
    if isinstance(value, bool):
        return value
    raise ExprError("Expected a true/false value.")


def _resolve(chain: list[str], ctx: Mapping[str, Any]) -> Any:
    root = chain[0]
    cur: Any = ctx.get(root, UNKNOWN)
    for part in chain[1:]:
        if cur is UNKNOWN or cur is None:
            return UNKNOWN
        if not isinstance(cur, Mapping):
            raise ExprError(f"Cannot read '{part}' here.")
        cur = cur.get(part, UNKNOWN)
    if cur is None:
        return UNKNOWN
    if root == "signals" and isinstance(cur, str):
        mapped = _SIGNAL_STRINGS.get(cur.lower(), cur)
        return UNKNOWN if mapped is None else mapped
    return cur


def _strict_eq(a: object, b: object) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    return a == b


def _compare(op: ast.cmpop, left: Any, right: Any) -> Tri:
    if left is UNKNOWN or right is UNKNOWN:
        return UNKNOWN
    if isinstance(op, ast.Eq | ast.NotEq):
        eq = _strict_eq(left, right)
        return eq if isinstance(op, ast.Eq) else not eq
    if isinstance(op, ast.In | ast.NotIn):
        if isinstance(right, str):
            if not isinstance(left, str):
                raise ExprError("'in' on text needs text on the left.")
            found = left in right
        elif isinstance(right, list | tuple | set | frozenset):
            found = any(_strict_eq(left, item) for item in right)
        else:
            raise ExprError("'in' needs a list on the right.")
        return found if isinstance(op, ast.In) else not found
    numeric = all(isinstance(v, int) and not isinstance(v, bool) for v in (left, right))
    if not (numeric or (isinstance(left, str) and isinstance(right, str))):
        raise ExprError("Ordering comparisons need two numbers or two texts.")
    if isinstance(op, ast.Lt):
        return bool(left < right)
    if isinstance(op, ast.LtE):
        return bool(left <= right)
    if isinstance(op, ast.Gt):
        return bool(left > right)
    return bool(left >= right)


def _eval(node: ast.AST, ctx: Mapping[str, Any]) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return LITERAL_NAMES[node.id]
    if isinstance(node, ast.Attribute):
        return _resolve(_attr_chain(node), ctx)
    if isinstance(node, ast.List | ast.Tuple):
        return [_eval(e, ctx) for e in node.elts]
    if isinstance(node, ast.UnaryOp):  # only `not`
        v = _tri(_eval(node.operand, ctx))
        return UNKNOWN if v is UNKNOWN else not v
    if isinstance(node, ast.BoolOp):
        is_and = isinstance(node.op, ast.And)
        result: Tri = is_and  # identity: True for and, False for or
        for sub in node.values:
            v = _tri(_eval(sub, ctx))
            if v is UNKNOWN:
                result = UNKNOWN
            elif v is (not is_and):  # False dominates `and`, True dominates `or`
                return v
        return result
    if isinstance(node, ast.Compare):
        result_c: Tri = True
        left = _eval(node.left, ctx)
        for op, comp in zip(node.ops, node.comparators, strict=True):
            right = _eval(comp, ctx)
            r = _compare(op, left, right)
            if r is False:
                return False
            if r is UNKNOWN:
                result_c = UNKNOWN
            left = right
        return result_c
    raise ExprError(f"'{type(node).__name__}' is not allowed in rule expressions.")


def evaluate(expr: str, ctx: Mapping[str, Any]) -> Tri:
    """Evaluate a rule expression to True, False or UNKNOWN."""
    tree = parse(expr)
    return _tri(_eval(tree.body, ctx))


def unknown_names(expr: str, ctx: Mapping[str, Any]) -> list[str]:
    """Names in `expr` whose value is UNKNOWN in `ctx` (used to build the open questions)."""
    out = []
    for name in sorted(referenced_names(expr)):
        if _resolve(name.split("."), ctx) is UNKNOWN:
            out.append(name)
    return out
