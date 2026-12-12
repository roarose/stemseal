# -*- coding: utf-8 -*-
"""Which model guide a model name gets (stemseal/guides.py). Run: python -m unittest discover -s tests"""
import os, sys, tempfile, unittest
os.environ.setdefault("STEMSEAL_HOME", tempfile.mkdtemp(prefix="stemseal_test_"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from stemseal import guides


class GuideMatch(unittest.TestCase):
    def test_gemma4_e4b_names(self):
        for name in ("gemma4:e4b-it-qat", "gemma4:e4b", "Gemma4:E4B-it-qat",
                     "hf.co/unsloth/gemma-4-E4B-it-qat-GGUF:Q4_0", "google/gemma-4-e4b-qat"):
            self.assertEqual(guides.guide_for(name)["id"], "gemma4-e4b", name)

    def test_other_gemma_unchanged(self):
        self.assertEqual(guides.guide_for("gemma4:26b")["id"], "gemma")
        self.assertEqual(guides.guide_for("gemma3:4b")["id"], "gemma+tiny")

    def test_every_guide_has_the_keys_brief_reads(self):
        for g in guides._all().values():
            b = guides.brief(g, "ko"); e = guides.brief(g, "en")
            self.assertTrue(b["rules"] and e["rules"], g["id"])
            for k in ("max_candidates", "min_score", "output_format", "disable_thinking"):
                self.assertIn(k, g["selection"], g["id"])


if __name__ == "__main__":
    unittest.main()
