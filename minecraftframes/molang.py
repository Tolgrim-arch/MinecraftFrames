"""Molang, the small language with which Minecraft moves its mobs. Enough of it to run the game's own animations. Unknown questions answer 0."""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from functools import cache

TOKEN = re.compile(r"\s*(?:(\d+\.?\d*(?:e[+-]?\d+)?f?|\.\d+f?)|('[^']*')|([A-Za-z_][\w.]*)|(\?\?|&&|\|\||[=!<>]=|->|[-+*/%!<>?:(),;={}\[\]]))")
ALIAS = {"q": "query", "v": "variable", "t": "temp", "c": "context", "m": "math"}


class Env:
    """The state of a mob: `query` as the game answers it, and its variables."""

    def __init__(self, **query) -> None:
        self.query = {k: v for k, v in query.items()}
        self.vars: dict[str, float | str] = {"variable.gliding_speed_value": 1.0, "variable.attack_time": 0.0}
        self.this = 0.0


def _num(x) -> float:
    return x if isinstance(x, (int, float)) else 0.0


def _smooth(kind: str, way: str) -> Callable[[float], float]:
    p = {"quad": 2, "cubic": 3, "quart": 4, "quint": 5}
    if kind in p:
        f = lambda x: x ** p[kind]
    else:
        f = {"sine": lambda x: 1 - math.cos(x * math.pi / 2), "expo": lambda x: 0.0 if x <= 0 else 2 ** (10 * x - 10), "circ": lambda x: 1 - math.sqrt(max(0.0, 1 - x * x)),
             "back": lambda x: 2.70158 * x**3 - 1.70158 * x * x, "elastic": lambda x: x if x in (0, 1) else -(2 ** (10 * x - 10)) * math.sin((x * 10 - 10.75) * math.tau / 3),
             "bounce": lambda x: 1 - _bounce(1 - x)}.get(kind, lambda x: x)
    if way == "in":
        return f
    if way == "out":
        return lambda x: 1 - f(1 - x)
    return lambda x: f(2 * x) / 2 if x < 0.5 else 1 - f(2 - 2 * x) / 2


def _bounce(x: float) -> float:
    for a, b, c in ((1 / 2.75, 0, 0), (2 / 2.75, 1.5 / 2.75, 0.75), (2.5 / 2.75, 2.25 / 2.75, 0.9375)):
        if x < a:
            return 7.5625 * (x - b) ** 2 + c
    return 7.5625 * (x - 2.625 / 2.75) ** 2 + 0.984375


def _wrap(a: float) -> float:
    return (a + 180) % 360 - 180


MATH: dict[str, Callable] = {
    "sin": lambda a: math.sin(math.radians(a)), "cos": lambda a: math.cos(math.radians(a)), "asin": lambda a: math.degrees(math.asin(max(-1, min(1, a)))),
    "acos": lambda a: math.degrees(math.acos(max(-1, min(1, a)))), "atan": lambda a: math.degrees(math.atan(a)), "atan2": lambda a, b: math.degrees(math.atan2(a, b)),
    "abs": abs, "ceil": math.ceil, "floor": math.floor, "round": lambda a: math.floor(a + 0.5), "trunc": math.trunc, "sqrt": lambda a: math.sqrt(max(a, 0)),
    "exp": lambda a: math.exp(min(a, 60)), "ln": lambda a: math.log(a) if a > 0 else 0.0, "pow": lambda a, b: a**b if a > 0 or float(b).is_integer() and not (a == 0 and b < 0) else 0.0,
    "min": min, "max": max, "mod": lambda a, b: math.fmod(a, b) if b else 0.0, "clamp": lambda a, b, c: max(b, min(c, a)), "lerp": lambda a, b, k: a + (b - a) * k,
    "inverse_lerp": lambda a, b, x: (x - a) / (b - a) if b != a else 0.0, "lerprotate": lambda a, b, k: a + _wrap(b - a) * k, "hermite_blend": lambda x: 3 * x * x - 2 * x**3,
    "min_angle": _wrap, "sign": lambda a: (a > 0) - (a < 0), "copy_sign": math.copysign,
    "random": lambda a, b, *_: (a + b) / 2, "random_integer": lambda a, b, *_: round((a + b) / 2), "die_roll": lambda n, a, b: n * (a + b) / 2, "die_roll_integer": lambda n, a, b: round(n * (a + b) / 2),
}


