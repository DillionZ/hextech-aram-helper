from __future__ import annotations

import unittest

from hextech_aram.data.repository import DataRepository
from hextech_aram.engine.build_advisor import infer_playstyle, resolve_effective_build


class TestBuildAdvisor(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = DataRepository()
        self.synergies = self.repo.get_synergies()

    def test_kaisa_tentative_then_confirmed_onhit(self) -> None:
        guide = self.repo.get_guide("Kaisa")
        d0 = infer_playstyle(guide, [], [])
        self.assertEqual(d0.playstyle, "法术Poke流")
        self.assertFalse(d0.is_confirmed)

        d1 = infer_playstyle(guide, ["鬼索的狂暴之刃"], [])
        self.assertEqual(d1.playstyle, "攻速特效流")
        self.assertTrue(d1.is_confirmed)
        self.assertGreaterEqual(d1.confidence, 0.80)

    def test_weapon_of_destiny_guard_and_lock(self) -> None:
        guide = self.repo.get_guide("Graves")
        base = infer_playstyle(guide, [], [])

        # 0 legendary items -> triggers 巨蛇之牙 override
        eff0, lock0 = resolve_effective_build(guide, base, [], ["命运之武器"], self.synergies)
        self.assertEqual(lock0, "命运之武器")
        self.assertEqual(eff0.build.core_items[0], "巨蛇之牙")

        # Already bought a legendary item before getting 命运之武器 -> does not trigger
        eff1, lock1 = resolve_effective_build(guide, base, ["狂妄"], ["命运之武器"], self.synergies)
        self.assertIsNone(lock1)
        self.assertEqual(eff1.build.core_items[0], "狂妄")

    def test_ad_to_ap_kaisa_build_override(self) -> None:
        guide = self.repo.get_guide("Kaisa")
        base = infer_playstyle(guide, ["鬼索的狂暴之刃"], ["物理转魔法"])
        eff, lock = resolve_effective_build(
            guide, base, ["鬼索的狂暴之刃"], ["物理转魔法"], self.synergies
        )
        self.assertEqual(lock, "物理转魔法")
        self.assertEqual(eff.build.core_items, ["魔宗", "灭世者的死亡之帽", "影焰"])

    def test_ultimate_hydra_prerequisites(self) -> None:
        guide = self.repo.get_guide("Sett")
        base = infer_playstyle(guide, ["心之钢"], ["终极九头蛇"])
        eff, lock = resolve_effective_build(
            guide, base, ["心之钢"], ["终极九头蛇"], self.synergies
        )
        self.assertEqual(lock, "终极九头蛇")
        self.assertEqual(
            eff.build.prerequisite_items,
            ["巨型九头蛇", "贪欲九头蛇", "亵渎九头蛇"],
        )

    def test_cheese_build_trigger_and_3_item_guard(self) -> None:
        guide = self.repo.get_guide("Ashe")
        base = infer_playstyle(guide, [], ["大法师"])

        # < 3 completed items -> triggers 大法师无限大招流 + haste gap calculation
        eff, _ = resolve_effective_build(
            guide, base, ["残疫"], ["大法师"], self.synergies, current_ability_haste=65.0
        )
        self.assertEqual(eff.cheese_title, "大法师无限大招流")
        self.assertIn("还差 55 急速", eff.haste_gap_note)

        # >= 3 completed items -> does NOT force pivot to cheese build
        eff_late, _ = resolve_effective_build(
            guide,
            base,
            ["海妖杀手", "破败王者之刃", "卢安娜的飓风"],
            ["大法师"],
            self.synergies,
            current_ability_haste=130.0,
        )
        self.assertEqual(eff_late.cheese_title, "")
        self.assertIn("已达标成型", eff_late.haste_gap_note)


if __name__ == "__main__":
    unittest.main()
