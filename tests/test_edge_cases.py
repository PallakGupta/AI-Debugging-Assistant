import unittest

from app.ai.arithmetic_check import compare
from app.schemas.analysis import Guidance

PATCH = """from decimal import Decimal
def calculate_bill(amount, units):
    return Decimal(amount) * units + Decimal(25)
print(calculate_bill("250.75", 4))"""
CHECK = """Call calculate_bill("100.50", 2) and expect Decimal('226.50')."""


def run_case(patch=PATCH, check=CHECK):
    return compare(patch, check, explore=True)


class EdgeCases(unittest.TestCase):
    def test_proposal(self):
        self.assertEqual(run_case()["suggestion"],
                         "assert calculate_bill('100.50', 2) == Decimal('226.00')")

    def test_correct(self):
        self.assertNotIn("suggestion", run_case(check=CHECK.replace("226.50","226.00")))

    def test_variations(self):
        values = {c["call"]: c["output"] for c in run_case()["cases"]}
        self.assertEqual(len(values), 8)
        self.assertEqual(values["calculate_bill('0.01', 2)"], "25.02")
        self.assertEqual(values["calculate_bill('100.50', 0)"], "25.00")
        self.assertEqual(values["calculate_bill('', 2)"], "InvalidOperation")

    def test_fractional_integer_conversion(self):
        cases = run_case("def f(x): return int(x)", "f('2') == 2")["cases"]
        self.assertIn("ValueError", [c["output"] for c in cases])

    def test_unsupported(self):
        self.assertEqual(run_case("def f(x): return abs(x)", "f(-2) == 2"),
                         {"status":"unchecked"})

    def test_schema(self):
        g = Guidance(mode="feedback", status="matched", evidence=[], excluded=1,
                     patch=PATCH, check=CHECK, question="", elapsed_ms=12)
        self.assertEqual(g.model_dump()["arithmetic_check"], run_case())
