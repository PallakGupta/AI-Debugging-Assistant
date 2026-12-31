"""Bounded line comparison and conservative Python review. Never run snippets."""
import ast
from difflib import SequenceMatcher

LIMIT = 40000
MAX_LINES = 500


def lines(text):
    if len(text) > LIMIT:
        raise ValueError("Compare snippets of up to 40,000 characters each.")
    result = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if result[-1] == "":
        result.pop()
    if len(result) > MAX_LINES:
        raise ValueError("Compare up to 500 lines per snippet.")
    return result


def parse(source):
    # Bound expression complexity before calling the Python parser.
    if len(source) > 16000 or sum(source.count(c) for c in "+-*/~^|&%@.()[]{}") > 650:
        return None
    try:
        return ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        return None


def review_python(old, new, risks):
    before, after = parse(old), parse(new)
    if after is None:
        risks.append("Python structure unavailable. Check snippet size, indentation and syntax.")
        return {}
    if before is None:
        risks.append("The original could not be parsed. Function changes are unchecked.")
    else:
        def signatures(tree):
            return {n.name: (type(n), ast.dump(n.args)) for n in tree.body
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        previous, proposed = signatures(before), signatures(after)
        for name, signature in previous.items():
            if name not in proposed:
                risks.append(f"{name} is missing from the proposal. Check callers or merge only the relevant lines.")
            elif signature != proposed[name]:
                risks.append(f"The signature of {name} changed. Check existing calls and defaults.")
        for kind, note in (
            (ast.Return, "Fewer return statements. Check every path for unexpected None values."),
            (ast.Raise, "Fewer explicit raises. Test previously rejected inputs."),
            (ast.ExceptHandler, "Fewer exception handlers. Check how failures reach callers."),
            (ast.Assert, "Fewer assertions. Keep any regression tests that still apply."),
        ):
            if sum(isinstance(x, kind) for x in ast.walk(before)) > sum(
                isinstance(x, kind) for x in ast.walk(after)
            ):
                risks.append(note)
    old_guards = {ast.dump(n.test) for n in ast.walk(before)
                  if isinstance(n, ast.If) and isinstance(n.body[0], ast.Raise)} if before else set()
    notes = {}
    old_calls = {n.func.id for n in ast.walk(before)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)} if before else set()
    # An inner str prepares the numeric input, rather than concatenating it.
    numeric_text = {
        call.args[0] for call in ast.walk(after)
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
        and call.func.id == "Decimal" and len(call.args) == 1 and not call.keywords
        and isinstance(call.args[0], ast.Call)
        and isinstance(call.args[0].func, ast.Name) and call.args[0].func.id == "str"
        and len(call.args[0].args) == 1 and not call.args[0].keywords
    }
    conversions = {
        "Decimal": ("Decimal can turn numeric text into a precise decimal value.",
                    "Test blank and malformed values. Decimal can also accept NaN and Infinity."),
        "int": ("Integer conversion can allow arithmetic on whole-number text.",
                "Test decimal strings and fractional values. int can reject or truncate them."),
        "float": ("Float conversion can allow arithmetic on numeric text.",
                  "Check rounding if exact decimal precision matters."),
        "str": ("String conversion can make text concatenation possible.",
                "Check that the intended operation is concatenation rather than arithmetic."),
    }
    for node in ast.walk(after):
        reason = None
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            reason = "This import makes the referenced names available to the snippet."
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in conversions:
            if node in numeric_text:
                continue
            reason, risk = conversions[node.func.id]
            if node.func.id not in old_calls:
                risks.append(risk)
        elif isinstance(node, ast.Raise):
            reason = "An explicit exception stops this path before a result is returned."
        elif isinstance(node, ast.If):
            test = node.test
            reason = "The condition separates input cases. Check both branches."
            if isinstance(node.body[0], ast.Raise):
                if ast.dump(test) not in old_guards:
                    risks.append("This guard raises an exception. Check callers that expect a result for rejected inputs.")
                if (isinstance(test, ast.Compare) and len(test.ops) == 1
                        and isinstance(test.left, ast.Name)
                        and isinstance(test.comparators[0], ast.Constant)
                        and test.comparators[0].value == 0
                        and isinstance(test.ops[0], (ast.Lt, ast.LtE))):
                    boundary = "and also rejects zero" if isinstance(test.ops[0], ast.LtE) else "but allows zero through this check"
                    reason = f"The guard rejects negative values of {test.left.id}, {boundary}."
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get":
            reason = "For a dictionary, get allows a missing key to return a default."
        elif isinstance(node, ast.Return):
            reason = "This expression determines the result returned to the caller."
        if reason:
            notes.setdefault(node.lineno, []).append(reason)
    return notes


def compare_code(original, proposed, language):
    a, b = lines(original), lines(proposed)
    if not original.strip() or not proposed.strip():
        raise ValueError("Both versions need code.")
    risks, groups = [], []
    added = removed = 0
    if a != b:
        notes = review_python(original, proposed, risks) if language.strip().lower() in {
            "python", "python3", "py", "python 3"
        } else {}
        matcher = SequenceMatcher(None, a, b, autojunk=False)
        for tag, i, j, k, end in matcher.get_opcodes():
            if tag == "equal":
                continue
            added += end - k
            removed += j - i
            reasons = [s for n in range(k+1, end+1) for s in notes.get(n, [])]
            if not reasons:
                if a[i:j] and [s.strip() for s in a[i:j]] == [s.strip() for s in b[k:end]]:
                    reasons = ["Only surrounding whitespace changed. Indentation may affect control flow."]
                elif tag == "delete":
                    reasons = ["These lines are absent from the proposal. Confirm they are safe to omit."]
                else:
                    reasons = ["Review this edit against the reported error. Its purpose cannot be inferred reliably."]
            groups.append(dict(old=i+1, new=k+1, removed=a[i:j], added=b[k:end],
                               reasons=list(dict.fromkeys(reasons))))
    return dict(added=added, removed=removed, groups=groups, risks=list(dict.fromkeys(risks)))
