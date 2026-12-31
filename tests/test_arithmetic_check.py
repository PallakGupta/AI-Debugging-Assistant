import unittest
from app.ai.arithmetic_check import compare

PATCH = """from decimal import Decimal

def calculate_bill(amount, units):
    return Decimal(amount) * units + Decimal(25)

print(calculate_bill("250.75", 4))"""
CHECK = """Call calculate_bill("100.50", 2) and expect Decimal('226.50')."""


class ArithmeticTest(unittest.TestCase):
    def test_session_12(self):
        self.assertEqual(compare(PATCH, CHECK), dict(status="mismatch", actual="226.00", expected="226.50"))

    def test_match(self):
        self.assertEqual(compare(PATCH, CHECK.replace('226.50','226.00'))['status'], 'match')

    def test_other(self):
        self.assertEqual(compare(PATCH, 'Call calculate_bill("250.75", 4) and expect 1028.00')['status'], 'match')

    def test_unsupported(self):
        for patch in [PATCH.replace('Decimal(amount)', 'open(amount)'), PATCH.replace('*', '**'),
                      PATCH.replace('Decimal(amount)', 'int(amount)'), PATCH + '\nprint(1)', '']:
            self.assertEqual(compare(patch, CHECK)['status'], 'unchecked')

    def test_bad_inputs(self):
        for check in [CHECK.replace('100.50','1e999999'), CHECK.replace('bill','wrong'), 'try a test']:
            self.assertEqual(compare(PATCH, check)['status'], 'unchecked')
