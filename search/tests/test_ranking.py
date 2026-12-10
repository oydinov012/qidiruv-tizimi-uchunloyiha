import numpy as np
from django.test import SimpleTestCase

from search.bm25 import BM25Index
from search.fusion import reciprocal_rank_fusion
from search.reranker import sigmoid


class BM25Tests(SimpleTestCase):
    def test_relevant_document_scores_highest(self):
        index = BM25Index([["maosh", "hisob"], ["ta'til", "kun"], ["maosh", "maosh", "to'lov"]])
        scores = index.scores(["maosh"])
        self.assertEqual(scores[1], 0)
        self.assertGreater(scores[2], scores[0])  # ko'proq uchragan — yuqoriroq

    def test_unknown_term_gives_zero(self):
        self.assertFalse(BM25Index([["a"]]).scores(["yo'q"]).any())


class FusionTests(SimpleTestCase):
    def test_item_in_both_lists_wins(self):
        fused = reciprocal_rank_fusion([[1, 2, 3], [3, 4, 1]], k=60)
        ids = [i for i, _ in fused]
        self.assertEqual(ids[0], 1)          # 1-o'rin + 3-o'rin
        self.assertEqual(ids[1], 3)          # 3-o'rin + 1-o'rin (teng, lekin barqaror tartib)
        self.assertEqual(set(ids), {1, 2, 3, 4})

    def test_rrf_formula(self):
        fused = dict(reciprocal_rank_fusion([[7], [7]], k=60))
        self.assertAlmostEqual(fused[7], 2 / 61)


class PercentTests(SimpleTestCase):
    def test_sigmoid_maps_logits_to_percent(self):
        p = sigmoid(np.array([0.0, 4.0, -4.0])) * 100
        self.assertAlmostEqual(p[0], 50.0)
        self.assertGreater(p[1], 98)
        self.assertLess(p[2], 2)
