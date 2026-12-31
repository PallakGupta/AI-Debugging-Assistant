import unittest

from app.ai.fix_review import compare_code


class ReviewTests(unittest.TestCase):
    def test_newlines(self):
        self.assertEqual(compare_code("abc\r\n", "abc", "Python")["groups"], [])

    def test_line_numbers(self):
        data = compare_code("one\ntwo\nthree", "one\nA\nB\nthree", "text")
        self.assertEqual((data["added"], data["removed"]), (2, 1))
        self.assertEqual(data["groups"][0]["new"], 2)
        self.assertEqual(data["groups"][0]["removed"], ["two"])

    def test_decimal(self):
        data = compare_code("def f(x): return x*2", "from decimal import Decimal\ndef f(x): return Decimal(x)*2", "Python")
        self.assertIn("NaN", str(data["risks"]))
        self.assertIn("precise decimal", str(data["groups"]))

    def test_signature(self):
        self.assertIn("signature", str(compare_code("def f(x): pass", "def f(x,y): pass", "py")["risks"]))

    def test_removed_guard(self):
        self.assertIn("raises", str(compare_code("if x: raise ValueError()", "pass", "python")["risks"]))

    def test_other_language(self):
        data = compare_code("let x = 1;", "let x = 2;", "javascript")
        self.assertEqual(data["risks"], [])
        self.assertEqual(data["added"], 1)

    def test_incomplete(self):
        self.assertTrue(compare_code("pass", "def bad(", "Python")["risks"])

    def test_bounds(self):
        for value in ["", "   ", "x" * 40001, "a\n" * 501]:
            with self.assertRaises(ValueError):
                compare_code(value, "pass", "python")

    def test_indentation(self):
        self.assertIn("Indentation", str(compare_code("  x", "    x", "text")))

    def test_negative_guard(self):
        data = compare_code("return_value = x", "if x < 0:\n    raise ValueError()\nreturn_value = x", "Python")
        self.assertIn("allows zero", str(data["groups"]))
        self.assertIn("callers", str(data["risks"]))
