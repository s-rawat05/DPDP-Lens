"""Tests for the safe three-valued rule expression evaluator (app.rules.expr)."""

from __future__ import annotations

import builtins
import copy
import pickle

import pytest

from app.rules.expr import (
    MAX_EXPR_LENGTH,
    UNKNOWN,
    ExprError,
    evaluate,
    parse,
    referenced_names,
    unknown_names,
    validate_names,
)

T, F, U = True, False, UNKNOWN
VALS = {"t": T, "f": F, "u": U}


def ctx(**form: object) -> dict[str, object]:
    return {"form": dict(form), "signals": {}, "context": {}, "org": {"type": "other"}, "scan": {}, "field": {}}


def tri(*names: str) -> dict[str, object]:
    return ctx(**{n: VALS[n] for n in names})


# ---------------------------------------------------------------- Kleene logic


@pytest.mark.parametrize(
    ("a", "b", "and_", "or_"),
    [
        ("t", "t", T, T), ("t", "f", F, T), ("t", "u", U, T),
        ("f", "t", F, T), ("f", "f", F, F), ("f", "u", F, U),
        ("u", "t", U, T), ("u", "f", F, U), ("u", "u", U, U),
    ],
)
def test_kleene_and_or_truth_tables(a: str, b: str, and_: object, or_: object) -> None:
    c = tri("t", "f", "u")
    assert evaluate(f"form.{a} and form.{b}", c) is and_
    assert evaluate(f"form.{a} or form.{b}", c) is or_


@pytest.mark.parametrize(("a", "expected"), [("t", F), ("f", T), ("u", U)])
def test_kleene_not(a: str, expected: object) -> None:
    assert evaluate(f"not form.{a}", tri("t", "f", "u")) is expected


def test_multi_operand_bool_ops() -> None:
    c = tri("t", "f", "u")
    assert evaluate("form.t and form.u and form.f", c) is F  # False dominates and
    assert evaluate("form.f or form.u or form.t", c) is T  # True dominates or
    assert evaluate("form.t and form.t and form.u", c) is U
    assert evaluate("form.f or form.f or form.u", c) is U
    assert evaluate("not (form.u and form.f)", c) is T


def test_literal_names_and_constants() -> None:
    c = ctx()
    assert evaluate("true", c) is T and evaluate("false", c) is F
    assert evaluate("True", c) is T and evaluate("not False", c) is T
    assert evaluate("null", c) is U  # None is treated as "unknown"
    assert evaluate("true == true", c) is T


# ---------------------------------------------------------------- comparisons


def test_comparisons_with_unknown_are_unknown() -> None:
    c = {"context": {}, "form": {"n": 3, "s": "paper"}}
    for expr in [
        "context.x == true", "context.x != true", "context.x == 'a'", "context.x in ['a', 'b']",
        "context.x not in ['a']", "context.x < 3", "form.n >= context.x", "'a' in context.x",
    ]:
        assert evaluate(expr, c) is U, expr


def test_not_equal_true_on_unknown_stays_unknown() -> None:
    assert evaluate("context.responses_digitised != true", {"context": {}}) is U
    assert evaluate("context.responses_digitised != true", {"context": {"responses_digitised": False}}) is T
    assert evaluate("context.responses_digitised != true", {"context": {"responses_digitised": True}}) is F


def test_equality_membership_and_ordering() -> None:
    c = {"field": {"necessity": "needed", "n": 2, "flag": True}, "org": {"type": "startup"}}
    assert evaluate("field.necessity == 'needed'", c) is T
    assert evaluate("field.necessity != 'needed'", c) is F
    assert evaluate("org.type in ['clinic', 'startup']", c) is T
    assert evaluate("org.type not in ('clinic', 'startup')", c) is F
    assert evaluate("'need' in field.necessity", c) is T  # substring on text
    assert evaluate("field.n < 3 and field.n <= 2 and field.n > 1 and field.n >= 2", c) is T
    assert evaluate("1 < field.n < 3", c) is T  # chained
    assert evaluate("1 < field.n < 2", c) is F
    assert evaluate("'a' < 'b'", c) is T


def test_bool_and_int_are_not_equal() -> None:
    c = {"field": {"flag": True, "one": 1}}
    assert evaluate("field.flag == 1", c) is F
    assert evaluate("field.one == true", c) is F
    assert evaluate("field.flag in [1, 2]", c) is F
    assert evaluate("field.flag in [true]", c) is T


def test_ordering_type_mismatch_raises() -> None:
    with pytest.raises(ExprError):
        evaluate("form.s < 3", {"form": {"s": "x"}})
    with pytest.raises(ExprError):
        evaluate("form.b < 3", {"form": {"b": True}})
    with pytest.raises(ExprError):
        evaluate("form.n in form.n", {"form": {"n": 3}})


# ---------------------------------------------------------------- name resolution


