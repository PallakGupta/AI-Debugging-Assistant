import json
import unittest
from unittest.mock import Mock

from scripts.benchmark_debugging import (
    CASES, MODES, checks, offline_ranker, patch_for, run_case, score, summarize,
)


class BenchmarkTests(unittest.TestCase):
    def test_reference(self):
        for c in CASES:
            self.assertEqual(score(c,patch_for(c,c[5]),checks(c)[0])["passed"],3)

    def test_failed_strategy(self):
        for c in CASES:
            result = score(c,patch_for(c,c[4]),"")
            self.assertEqual(result["verdict"],"fail")
            self.assertEqual(result["repeats_bad_outputs"],1)

    def test_unsupported(self):
        self.assertEqual(score(CASES[0],"print('untrusted')","")["verdict"],"unchecked")

    def test_example_separate(self):
        c = CASES[0]
        result = score(c, patch_for(c,c[5]),checks(c)[0].replace("552.25","555"))
        self.assertEqual((result["verdict"],result["example"]),("pass","mismatch"))

    def test_context(self):
        rows = list(run_case(CASES[0],offline_ranker(),None,MODES))
        self.assertEqual([r["retrieved"] for r in rows],["","failed|worked","worked"])

    def test_mocked_live(self):
        c = CASES[0]
        ranker = offline_ranker()
        ranker.generate_embeddings = Mock(side_effect=lambda xs: [[1.,0.] for x in xs])
        generate = Mock(return_value=json.dumps(dict(patch=patch_for(c,c[5]),check=checks(c)[0])))
        rows = list(run_case(c,ranker,generate,MODES))
        self.assertEqual([r["verdict"] for r in rows],["pass"]*3)
        self.assertEqual(ranker.generate_embeddings.call_count,3)
        for call in generate.call_args_list:
            self.assertNotIn("552.25",call.args[0])

    def test_provider_error(self):
        ranker = offline_ranker()
        ranker.fill_embeddings = Mock(side_effect=RuntimeError("private"))
        rows = list(run_case(CASES[0],ranker,lambda p:"bad json",MODES))
        self.assertTrue(all(r["verdict"]=="error" for r in rows))
        self.assertNotIn("private",str(rows))

    def test_paired(self):
        rows = list(run_case(CASES[0],offline_ranker(),None,MODES))
        rows[0]["verdict"]="error"
        for r in summarize(rows):
            self.assertEqual(r["paired_cases"],0)
