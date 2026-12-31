"""Compare one numeric example with a restricted Python return expression."""
import ast
from decimal import Decimal, DecimalException, localcontext, Context, Inexact
import operator
import re

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul}
EXAMPLE = re.compile(
    r"(?:Call\s+|Input:\s*)?([a-zA-Z_]\w*\([^()\n]{0,160}\))"
    r"(?:,?\s+(?:and\s+)?expect(?:ed(?: result)?)?:?\s+|\s*==\s*)"
    r"(Decimal\([^()\n]{1,60}\)|[+-]?\d+(?:\.\d+)?)\.?", re.I
)


def require(ok):
    if not ok:
        raise ValueError("Unsupported expression")


def literal(node):
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        value = literal(node.operand)
        require(type(value) is int)
        return -value
    require(isinstance(node, ast.Constant) and type(node.value) in (str, int))
    require(re.fullmatch(r"[+-]?\d{1,18}(?:\.\d{1,12})?", str(node.value)))
    return node.value


def arithmetic(node, env):
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Call):
        require(isinstance(node.func, ast.Name) and node.func.id in ("Decimal", "int"))
        require(len(node.args) == 1 and not node.keywords)
        arg = node.args[0]
        # Only allow str directly inside Decimal, on a parameter or numeric literal.
        if (node.func.id == "Decimal" and isinstance(arg, ast.Call)
                and isinstance(arg.func, ast.Name) and arg.func.id == "str"):
            require(len(arg.args) == 1 and not arg.keywords)
            inner = arg.args[0]
            value = env[inner.id] if isinstance(inner, ast.Name) else literal(inner)
            require(type(value) in (int, str))
            return Decimal(str(value))
        value = arithmetic(arg, env)
        return Decimal(value) if node.func.id == "Decimal" else int(value)
    if isinstance(node, ast.BinOp):
        op = OPS[type(node.op)]
        a, b = arithmetic(node.left, env), arithmetic(node.right, env)
        require(type(a) in (int, Decimal) and type(b) in (int, Decimal))
        return op(a, b)
    return literal(node)


def compare(patch, check, *, explore=False):
    unknown = {"status": "unchecked"}
    if len(patch) > 1600 or len(check) > 300 or not patch.isascii():
        return unknown
    match = EXAMPLE.fullmatch(check.strip())
    if not match:
        return unknown
    try:
        tree = ast.parse(patch)
        require(sum(1 for _ in ast.walk(tree)) <= 80)
        body = tree.body[:]
        has_decimal = bool(body and ast.unparse(body[0]) == "from decimal import Decimal")
        if has_decimal:
            body.pop(0)
        require(len(body) in (1, 2) and isinstance(body[0], ast.FunctionDef))
        fn = body[0]
        require(not fn.decorator_list and not fn.returns and not getattr(fn, "type_params", []))
        require(len(fn.body) == 1 and isinstance(fn.body[0], ast.Return))
        args = fn.args
        require(not any([args.posonlyargs, args.kwonlyargs, args.vararg, args.kwarg, args.defaults]))
        names = [a.arg for a in args.args if not a.annotation]
        require(len(names) == len(args.args) == len(set(names)))
        require(not (set(names + [fn.name]) & {"Decimal", "int", "print", "str"}))
        if len(body) == 2:
            # Allow a separate printed demonstration, never execute it.
            require(isinstance(body[1], ast.Expr))
            demo = body[1].value
            require(isinstance(demo, ast.Call) and ast.unparse(demo.func) == "print")
            require(len(demo.args) == 1 and not demo.keywords)
            call = demo.args[0]
            require(isinstance(call, ast.Call) and ast.unparse(call.func) == fn.name)
            require(not call.keywords and len(call.args) == len(names))
            for arg in call.args:
                literal(arg)
        require(has_decimal or not any(isinstance(n, ast.Name) and n.id == "Decimal"
                                       for n in ast.walk(fn)))
        invocation = ast.parse(match[1], mode="eval").body
        require(isinstance(invocation, ast.Call) and not invocation.keywords)
        require(ast.unparse(invocation.func) == fn.name)
        env = dict(zip(names, map(literal, invocation.args), strict=True))
        with localcontext(Context(prec=28)) as ctx:
            ctx.traps[Inexact] = True
            actual = arithmetic(fn.body[0].value, env)
            require(type(actual) in (int, Decimal))
            expected = match[2]
            if expected.startswith("Decimal("):
                arg = ast.parse(expected, mode="eval").body
                require(isinstance(arg, ast.Call) and len(arg.args) == 1 and not arg.keywords)
                expected = literal(arg.args[0])
            expected = Decimal(expected)
            result = dict(status="match" if actual == expected else "mismatch",
                        actual=str(actual), expected=str(expected))
            if explore:
                result["cases"] = probes(fn, env)
                if actual != expected:
                    result["suggestion"] = assertion(fn.name, env, actual)
            return result
    except (SyntaxError, ValueError, TypeError, KeyError, DecimalException, RecursionError, OverflowError):
        return unknown


def invocation(name, env):
    return name + "(" + ", ".join(map(repr, env.values())) + ")"


def assertion(name, env, actual):
    return f"assert {invocation(name, env)} == {actual!r}"


def probes(fn, original):
    """Change one input at a time, keeping string inputs as strings."""
    cases = []
    for key, initial in original.items():
        if len(cases) >= 12:
            break
        values = [("Zero", 0), ("One", 1), ("Negative", -1)]
        if type(initial) is str:
            values = [(label, str(n)) for label, n in values]
            values += [("Fraction", "0.01"), ("Blank", "")]
        for label, value in values:
            if initial == value or len(cases) >= 12:
                continue
            env = {**original, key: value}
            case = dict(label=f"{label} · {key}", call=invocation(fn.name, env))
            try:
                with localcontext():
                    actual = arithmetic(fn.body[0].value, env)
                case.update(kind="value", output=str(actual))
            except (ValueError, DecimalException, OverflowError, TypeError) as exc:
                case.update(kind="limit" if isinstance(exc, Inexact) else "exception",
                            output=type(exc).__name__)
            cases.append(case)
    return cases
