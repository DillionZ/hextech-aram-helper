from __future__ import annotations

import unittest

from hextech_aram.data.repository import DataRepository
from hextech_aram.engine.build_advisor import infer_playstyle
from hextech_aram.engine.recommender import (
    bayesian_win_rate,
    recommend_stat_anvils,
    recommend_three_cards,
    score_single_augment,
)
from hextech_aram.ocr.matcher import match_three_cards


class TestRecommender(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = DataRepository()
        self.synergies = self.repo.get_synergies()

    def test_combo_synergy_mystic_punch_and_phantom_weapon(self) -> None:
        guide = self.repo.get_guide("Hecarim")
        decision = infer_playstyle(guide, [], [])
        matches = match_three_cards(["将他们放倒倒倒", "虚幻武器", "量子计算"], self.repo.augments)
        ranked = recommend_three_cards(
            matches,
            guide=guide,
            active_playstyle=decision,
            chosen_augments=["秘术冲拳"],
            round_index=2,
            all_augments=self.repo.augments,
            synergies=self.synergies,
        )
        # 虚幻武器 should win because of combo with 秘术冲拳
        self.assertTrue(ranked[1].is_recommended)
        self.assertTrue(any("秘术冲拳" in n for n in ranked[1].combo_notes))

    def test_playstyle_aware_eureka_for_kaisa(self) -> None:
        guide = self.repo.get_guide("Kaisa")
        ap_decision = infer_playstyle(guide, ["卢登的伙伴"], [])
        onhit_decision = infer_playstyle(guide, ["鬼索的狂暴之刃"], [])
        eureka = next(a for a in self.repo.augments if a.name == "尤里卡")

        ap_score, ap_wr, _, _, _ = score_single_augment(eureka, guide, ap_decision, [], 1, self.synergies)
        ad_score, ad_wr, _, _, _ = score_single_augment(eureka, guide, onhit_decision, [], 1, self.synergies)
        self.assertGreater(ap_score, ad_score)
        self.assertGreater(ap_wr, ad_wr)

    def test_round_stage_weight_armor_blast(self) -> None:
        guide = self.repo.get_guide("Malphite")
        decision = infer_playstyle(guide, [], [])
        armor = next(a for a in self.repo.augments if a.name == "装甲冲击")

        s1, wr1, _, _, _ = score_single_augment(armor, guide, decision, [], 1, self.synergies)
        s4, wr4, _, _, _ = score_single_augment(armor, guide, decision, [], 4, self.synergies)
        self.assertGreater(s1, s4)
        self.assertGreater(wr1, wr4)

    def test_reroll_vs_keep_probability_threshold(self) -> None:
        guide = self.repo.get_guide("Shaco")
        ap_decision = infer_playstyle(guide, ["黯炎火炬"], [])

        # 惊惧 is C-tier (~47.2% WR) -> better_prob in gold pool should be > 0.60 -> 刷
        matches_bad = match_three_cards(["惊惧", "惊惧", "惊惧"], self.repo.augments)
        ranked_bad = recommend_three_cards(
            matches_bad,
            guide=guide,
            active_playstyle=ap_decision,
            chosen_augments=[],
            round_index=2,
            all_augments=self.repo.augments,
            synergies=self.synergies,
        )
        self.assertGreater(ranked_bad[0].better_prob, 0.60)
        self.assertEqual(ranked_bad[0].reroll_advice, "刷")

        # 尤里卡 is S+ -> 留
        matches_good = match_three_cards(["尤里卡", "夜狩", "迅捷如风"], self.repo.augments)
        ranked_good = recommend_three_cards(
            matches_good,
            guide=guide,
            active_playstyle=ap_decision,
            chosen_augments=[],
            round_index=2,
            all_augments=self.repo.augments,
            synergies=self.synergies,
        )
        self.assertTrue(ranked_good[0].is_recommended)
        self.assertEqual(ranked_good[0].reroll_advice, "留")

    def test_conflict_filtering_back_to_basics(self) -> None:
        guide = self.repo.get_guide("Karma")
        decision = infer_playstyle(guide, [], [])
        matches = match_three_cards(["终极刷新", "圣火", "量子计算"], self.repo.augments)
        ranked = recommend_three_cards(
            matches,
            guide=guide,
            active_playstyle=decision,
            chosen_augments=["返璞归真"],
            round_index=2,
            all_augments=self.repo.augments,
            synergies=self.synergies,
        )
        self.assertTrue(bool(ranked[0].conflict_note))
        self.assertFalse(ranked[0].is_recommended)
        self.assertEqual(ranked[0].reroll_advice, "刷")

    def test_bayesian_smoothing(self) -> None:
        # Tiny sample size shrinks strongly toward baseline (50.0)
        smoothed = bayesian_win_rate(raw_wr=80.0, games=10, baseline_wr=50.0, prior=300.0)
        self.assertLess(smoothed, 52.0)

    def test_stat_anvil_ad_to_ap_override(self) -> None:
        guide = self.repo.get_guide("Kaisa")
        ap_decision = infer_playstyle(guide, ["卢登的伙伴"], [])
        advices = recommend_stat_anvils(
            ["法术强度", "攻击力", "技能急速"],
            ap_decision,
            chosen_augments=["物理转魔法"],
        )
        rec = next(a for a in advices if a.is_recommended)
        self.assertEqual(rec.name, "攻击力")
        self.assertIn("物理转魔法", rec.reason)

    def test_four_card_augment_recommendation(self) -> None:
        guide = self.repo.get_guide("Lux")
        decision = infer_playstyle(guide, [], [])
        matches = match_three_cards(
            ["尤里卡", "无限循环往复", "扳机炼狱", "大法师"],
            self.repo.augments,
        )
        ranked = recommend_three_cards(
            matches,
            guide=guide,
            active_playstyle=decision,
            chosen_augments=[],
            round_index=1,
            all_augments=self.repo.augments,
            synergies=self.synergies,
        )
        self.assertEqual(len(ranked), 4)
        self.assertTrue(all(m.augment is not None for m in ranked))
        self.assertEqual(sum(1 for m in ranked if m.is_recommended), 1)


if __name__ == "__main__":
    unittest.main()
