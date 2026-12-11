from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from hextech_aram.data.repository import DataRepository


class TestDataRepository(unittest.TestCase):
    def test_search_champion_by_alias_and_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = DataRepository(user_data_dir=Path(tmp))
            ez = repo.find_champion("EZ")
            self.assertIsNotNone(ez)
            assert ez is not None
            self.assertEqual(ez.id, "Ezreal")

            lux = repo.find_champion("99")
            self.assertIsNotNone(lux)
            assert lux is not None
            self.assertEqual(lux.id, "Lux")

    def test_custom_guide_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            user_dir = Path(tmp)
            custom = {
                "champions": {
                    "Lux": {
                        "key": "99",
                        "name": "光辉女郎",
                        "builds": [
                            {
                                "playstyle": "自定义测试流派",
                                "core_items": ["灭世者的死亡之帽"],
                                "situational_items": [],
                                "boots": "法师之靴",
                                "runes": "奥术彗星",
                            }
                        ],
                        "preferred_augment_tags": ["法师"],
                        "top_augments": ["尤里卡"],
                        "tips": ["自定义提示"],
                    }
                }
            }
            (user_dir / "custom_guides.json").write_text(json.dumps(custom, ensure_ascii=False), encoding="utf-8")
            repo = DataRepository(user_data_dir=user_dir)
            guide = repo.get_guide("Lux")
            self.assertFalse(guide.is_fallback)
            self.assertEqual(guide.builds[0].playstyle, "自定义测试流派")

    def test_fallback_template_for_unknown_champion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = DataRepository(user_data_dir=Path(tmp))
            guide = repo.get_guide("UnknownChampXYZ")
            self.assertTrue(guide.is_fallback)
            self.assertTrue(len(guide.builds) >= 1)

    def test_remote_cache_override_and_custom_priority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            user_dir = Path(tmp)
            cache_dir = user_dir / "cache"
            cache_dir.mkdir(parents=True, exist_ok=True)
            (cache_dir / "guides.json").write_text(
                json.dumps(
                    {
                        "champions": {
                            "Lux": {
                                "key": "99",
                                "name": "光辉女郎",
                                "builds": [{"playstyle": "远程缓存流", "core_items": ["卢登的伙伴"]}],
                            }
                        }
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (cache_dir / "synergies.json").write_text(
                json.dumps({"combos": [{"pair": ["测试A", "测试B"], "bonus": 10.0, "note": "ok"}]}),
                encoding="utf-8",
            )
            repo = DataRepository(user_data_dir=user_dir)
            self.assertEqual(repo.get_guide("Lux").builds[0].playstyle, "远程缓存流")
            self.assertEqual(repo.get_synergies()["combos"][0]["pair"], ["测试A", "测试B"])

            # custom_guides.json still takes highest priority over cache/guides.json
            (user_dir / "custom_guides.json").write_text(
                json.dumps(
                    {
                        "champions": {
                            "Lux": {
                                "key": "99",
                                "name": "光辉女郎",
                                "builds": [{"playstyle": "用户最高优先级流", "core_items": ["帽子"]}],
                            }
                        }
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            repo.reload()
            self.assertEqual(repo.get_guide("Lux").builds[0].playstyle, "用户最高优先级流")


if __name__ == "__main__":
    unittest.main()
