"""Find source fragments in mixed input without running pasted code."""
import ast
import re
from textwrap import dedent

from app.ai.fix_review import parse, LIMIT, MAX_LINES

FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*([\w.+#-]*)\s*$")
START = re.compile(r"^(?:(?:async +)?def |class |from |import |@\w|(?:for|while|if|with|try)\b|[\w.]+\s*(?:\(|=(?!=)|:\s*\w+\s*=))")
ERROR = re.compile(r"^(?:Traceback \(|File [\"']|(?:[\w.]+)?(?:Error|Exception|Interrupt)\s*:|>>> |PS )")
LABEL = re.compile(r"^(?:original |my )?(?:code|snippet|source|python|input|error|output|expected|actual|logs?)\s*:?$", re.I)


def snippets(text, language):
    if len(text) > 60000 or text.count("\n") > 1500:
        return []
    rows = text.splitlines()
    found = []
    marker = None
    fenced = False

    def add(block):
        code = dedent("\n".join(block)).strip("\n")
        if (code.strip() and len(code) <= LIMIT and code.count("\n") < MAX_LINES
                and code not in found and len(found) < 6):
            found.append(code)

    for n, row in enumerate(rows):
        match = FENCE.fullmatch(row)
        if not match:
            continue
        if marker is None:
            marker, tag, start = match[1], match[2].lower(), n + 1
            fenced = True
        elif row.strip() == marker:
            block = rows[start:n]
            first = next((s.strip() for s in block if s.strip()), "")
            if tag not in {"text", "log", "logs", "output", "traceback", "console"} and not ERROR.match(first):
                add(block)
            marker = None
    if fenced or language.lower().strip() not in {"py", "python3", "python 3", "python", "auto", ""}:
        return found

    # Avoid interpreting traceback frames or narrated fragments as a program.
    block = []
    trace = False
    def flush():
        if not block:
            return
        source = dedent("\n".join(block))
        tree = parse(source)
        if tree and any(not isinstance(s, ast.Expr) or isinstance(s.value, ast.Call) for s in tree.body):
            add(block)
        block.clear()

    for row in rows:
        s = row.strip()
        if ERROR.match(s):
            flush()
            trace = s.startswith(("Traceback (", "File "))
        elif LABEL.fullmatch(s):
            flush()
            trace = False
        elif trace:
            continue
        elif not s or s.startswith("#"):
            if block:
                block.append(row)
        elif START.match(s) or (block and (row[0].isspace() or s[0] in ")]}")):
            block.append(row)
        else:
            flush()
    flush()
    return found