class _Parser:
    def __init__(self, text: str) -> None:
        self.toks, i = [], 0
        text = text.strip()
        while i < len(text):
            m = TOKEN.match(text, i)
            if not m:
                raise ValueError(f"molang: {text[i:i + 20]!r}")
            i = m.end()
            self.toks.append(("n", float(m[1].rstrip("f"))) if m[1] else ("s", m[2][1:-1]) if m[2] else ("i", m[3].lower()) if m[3] else ("o", m[4]))
            while i < len(text) and text[i].isspace():
                i += 1
        self.i = 0

    def peek(self, op: str) -> bool:
        return self.i < len(self.toks) and self.toks[self.i] == ("o", op)

    def take(self, op: str) -> bool:
        if self.peek(op):
            self.i += 1
            return True
        return False

    def block(self, end: str | None = None) -> Callable:
        steps = []
        while self.i < len(self.toks) and not (end and self.peek(end)):
            if self.take(";"):
                continue
            steps.append(self.statement())
        if len(steps) == 1:
            return steps[0]

        def run(e):
            out = 0.0
            for s in steps:
                out = s(e)
            return out

        return run

    def statement(self) -> Callable:
        k = self.toks[self.i]
        if k == ("i", "return"):
            self.i += 1
            return self.ternary()
        if k[0] == "i" and self.i + 1 < len(self.toks) and self.toks[self.i + 1] == ("o", "="):
            self.i += 2
            name, value = _full(k[1]), self.ternary()

            def put(e):
                e.vars[name] = value(e)
                return 0.0

            return put
        return self.ternary()

    def ternary(self) -> Callable:
        a = self.binary(0)
        if self.take("??"):
            b = self.ternary()
            return lambda e: a(e) or b(e)
        if self.take("?"):
            b = self.ternary()
            if self.take(":"):
                c = self.ternary()
                return lambda e: b(e) if a(e) else c(e)
            return lambda e: b(e) if a(e) else 0.0
        return a

    LEVELS = (("||",), ("&&",), ("==", "!="), ("<", "<=", ">", ">="), ("+", "-"), ("*", "/", "%"))

    def binary(self, level: int) -> Callable:
        if level == len(self.LEVELS):
            return self.unary()
        a = self.binary(level + 1)
        while self.i < len(self.toks) and self.toks[self.i][0] == "o" and self.toks[self.i][1] in self.LEVELS[level]:
            op = self.toks[self.i][1]
            self.i += 1
            a = _OPS[op](a, self.binary(level + 1))
        return a

    def unary(self) -> Callable:
        if self.take("-"):
            a = self.unary()
            return lambda e: -_num(a(e))
        if self.take("+"):
            return self.unary()
        if self.take("!"):
            a = self.unary()
            return lambda e: float(not a(e))
        return self.atom()

    def atom(self) -> Callable:
        kind, x = self.toks[self.i]
        self.i += 1
        if kind in "ns":
            return lambda e: x
        if kind == "o":
            if x == "(":
                a = self.block(")")
                self.take(")")
                return a
            if x == "{":
                a = self.block("}")
                self.take("}")
                return a
            raise ValueError(f"molang: unexpected {x!r}")
        name, args = _full(x), None
        if self.take("("):
            args = []
            while not self.take(")"):
                args.append(self.ternary())
                self.take(",")
        if self.take("["):
            self.ternary()
            self.take("]")
        if name == "this":
            return lambda e: e.this
        if name == "math.pi":
            return lambda e: math.pi
        if name in ("true", "false"):
            return lambda e: float(name == "true")
        if name.startswith("math."):
            f = name[5:]
            if m := re.fullmatch(r"ease_(in_out|in|out)_(\w+)", f):
                g = _smooth(m[2], m[1])
                return lambda e: (lambda a, b, k: a + (b - a) * g(max(0.0, min(1.0, k))))(*(_num(z(e)) for z in args))  # noqa: PLC3002
            fn = MATH.get(f)
            if not fn:
                raise ValueError(f"molang: no function {name}")
            return lambda e: float(fn(*(_num(z(e)) for z in args or ())))
        if name.startswith("query."):
            q = name[6:]

            def ask(e):
                v = e.query.get(q, 0.0)
                return v(*(z(e) for z in args or ())) if callable(v) else v

            return ask
        return lambda e: e.vars.get(name, 0.0)


def _full(name: str) -> str:
    head, _, tail = name.partition(".")
    return f"{ALIAS.get(head, head)}.{tail}" if tail else name


def _div(a, b):
    return a / b if b else 0.0


def _op(f):
    return lambda a, b: lambda e: f(_num(a(e)), _num(b(e)))


_OPS = {"||": lambda a, b: lambda e: float(bool(a(e)) or bool(b(e))), "&&": lambda a, b: lambda e: float(bool(a(e)) and bool(b(e))), "==": lambda a, b: lambda e: float(a(e) == b(e)),
        "!=": lambda a, b: lambda e: float(a(e) != b(e)), "<": _op(lambda x, y: float(x < y)), "<=": _op(lambda x, y: float(x <= y)), ">": _op(lambda x, y: float(x > y)),
        ">=": _op(lambda x, y: float(x >= y)), "+": _op(lambda x, y: x + y), "-": _op(lambda x, y: x - y), "*": _op(lambda x, y: x * y), "/": _op(_div), "%": _op(lambda x, y: math.fmod(x, y) if y else 0.0)}


@cache
def compile(text: str) -> Callable:
    return _Parser(text).block()


def value(x, env: Env) -> float:
    """A number, or the result of an expression."""
    if isinstance(x, bool):
        return float(x)
    if isinstance(x, (int, float)):
        return x
    try:
        return _num(compile(str(x))(env))
    except (ValueError, IndexError, TypeError, ZeroDivisionError, OverflowError):
        return 0.0


def run(lines, env: Env) -> None:
    """The scripts of a mob: lines that set variables."""
    if lines:
        try:
            compile("\n".join([lines] if isinstance(lines, str) else lines))(env)
        except (ValueError, IndexError, TypeError, ZeroDivisionError, OverflowError):
            for line in [lines] if isinstance(lines, str) else lines:
                value(line, env)
