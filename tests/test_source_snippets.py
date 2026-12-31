import unittest
from app.ai.source_snippets import snippets

BILL = '''def calculate_bill(amount, units):
    return amount * units + 25

print(calculate_bill("250.75", 4))'''


class SourceTests(unittest.TestCase):
    def test_bill(self):
        self.assertEqual(snippets("My code:\n"+BILL+"\nTypeError: bad addition", "Python"), [BILL])

    def test_trace(self):
        trace = 'Traceback (most recent call last):\n  File "x.py", line 5\n    foo()\nTypeError: bad'
        self.assertEqual(snippets(trace, "python"), [])

    def test_error_first(self):
        self.assertEqual(snippets("KeyError: a\nCode:\nprint(d['a'])", "Auto"), ["print(d['a'])"])

    def test_multiple(self):
        text = "```js\nlet x = 2;\n```\n~~~js\nlet x = 3;\n~~~"
        self.assertEqual(snippets(text, "JavaScript"), ["let x = 2;", "let x = 3;"])

    def test_ignore_logs(self):
        self.assertEqual(snippets("```log\nx = 4\n```", "Python"), [])

    def test_incomplete(self):
        self.assertFalse(snippets("def foo(:\n  return 1", "Python"))

    def test_prose(self):
        self.assertFalse(snippets("I need help with billing.", "Auto"))

    def test_limit(self):
        self.assertFalse(snippets("x=1\n"*2000, "python"))