def test_signals_strings_and_missing_names() -> None:
    c = {"signals": {"a": "true", "b": "false", "c": "unclear", "d": True}, "context": {"x": None}}
    assert evaluate("signals.a", c) is T
    assert evaluate("signals.b", c) is F
    assert evaluate("signals.c", c) is U
    assert evaluate("not signals.c", c) is U
    assert evaluate("signals.d", c) is T
    assert evaluate("signals.missing", c) is U
    assert evaluate("context.x", c) is U  # unanswered (None) context answer
    assert evaluate("context.missing", c) is U
    assert evaluate("form.anything", {}) is U  # missing root


def test_non_boolean_result_raises() -> None:
    with pytest.raises(ExprError):
        evaluate("form.source_type", {"form": {"source_type": "paper"}})
    with pytest.raises(ExprError):
        evaluate("form.a and form.s", {"form": {"a": True, "s": "x"}})


def test_attributes_are_not_read_from_objects() -> None:
    class Obj:
        secret = True

    with pytest.raises(ExprError):
        evaluate("form.obj.secret", {"form": {"obj": Obj()}})


def test_never_calls_builtin_eval(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_a: object, **_k: object) -> None:
        raise AssertionError("eval/exec/compile must not be used")

    parse.cache_clear()
    monkeypatch.setattr(builtins, "eval", boom)
    monkeypatch.setattr(builtins, "exec", boom)
    assert evaluate("form.a and not form.b", {"form": {"a": True, "b": False}}) is T


# ---------------------------------------------------------------- rejection


@pytest.mark.parametrize(
    "expr",
    [
        "__import__('os').system('echo hi')",
        "__import__",
        "form.__class__",
        "form.__class__.__mro__",
        "form.__dict__",
        "field._private",
        "_x",
        "open('/etc/passwd')",
        "form.has_personal_data()",
        "len(form)",
        "().__class__.__bases__",
        "(1).real",
        "'x'.upper",
        "form['has_personal_data']",
        "signals[0]",
        "lambda: 1",
        "[x for x in form]",
        "{x for x in form}",
        "{x: 1 for x in form}",
        "(x for x in form)",
        "1 + 1",
        "-1",
        "~1",
        "form.a if form.b else form.c",
        "(y := 1)",
        "f'{form}'",
        "form.a is None",
        "form.a is not None",
        "{1, 2}",
        "{'a': 1}",
        "b'bytes'",
        "1.5",
        "...",
        "[form.a]",
        "[[1]]",
        "x",
        "form",
        "unknown_root.attr",
        "form.a.b.c",
        "*form",
        "await form",
        "yield 1",
        "import os",
        "form.a; form.b",
        "form.a = 1",
        "",
        "   ",
        "form.a and",
        "'" + "a" * 300 + "'",
        "form.x in [" + ", ".join(["1"] * 60) + "]",
    ],
)
def test_rejects_disallowed_expressions(expr: str) -> None:
    with pytest.raises(ExprError):
        parse(expr)
    with pytest.raises(ExprError):
        evaluate(expr, ctx(a=True, b=True, c=True))


def test_rejects_non_string() -> None:
    with pytest.raises(ExprError):
        parse(123)  # type: ignore[arg-type]


def test_rejects_very_long_expressions() -> None:
    long_expr = " and ".join(["form.a"] * 400)
    assert len(long_expr) > MAX_EXPR_LENGTH
    with pytest.raises(ExprError, match="too long"):
        parse(long_expr)


def test_rejects_too_many_nodes_within_length_limit() -> None:
    expr = " or ".join(["true"] * 210)
    assert len(expr) < MAX_EXPR_LENGTH * 2
    with pytest.raises(ExprError):
        parse(expr)


def test_rejects_deep_nesting() -> None:
    with pytest.raises(ExprError):
        parse("not " * 60 + "true")
    with pytest.raises(ExprError):
        parse("not (" * 40 + "true" + ")" * 40)
    with pytest.raises(ExprError):  # beyond Python's own parser limit -> ExprError, not SyntaxError
        parse("(" * 300 + "true" + ")" * 300)
    assert parse("((((true))))")  # redundant parentheses create no nodes and are harmless


# ---------------------------------------------------------------- helpers + sentinel


def test_referenced_validate_and_unknown_names() -> None:
    expr = "form.a and (signals.s or context.q != true) and field.final_necessity == 'needed'"
    assert referenced_names(expr) == {"form.a", "signals.s", "context.q", "field.final_necessity"}
    assert validate_names(expr, {"form.a", "signals.s"}) == ["context.q", "field.final_necessity"]
    assert validate_names("true", set()) == []
    c = {"form": {"a": True}, "signals": {"s": "unclear"}, "context": {}, "field": {"final_necessity": "needed"}}
    assert unknown_names(expr, c) == ["context.q", "signals.s"]


def test_unknown_sentinel_behaviour() -> None:
    assert repr(UNKNOWN) == "UNKNOWN"
    assert copy.copy(UNKNOWN) is UNKNOWN and copy.deepcopy(UNKNOWN) is UNKNOWN
    assert pickle.loads(pickle.dumps(UNKNOWN)) is UNKNOWN  # noqa: S301 - our own object
    assert type(UNKNOWN)() is UNKNOWN
    with pytest.raises(TypeError):
        bool(UNKNOWN)
