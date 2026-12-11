from __future__ import annotations

import unittest

from hextech_aram.data.repository import DataRepository
from hextech_aram.ocr.matcher import match_augment_name, match_three_cards


class TestAugmentMatcher(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = DataRepository()

    def test_exact_and_fuzzy_match(self) -> None:
        res = match_augment_name(["尤 里 卡"], self.repo.augments, preferred_tags=["法师"])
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

    def test_long_description_does_not_falsely_match(self) -> None:
        res = match_augment_name(
            ["在你用技能命中敌人时会从你的位置生成一道回力镖造成法术伤害。"],
            self.repo.augments,
        )
        self.assertIsNone(res.augment)

    def test_uncollected_title_preserves_raw_text(self) -> None:
        res = match_augment_name(["不存在的测试强化"], self.repo.augments)
        self.assertIsNone(res.augment)
        self.assertEqual(res.raw_text, "不存在的测试强化")


if __name__ == "__main__":
    unittest.main()
