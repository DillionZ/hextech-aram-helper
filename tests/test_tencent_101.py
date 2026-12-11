from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from hextech_aram.data.repository import DataRepository
from hextech_aram.data.tencent_101 import (
    parse_hero_detail_payload,
    parse_hero_rank_payload,
    parse_kiwi_augments,
    parse_rune_rank_payload,
)
from hextech_aram.engine.build_advisor import infer_playstyle
from hextech_aram.engine.recommender import score_single_augment
from hextech_aram.models import Augment, BuildPath, ChampionGuide
from hextech_aram.ocr.matcher import match_three_cards


class TestTencent101(unittest.TestCase):
    def test_parse_kiwi_augments(self) -> None:
        raw = [
            {
                "augmentID": 1001,
                "name_cn": "利刃华尔兹",
                "level": "kPrismatic",
                "tooltip": "获得<attention>利刃华尔兹</attention>。",
            },
            {
                "augmentID": 1002,
                "name_cn": "缩小引擎",
                "level": "kGold",
                "desc": "变小并获得急速。",
            },
        ]
        parsed = parse_kiwi_augments(raw)
        self.assertEqual(parsed["1001"]["rarity"], "prismatic")
        self.assertEqual(parsed["1001"]["description"], "获得利刃华尔兹。")
        self.assertEqual(parsed["1002"]["rarity"], "gold")

    def test_parse_rune_rank_payload(self) -> None:
        inner = {
            "dtstatdate": "20261210",
            "augmentlist": "1001_255_0.2103_68_0_0.5491_12_5_21,157#1002_255_0.1_140_0_0.4901_195_3_223",
        }
        payload = {"data": {"_fieldValues": {"R1": json.dumps(inner)}}}
        dt, stats = parse_rune_rank_payload(payload)
        self.assertEqual(dt, "20261210")
        self.assertAlmostEqual(stats["1001"]["win_rate"], 54.91)
        self.assertAlmostEqual(stats["1001"]["pick_rate"], 21.03)
        self.assertEqual(stats["1001"]["best_heroes"], ["21", "157"])

    def test_parse_hero_rank_payload(self) -> None:
        inner = {
            "listcollect": "4_1_上升1位_0.564_0.1187_2062,3075,1004#21_29_未变化_0.528_0.0614_1113,1373"
        }
        payload = {"data": {"_fieldValues": {"R2": json.dumps(inner)}}}
        ranks = parse_hero_rank_payload(payload)
        self.assertEqual(ranks["4"]["rank"], 1)
        self.assertAlmostEqual(ranks["4"]["win_rate"], 56.4)
        self.assertEqual(ranks["21"]["top_augment_ids"], ["1113", "1373"])

    def test_parse_hero_detail_payload(self) -> None:
        inner = {
            "dtstatdate": "20261210",
            "augment_json_irank": "255:1|21|1113|255|0.1754|S#2|21|1373|255|0.1424|D",
            "itemshoes": "3008$0.1471$0.5061#3158$0.2551$0.4909",
            "skill_json": json.dumps({"1": {"qwe": "1&3&2"}}),
            "itemcore_json": json.dumps(
                {
                    "1": {"itemcore": "2503&6653&4645", "winrate": 5320, "showrate": 1966},
                    "2": {"itemcore": "6676&3031&3036", "winrate": 5110, "showrate": 800},
                }
            ),
        }
        payload = {"data": {"_fieldValues": {"R3": json.dumps(inner)}}}
        items_by_id = {
            "3158": "明朗之靴",
            "2503": "黯炎火炬",
            "6653": "兰德里的折磨",
            "4645": "影焰",
            "6676": "收集者",
            "3031": "无尽之刃",
            "3036": "多米尼克领主的致意",
        }
        augs_by_id = {"1113": "利刃华尔兹", "1373": "物法皆修"}
        detail = parse_hero_detail_payload(payload, items_by_id, augs_by_id)
        self.assertEqual(detail["dtstatdate"], "20261210")
        self.assertEqual(detail["hero_augment_tiers"]["利刃华尔兹"]["tier"], "S")
        self.assertEqual(detail["top_augments"], ["利刃华尔兹"])
        self.assertEqual(detail["builds"][0]["core_items"], ["黯炎火炬", "兰德里的折磨", "影焰"])
        self.assertEqual(detail["builds"][0]["boots"], "明朗之靴")

    def test_recommender_uses_official_hero_tier_without_false_tag_penalty(self) -> None:
        guide = ChampionGuide(
            champion_key="21",
            champion_id="MissFortune",
            champion_name="赏金猎人",
            win_rate=52.8,
            builds=[BuildPath(playstyle="国服热门", preferred_augment_tags=["射手", "暴击"])],
            hero_augment_tiers={
                "利刃华尔兹": {"tier": "S", "rank": 1, "pick_rate": 17.5},
                "物法皆修": {"tier": "D", "rank": 40, "pick_rate": 2.1},
            },
        )
        decision = infer_playstyle(guide, [], [])
        aug_s = Augment(id="1113", name="利刃华尔兹", tier="S", rarity="prismatic", win_rate=55.0, tags=[])
        aug_d = Augment(id="1373", name="物法皆修", tier="B", rarity="prismatic", win_rate=48.0, tags=[])

        s_score, _, _, _, _ = score_single_augment(aug_s, guide, decision, [], 1, {})
        d_score, _, _, _, _ = score_single_augment(aug_d, guide, decision, [], 1, {})
        self.assertGreater(s_score, d_score + 40.0)

    def test_cold_start_loads_all_242_bundled_augments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = DataRepository(user_data_dir=Path(tmp))
            self.assertGreaterEqual(len(repo.champions), 170)
            self.assertGreaterEqual(len(repo.items), 600)
            self.assertGreaterEqual(len(repo.augments), 240)

            # Verify Garen (86) and 1-char title MasterYi ("易") resolve cleanly
            garen = repo.find_champion("86")
            self.assertIsNotNone(garen)
            assert garen is not None
            self.assertEqual(garen.id, "Garen")

            yi = repo.find_champion("易")
            self.assertIsNotNone(yi)
            assert yi is not None
            self.assertEqual(yi.id, "MasterYi")

            matches = match_three_cards(
                ["尖端发明家", "鼓声暴起低音轰鸣", "奥术公理"],
                repo.augments,
            )
            self.assertEqual(
                [m.augment.name if m.augment else None for m in matches],
                ["尖端发明家", "鼓声暴起 低音轰鸣", "奥术公理"],
            )

    def test_self_heals_numeric_item_ids_in_cached_hero_detail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            heroes_dir = tmp_path / "cache" / "heroes_101"
            heroes_dir.mkdir(parents=True, exist_ok=True)
            (heroes_dir / "86.json").write_text(
                json.dumps(
                    {
                        "dtstatdate": "20261210",
                        "hero_augment_tiers": {},
                        "top_augments": [],
                        "builds": [
                            {
                                "playstyle": "国服热门",
                                "win_rate": 52.0,
                                "core_items": ["3078", "3053"],
                                "situational_items": [],
                                "signature_items": ["3078"],
                                "boots": "3111",
                                "runes": "主E副Q",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            repo = DataRepository(user_data_dir=tmp_path)
            guide = repo.get_guide("86")
            self.assertFalse(any(x.isdigit() for x in guide.builds[0].core_items))
            self.assertFalse(guide.builds[0].boots.isdigit())


if __name__ == "__main__":
    unittest.main()
