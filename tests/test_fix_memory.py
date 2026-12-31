"""Offline tests. No API keys, network, or real database required."""
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch


def load_ranker():
    path = Path(__file__).resolve().parents[1] / "app/ai/retrieval.py"
    spec = importlib.util.spec_from_file_location("offline_retrieval", path)
    module = importlib.util.module_from_spec(spec)
    mocks = {
        "google.genai": SimpleNamespace(types=None),
        "app.ai.gemini": SimpleNamespace(client=None),
        "app.db.models.debug_session": SimpleNamespace(DebugSession=None),
    }
    with patch.dict(sys.modules, mocks):
        spec.loader.exec_module(module)
    return module


ranker = load_ranker()


def case(i, outcome=None, error="KeyError"):
    return SimpleNamespace(id=i, outcome=outcome, stack_trace=error,
                           summary="example", suggested_fix="example")


class TestFixMemory(unittest.TestCase):
    def setUp(self):
        self.rows = [(0.92, case(1, "failed")), (0.8, case(2)),
                     (0.77, case(3, "worked")), (0.63, case(4, "worked"))]

    def test_feedback_order_and_threshold(self):
        hits, status, skipped = ranker.rank_cases(self.rows, "feedback", "KeyError")
        self.assertEqual(([h["id"] for h in hits], status, skipped), ([3, 2], "matched", 1))

    def test_similarity_ignores_votes(self):
        hits, _, skipped = ranker.rank_cases(self.rows, "similarity", "KeyError")
        self.assertEqual([h["id"] for h in hits], [1, 2, 3])
        self.assertEqual(skipped, 0)
        self.assertTrue(all(h["outcome"] is None for h in hits))

    def test_unknown_exception_gets_no_bonus(self):
        hits, _, _ = ranker.rank_cases(self.rows, "feedback", None)
        self.assertEqual(hits[0]["id"], 2)

    def test_all_failed(self):
        self.assertEqual(ranker.rank_cases(self.rows[:1], "feedback", "KeyError"),
                         ([], "no_match", 1))

    def test_no_history_read(self):
        self.assertEqual(ranker.retrieve(None, SimpleNamespace(mode="off")), ([], "off", 0))


if __name__ == "__main__":
    unittest.main()
