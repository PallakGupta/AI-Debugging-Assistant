import unittest

from app.ai.arithmetic_check import compare
from app.ai.fix_review import compare_code

PATCH = """from decimal import Decimal

def calculate_invoice(price, quantity):
    return Decimal(str(price)) * Decimal(str(quantity)) + Decimal('100')"""
CHECK = 'Call calculate_invoice("150.75", 3) and expect 552.25'


class DecimalTextTests(unittest.TestCase):
    def test_invoice(self):
        result = compare(PATCH, CHECK, explore=True)
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["actual"], "552.25")
        self.assertEqual(len(result["cases"]), 8)
        self.assertTrue(any(c["output"] == "InvalidOperation" for c in result["cases"]))

    def test_wrong_total(self):
        result = compare(PATCH, CHECK.replace("552.25", "552.50"), explore=True)
        self.assertEqual(result["status"], "mismatch")
        self.assertIn("552.25", result["suggestion"])

    def test_reject_other_calls(self):
        for expr in ("str(open(price))", "str(price, 1)", "str(*price)",
                     "str(object=price)", "price.strip()", "str(str(price))"):
            self.assertEqual(compare(PATCH.replace("str(price)", expr), CHECK)["status"], "unchecked")

    def test_shadowed_str(self):
        self.assertEqual(compare(PATCH.replace("price", "str"), CHECK)["status"], "unchecked")

    def test_nested_conversion(self):
        review = compare_code("pass", PATCH, "Python")
        self.assertNotIn("concatenat", str(review))
        self.assertIn("NaN", str(review["risks"]))

    def test_real_text_conversion(self):
        review = compare_code("pass", PATCH + "\nlabel = str(1) + ' item'", "Python")
        self.assertIn("concatenat", str(review["risks"]))
