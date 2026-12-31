import json
from types import SimpleNamespace
import unittest

from pydantic import ValidationError

from app.ai.conversation import build_prompt, clean_answer
from app.schemas.analysis import FollowUp


class ConversationTests(unittest.TestCase):
    def setUp(self):
        self.row = SimpleNamespace(
            language="Python", framework=None, code=None, logs=None,
            stack_trace="TypeError", summary="summary", root_cause="cause",
            suggested_fix="fix", outcome=None, guidance=None, conversation=None,
        )

    def context(self):
        return json.loads(build_prompt(self.row, "Why?").split("\n", 1)[1])

    def test_old_session(self):
        self.assertEqual(self.context()["recent_turns"], [])
        self.assertEqual(self.context()["new_question"], "Why?")

    def test_recent_only(self):
        self.row.conversation = [dict(question=str(i), answer="ok") for i in range(10)]
        turns = self.context()["recent_turns"]
        self.assertEqual([t["question"] for t in turns], list("456789"))

    def test_limits(self):
        self.row.logs = "x" * 5000 + "end"
        self.assertEqual(self.context()["logs"], "x" * 1997 + "end")

    def test_expression_evidence(self):
        self.row.guidance = dict(
            patch="from decimal import Decimal\ndef bill(x, n):\n    return Decimal(x)*n+25",
            check="""Call bill("100.50", 2) and expect Decimal('226.50').""",
        )
        self.assertEqual(self.context()["expression_check"]["actual"], "226.00")

    def test_invalid_submission(self):
        for message in (" ", "hi\0", "x" * 3001):
            with self.assertRaises(ValidationError):
                FollowUp(message=message, expected_turns=0)

    def test_bad_reply(self):
        for reply in (None, " ", "x" * 16001, "a\0"):
            with self.assertRaises(ValueError):
                clean_answer(reply)
