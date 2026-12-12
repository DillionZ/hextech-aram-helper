from __future__ import annotations

import unittest

from hextech_aram.data.repository import DataRepository
from hextech_aram.engine.build_advisor import infer_playstyle
from hextech_aram.engine.matchup_advisor import (
    analyze_matchup,
    classify_build_archetype,
    score_playstyles_for_matchup,
)
from hextech_aram.lcu.client import parse_live_game_snapshot
from hextech_aram.models import LivePlayerInfo


class TestMatchupAdvisor(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = DataRepository()

    def test_parse_live_game_snapshot_splits_enemies_and_allies(self) -> None:
        payload = {
            "activePlayer": {
                "summonerName": "我方玩家#1234",
                "championStats": {"abilityHaste": 45.0},
            },
            "gameData": {"gameTime": 620.0},
            "allPlayers": [
                {
                    "summonerName": "我方玩家#1234",
                    "championName": "卡莎",
                    "team": "ORDER",
                    "items": [{"displayName": "鬼索的狂暴之刃"}],
                    "scores": {"kills": 5, "deaths": 2, "assists": 7},
                },
                {
                    "summonerName": "队友A",
                    "championName": "拉克丝",
                    "team": "ORDER",
                    "items": [{"displayName": "卢登的伙伴"}],
                },
                {
                    "summonerName": "敌方蒙多",
                    "championName": "祖安狂人",
                    "team": "CHAOS",
                    "items": [{"displayName": "心之钢"}, {"displayName": "振奋铠甲"}],
                },
                {
                    "summonerName": "敌方奶妈",
                    "championName": "众星之子",
                    "team": "CHAOS",
                    "items": [{"displayName": "月石再生器"}],
                },
            ],
        }
        champ, items, gtime, haste, enemies, allies = parse_live_game_snapshot(payload)
        self.assertEqual(champ, "卡莎")
        self.assertEqual(items, ["鬼索的狂暴之刃"])
        self.assertEqual(gtime, 620.0)
        self.assertEqual(haste, 45.0)
        self.assertEqual(len(allies), 1)
        self.assertEqual(allies[0].champion_name, "拉克丝")
        self.assertEqual(len(enemies), 2)
        self.assertEqual(enemies[0].items, ["心之钢", "振奋铠甲"])

    def test_classify_build_archetype(self) -> None:
        arch, label, _ = classify_build_archetype(["兰德里的折磨", "瑞莱的冰晶节杖", "莫雷洛秘典"])
        self.assertEqual(arch, "ap_burn")
        self.assertIn("灼烧", label)

        arch2, label2, _ = classify_build_archetype(["鬼索的狂暴之刃", "破败王者之刃", "海妖杀手"])
        self.assertEqual(arch2, "ad_onhit")
        self.assertIn("特效", label2)

    def test_enemy_healing_and_armor_inserts_antiheal_and_marks_purchased(self) -> None:
        guide = self.repo.get_guide("Kaisa")
        onhit_build = next(b for b in guide.builds if "攻速" in b.playstyle or "特效" in b.playstyle)
        enemies = [
            LivePlayerInfo(champion_name="祖安狂人", items=["心之钢", "荆棘之甲"]),
            LivePlayerInfo(champion_name="众星之子", items=["月石再生器"]),
            LivePlayerInfo(champion_name="暗裔剑魔", items=["焚天", "死亡之舞"]),
            LivePlayerInfo(champion_name="德莱文", items=["饮血剑"]),
            LivePlayerInfo(champion_name="诺克萨斯之手", items=["兰顿之兆"]),
        ]
        purchased = [onhit_build.core_items[0]]
        advice = analyze_matchup(
            guide,
            onhit_build,
            purchased_items=purchased,
            enemies=enemies,
            allies=[],
            find_champion_fn=self.repo.find_champion,
        )
        names = [s.item_name for s in advice.ordered_steps]
        self.assertIn("凡性的提醒", names)
        self.assertEqual(advice.ordered_steps[0].status, "已出")
        self.assertEqual(advice.ordered_steps[1].status, "下一步")
        self.assertEqual(advice.next_item, advice.ordered_steps[1].item_name)

    def test_dynamic_boots_switch_for_all_ad_and_all_ap(self) -> None:
        guide = self.repo.get_guide("Lux")
        build = guide.builds[0]
        ad_enemies = [
            LivePlayerInfo(champion_name="凯特琳", items=["无尽之刃"]),
            LivePlayerInfo(champion_name="金克丝", items=["海妖杀手"]),
            LivePlayerInfo(champion_name="劫", items=["幽梦之灵"]),
            LivePlayerInfo(champion_name="亚索", items=["无尽之刃"]),
            LivePlayerInfo(champion_name="泰达米尔", items=["幻影之舞"]),
        ]
        ad_advice = analyze_matchup(
            guide, build, [], ad_enemies, [], find_champion_fn=self.repo.find_champion
        )
        self.assertEqual(ad_advice.recommended_boots, "铁板靴")

        ap_enemies = [
            LivePlayerInfo(champion_name="莫甘娜", items=["兰德里的折磨"]),
            LivePlayerInfo(champion_name="拉克丝", items=["卢登的伙伴"]),
            LivePlayerInfo(champion_name="泽拉斯", items=["卢登的伙伴"]),
            LivePlayerInfo(champion_name="维迦", items=["灭世者的死亡之帽"]),
            LivePlayerInfo(champion_name="丽桑卓", items=["中娅沙漏"]),
        ]
        ap_advice = analyze_matchup(
            guide, build, [], ap_enemies, [], find_champion_fn=self.repo.find_champion
        )
        self.assertEqual(ap_advice.recommended_boots, "水银之靴")

    def test_dynamic_playstyle_switches_based_on_live_matchup(self) -> None:
        guide = self.repo.get_guide("Kaisa")
        # Team has 4 AD allies -> should steer Kai'Sa toward AP poke/burst
        all_ad_allies = [
            LivePlayerInfo(champion_name="凯特琳", items=["无尽之刃"]),
            LivePlayerInfo(champion_name="劫", items=["幽梦之灵"]),
            LivePlayerInfo(champion_name="盖伦", items=["挺进破坏者"]),
            LivePlayerInfo(champion_name="德莱文", items=["饮血剑"]),
        ]
        squishy_enemies = [
            LivePlayerInfo(champion_name="泽拉斯"),
            LivePlayerInfo(champion_name="金克丝"),
            LivePlayerInfo(champion_name="拉克丝"),
            LivePlayerInfo(champion_name="娜美"),
            LivePlayerInfo(champion_name="伊泽瑞尔"),
        ]
        bonuses = score_playstyles_for_matchup(
            guide, squishy_enemies, all_ad_allies, find_champion_fn=self.repo.find_champion
        )
        decision = infer_playstyle(guide, [], [], matchup_bonuses=bonuses)
        self.assertTrue("AP" in decision.playstyle or "法术" in decision.playstyle)
        self.assertTrue(bool(decision.matchup_reason))


if __name__ == "__main__":
    unittest.main()
