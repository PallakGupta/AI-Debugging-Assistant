"""Summarise saved sessions without returning source text or user identifiers."""
from collections import Counter
import re

from app.ai.arithmetic_check import compare

MODES = ("off", "similarity", "feedback", "unknown")
KNOWN = set("""TypeError ValueError KeyError IndexError ZeroDivisionError AttributeError
NameError ImportError ModuleNotFoundError SyntaxError IndentationError TabError
RuntimeError RecursionError FileNotFoundError PermissionError ConnectionError TimeoutError
AssertionError OverflowError UnboundLocalError ReferenceError RangeError Error Exception
NullPointerException IllegalArgumentException ClassNotFoundException IOException
OperationalError IntegrityError ValidationError InvalidOperation""".split())
ERROR = re.compile(
    r"^\s*(?:[\w.]+\.)?([A-Za-z_]\w{0,75}(?:Error|Exception)|Error|Exception|InvalidOperation)"
    r"\s*(?::\s*(.*))?$"
)


def signature(row):
    for line in reversed(row.stack_trace.splitlines()):
        match = ERROR.fullmatch(line)
        if match:
            kind, detail = match.groups()
            key = (row.language.strip().lower(), kind, (detail or "").strip()) if detail else None
            return kind if kind in KNOWN else "Other", key
    return "Unclassified", None


def summarize(rows):
    records = []
    seen = {}
    counts = Counter()
    for row in rows:
        g = row.guidance or {}
        kind, key = signature(row)
        counts[kind] += 1
        mode = g.get("mode")
        status = g.get("status")
        patch, check = g.get("patch"), g.get("check")
        verdict = "unchecked"
        if (row.language.strip().lower() in {"python", "python3", "py", "python 3", "auto"}
                and isinstance(patch, str) and isinstance(check, str)):
            verdict = compare(patch, check)["status"]
        elapsed = g.get("elapsed_ms")
        records.append(dict(
            error_type=kind,
            pattern=seen.setdefault(key, len(seen)+1) if key else None,
            mode=mode if mode in MODES else "unknown",
            retrieval=status if status in ("matched", "no_match", "empty", "off", "unavailable") else "unknown",
            outcome=row.outcome if row.outcome in ("worked", "failed") else "unrated",
            arithmetic=verdict,
            elapsed_ms=elapsed if type(elapsed) is int and elapsed >= 0 else None,
        ))

    def stats(group):
        outcomes = Counter(r["outcome"] for r in group)
        rated = outcomes["worked"] + outcomes["failed"]
        return dict(total=len(group), rated=rated, worked=outcomes["worked"],
                    failed=outcomes["failed"],
                    rate=round(100 * outcomes["worked"] / rated, 1) if rated else None)

    modes = {m: stats([r for r in records if r["mode"] == m]) for m in MODES}
    repeated = Counter(r["pattern"] for r in records if r["pattern"])
    return dict(
        overall=stats(records), modes=modes, errors=counts.most_common(),
        repeated=sum(n-1 for n in repeated.values()),
        groups=sum(n>1 for n in repeated.values()),
        checked=sum(r["arithmetic"] != "unchecked" for r in records),
        mismatches=sum(r["arithmetic"] == "mismatch" for r in records),
        records=records,
    )
