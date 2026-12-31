from types import SimpleNamespace
import unittest

from app.services.project_insights import summarize


def row(trace="TypeError: mismatch", outcome=None, language="Python", **guide):
    return SimpleNamespace(stack_trace=trace, outcome=outcome, language=language, guidance=guide or None)


class InsightsTests(unittest.TestCase):
    def test_empty(self):
        self.assertIsNone(summarize([])["overall"]["rate"])

    def test_ratings(self):
        result = summarize([row(outcome="worked"), row(outcome="failed"), row()])
        self.assertEqual(result["overall"]["rate"], 50)
        self.assertEqual(result["overall"]["rated"], 2)

    def test_unrated(self):
        self.assertIsNone(summarize([row()])["overall"]["rate"])

    def test_modes(self):
        m = summarize([row(mode="feedback", outcome="worked"), row(mode="similarity", outcome="failed"), row()])["modes"]
        self.assertEqual(m["feedback"]["rate"], 100)
        self.assertEqual(m["similarity"]["rate"], 0)
        self.assertEqual(m["unknown"]["total"], 1)

    def test_repeat(self):
        result = summarize([row(), row(), row(), row("TypeError: different"), row(language="JS")])
        self.assertEqual((result["repeated"], result["groups"]), (2, 1))

    def test_missing(self):
        self.assertEqual(summarize([row("No exception"), row("No exception")])["repeated"], 0)

    def test_mismatch(self):
        result = summarize([row(patch="def f(x): return x+1", check="f(1) == 3"), row()])
        self.assertEqual((result["checked"], result["mismatches"]), (1, 1))

    def test_privacy(self):
        result = summarize([row("PrivateError: Private", mode="Private", patch="Private", status="Private")])
        self.assertNotIn("Private", str(result))

    def test_final_exception(self):
        self.assertEqual(summarize([row("KeyError: missing\napp.ValueError: invalid")])["errors"], [("ValueError", 1)])
