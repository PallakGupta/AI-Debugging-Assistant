"""Paired synthetic pilot. Offline by default. No database session or patch execution."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import random
from statistics import median
from time import perf_counter
from types import SimpleNamespace

from app.ai.arithmetic_check import compare
from app.ai.prompt_builder import build_prompt
from app.schemas.analysis import AnalysisRequest

MODES = ("off", "similarity", "feedback")
# Independent test oracles. Only the broken expression and task go to the model.
# Each failed example is a historical strategy, with its own predicted output vector.
CASES = [
    ("invoice", "price * count + 100", "price, count",
     "price is decimal text and count an integer. Add a fixed fee of 100.",
     "Decimal(price) * count", "Decimal(price) * count + 100",
     [('150.75', 3, '552.25'), ('0', 4, '100'), ('2.50', 0, '100')]),
    ("refund", "paid - fee", "paid, fee",
     "paid and fee are decimal strings. Deduct the fee exactly once.",
     "Decimal(paid) + Decimal(fee)", "Decimal(paid) - Decimal(fee)",
     [('20.50','1.25','19.25'), ('9','9','0'), ('0','0.01','-0.01')]),
    ("balance", "credit + deposit", "credit, deposit",
     "credit is an integer and deposit is decimal text. Sum both.",
     "credit - Decimal(deposit)", "credit + Decimal(deposit)",
     [(2,'3.25','5.25'), (0,'0','0'), (10,'-1.20','8.80')]),
    ("area", "width * height", "width, height",
     "Both dimensions are decimal text. Return rectangular area.",
     "Decimal(width) + Decimal(height)", "Decimal(width) * Decimal(height)",
     [('3.5','2','7'), ('0','12','0'), ('0.5','0.5','0.25')]),
    ("stock", "units - sold", "units, sold",
     "units is whole-number text and sold an integer. Return remaining stock.",
     "int(units) + sold", "int(units) - sold",
     [('15',4,'11'), ('0',0,'0'), ('12',12,'0')]),
    ("gross", "base + base * rate", "base, rate",
     "Both values are decimal text. Add the proportional charge to base.",
     "Decimal(base) * Decimal(rate)", "Decimal(base) + Decimal(base) * Decimal(rate)",
     [('10','0.2','12'), ('12.50','0','12.50'), ('3.20','0.5','4.80')]),
]



def patch_for(case, expr):
    return f"from decimal import Decimal\n\ndef {case[0]}({case[2]}):\n    return {expr}"


def checks(case):
    return [f"Call {case[0]}({x!r}, {y!r}) and expect {expected}" for x,y,expected in case[6]]


def score(case, patch, check):
    results = [compare(patch, test) for test in checks(case)]
    states = [r["status"] for r in results]
    verdict = "fail" if "mismatch" in states else "pass" if all(
        v == "match" for v in states) else "unchecked"
    bad = patch_for(case, case[4])
    reference = [compare(bad, t) for t in checks(case)]
    # Only flag a behavioural repeat if every output was comparable.
    repeat = ""
    if "unchecked" not in states and all("actual" in r for r in reference):
        from decimal import Decimal
        repeat = int(all(Decimal(a["actual"]) == Decimal(b["actual"])
                         for a,b in zip(results, reference)))
    return dict(verdict=verdict, passed=states.count("match"), failed=states.count("mismatch"),
                unchecked=states.count("unchecked"), repeats_bad_outputs=repeat,
                example=compare(patch, check)["status"])


def make_input(case):
    name, broken, args, goal = case[:4]
    request = AnalysisRequest(project_id=1, language="Python",
        stack_trace=f"TypeError: incompatible operands in {name}. {goal}",
        code=f"def {name}({args}):\n    return {broken}")
    return request.stack_trace, build_prompt(request) + (
        "\nKeep the Python signature. Use a single return expression with +, -, *, "
        "integer constants, int or Decimal. Use from decimal import Decimal when needed. "
        "For decimal text preserve decimal precision. Omit demonstrations and annotations."
    )


# Related examples use different tasks and identifiers from the held-out tests.
HISTORY = {
    "invoice": ("Ticket price times seats plus booking fee", "Multiply only", "Add the fee after multiplying"),
    "refund": ("Subtract expenses from revenue", "Add both amounts", "Subtract expenses"),
    "balance": ("Sum points and bonus", "Subtract bonus", "Add bonus"),
    "area": ("Multiply two numeric strings for a volume estimate", "Sum values", "Multiply values"),
    "stock": ("Remove used credits from a text allowance", "Add usage", "Subtract usage"),
    "gross": ("Principal and proportional interest", "Return interest alone", "Include principal and interest"),
}


def memories(case):
    topic, wrong, right = HISTORY[case[0]]
    return [SimpleNamespace(id=i, stack_trace="TypeError: incompatible operands",
        language="Python", embedding=None, embedding_model=None,
        summary=f"TypeError with numeric text. {topic}.",
        suggested_fix=f"Parse numeric text with Decimal. {strategy}.", outcome=outcome)
        for i, strategy, outcome in [(1,right,"worked"),(2,wrong,"failed")]]


def offline_ranker():
    # Load the actual ranker without initializing Google clients or SQLAlchemy.
    import importlib.util
    import sys
    from unittest.mock import patch
    path = Path(__file__).resolve().parents[1] / "app/ai/retrieval.py"
    spec = importlib.util.spec_from_file_location("pilot_ranker", path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"google.genai": SimpleNamespace(types=None),
        "app.ai.gemini": SimpleNamespace(client=None),
        "app.db.models.debug_session": SimpleNamespace(DebugSession=None)}):
        spec.loader.exec_module(module)
    return module


def parse_reply(raw):
    text = raw.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.removeprefix("```").removeprefix("json").removesuffix("```").strip()
    obj = json.loads(text)
    if not isinstance(obj, dict) or not all(isinstance(obj.get(k), str)
                                            for k in ("patch", "check")):
        raise ValueError("Malformed reply")
    return obj["patch"].strip(), obj["check"].strip()


def run_case(case, ranker, generate, order):
    trace, prompt = make_input(case)
    history = memories(case)
    if generate is not None:
        try:
            ranker.fill_embeddings(history)
        except Exception as exc:
            embedding_error = type(exc).__name__
        else:
            embedding_error = None
    for mode in order:
        row = dict(case=case[0], mode=mode, retrieved="", excluded=0, verdict="error",
                   passed="", failed="", unchecked="", repeats_bad_outputs="", example="",
                   retrieval_ms="", generation_ms="", error="")
        try:
            start = perf_counter()
            matches = []
            if mode != "off":
                if generate is None:
                    ranked = [(0.9, m) for m in history]
                else:
                    if embedding_error:
                        row["error"] = "history_" + embedding_error
                        yield row
                        continue
                    vector = ranker.generate_embeddings(["Python: " + trace])[0]
                    ranked = [(ranker.cosine(vector, m.embedding), m) for m in history]
                matches, _, row["excluded"] = ranker.rank_cases(ranked, mode, "TypeError")
            row["retrieved"] = "|".join("worked" if m["id"] == 1 else "failed" for m in matches)
            full = ranker.add_context(prompt, matches)
            row["retrieval_ms"] = round((perf_counter()-start)*1000, 2)
            start = perf_counter()
            if generate is None:
                patch, check = patch_for(case, case[5]), checks(case)[0]
            else:
                patch, check = parse_reply(generate(full))
            row["generation_ms"] = round((perf_counter()-start)*1000, 2)
            row.update(score(case, patch, check))
        except Exception as exc:
            row["error"] = type(exc).__name__
        yield row


def summarize(rows):
    complete = {r["case"] for r in rows} - {r["case"] for r in rows if r["verdict"] == "error"}
    for mode in MODES:
        group = [r for r in rows if r["mode"] == mode]
        valid = [r for r in group if r["verdict"] != "error"]
        paired = [r for r in valid if r["case"] in complete]
        times = [r["generation_ms"] + r["retrieval_ms"] for r in valid]
        yield dict(mode=mode, attempts=len(group), errors=len(group)-len(valid),
                   passed=sum(r["verdict"]=="pass" for r in valid),
                   failed=sum(r["verdict"]=="fail" for r in valid),
                   unchecked=sum(r["verdict"]=="unchecked" for r in valid),
                   paired_cases=len(paired), paired_passes=sum(r["verdict"]=="pass" for r in paired),
                   retrieved_failed=sum("failed" in r["retrieved"] for r in valid),
                   repeated_outputs=sum(r["repeats_bad_outputs"]==1 for r in valid),
                   comparable_outputs=sum(r["repeats_bad_outputs"]!="" for r in valid),
                   mismatches=sum(r["example"]=="mismatch" for r in valid),
                   examples_checked=sum(r["example"]!="unchecked" for r in valid),
                   median_ms=round(median(times),2) if times else "")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use the configured Gemini API. May incur charges.")
    parser.add_argument("--cases", type=int, choices=range(1,len(CASES)+1), default=len(CASES))
    parser.add_argument("--seed", type=int, default=118)
    parser.add_argument("--output", type=Path, default=Path.home() / "DebuggingBenchmarks")
    args = parser.parse_args()
    if args.live:
        from app.ai import retrieval as ranker
        from app.ai.gemini import analyze_text as generate
        from app.core.config import settings
        model, kind = settings.GEMINI_MODEL, "live"
    else:
        generate, model, kind = None, "fixture", "offline"
        ranker = offline_ranker()
        print("OFFLINE SIMULATION. Fixed answers and scores. Do not report as model results.")
    path = args.output / (kind + "-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f"))
    path.mkdir(parents=True)
    print("Output:", path)
    rng = random.Random(args.seed)
    cases = CASES[:args.cases]
    rng.shuffle(cases)
    order = list(MODES)
    rng.shuffle(order)
    meta = dict(version=1, kind=kind, seed=args.seed, model=model, cases=len(cases),
                embedding=ranker.EMBEDDING_MODEL if args.live else "fixture",
                threshold=ranker.SIMILARITY_THRESHOLD)
    (path/"run.json").write_text(json.dumps(meta,indent=2),encoding="utf8")
    rows = []
    with (path/"trials.csv").open("w", newline="", encoding="utf8") as file:
        for case in cases:
            for result in run_case(case, ranker, generate, order):
                row = dict(run=kind, **result)
                if not rows:
                    writer = csv.DictWriter(file, fieldnames=list(row))
                    writer.writeheader()
                rows.append(row)
                writer.writerow(row)
                file.flush()
                print(row["case"], row["mode"], row["verdict"], row["error"])
            order = order[1:] + order[:1]
    stats = [dict(run=kind, **s) for s in summarize(rows)]
    with (path/"summary.csv").open("w",newline="",encoding="utf8") as file:
        writer = csv.DictWriter(file, fieldnames=list(stats[0]))
        writer.writeheader()
        writer.writerows(stats)
    for s in stats:
        print(s["mode"], "pass", s["passed"], "fail", s["failed"],
              "unchecked", s["unchecked"], "errors", s["errors"])
    if any(s["errors"] for s in stats):
        raise SystemExit("Incomplete pilot. Inspect trials.csv before comparing modes.")


if __name__ == "__main__":
    main()
