from __future__ import annotations

import unittest

from hextech_aram.data.repository import DataRepository
from hextech_aram.ocr.matcher import match_augment_name, match_three_cards


class TestAugmentMatcher(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = DataRepository()

    def test_exact_and_fuzzy_match(self) -> None:
        res = match_augment_name(["尤 里 卡", "获得大量技能急速"], self.repo.augments, preferred_tags=["法师"])
        self.assertIsNotNone(res.augment)
        assert res.augment is not None
        self.assertEqual(res.augment.name, "尤里卡")
        self.assertGreaterEqual(res.confidence, 0.9)

    def test_three_cards_recommendation_uses_synergy(self) -> None:
        matches = match_three_cards(
            ["钢化你心", "尤里卡", "迅捷如风"],
            self.repo.augments,
            preferred_tags=["法师", "技能急速"],
        )
        self.assertEqual(len(matches), 3)
        self.assertFalse(matches[0].is_recommended)
        self.assertTrue(matches[1].is_recommended)
        self.assertFalse(matches[2].is_recommended)

    def test_unmatched_text_returns_none_augment(self) -> None:
        res = match_augment_name(["完全无关的乱码xyz123"], self.repo.augments)
        self.assertIsNone(res.augment)


if __name__ == "__main__":
    unittest.main()
