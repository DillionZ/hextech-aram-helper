from __future__ import annotations

import unittest

from hextech_aram.ocr.layout import OcrItem, extract_card_titles


class TestOcrLayout(unittest.TestCase):
    def test_extracts_three_card_titles_and_ignores_tags_and_descriptions(self) -> None:
        band_width = 1200.0
        items = [
            # Column 1 (0..400): 超凡邪恶
            OcrItem(text="超凡邪恶", cx=200.0, cy=140.0, score=0.98),
            OcrItem(text="伤害", cx=200.0, cy=175.0, score=0.95),
            OcrItem(text="在你用技能对敌人造成伤害时永久获得1法术强度。", cx=200.0, cy=240.0, score=0.96),
            # Column 2 (400..800): 缩小引擎 (with [Q] icon label above it)
            OcrItem(text="[Q]", cx=600.0, cy=90.0, score=0.92),
            OcrItem(text="缩小引擎", cx=600.0, cy=142.0, score=0.99),
            OcrItem(text="功能", cx=575.0, cy=175.0, score=0.94),
            OcrItem(text="速度", cx=625.0, cy=175.0, score=0.94),
            OcrItem(text="参与击杀后会让你变小并且获得技能急速和移动速度。", cx=600.0, cy=245.0, score=0.97),
            # Column 3 (800..1200): 急急小子
            OcrItem(text="急急小子", cx=1000.0, cy=141.0, score=0.98),
            OcrItem(text="速度", cx=1000.0, cy=175.0, score=0.96),
            OcrItem(text="获得移动速度，相当于你的70%技能急速。", cx=1000.0, cy=242.0, score=0.96),
        ]
        titles = extract_card_titles(items, band_width=band_width)
        self.assertEqual(titles, ["超凡邪恶", "缩小引擎", "急急小子"])

    def test_empty_column_returns_empty_string(self) -> None:
        items = [
            OcrItem(text="尤里卡", cx=180.0, cy=120.0, score=0.98),
            OcrItem(text="圣火", cx=980.0, cy=120.0, score=0.98),
        ]
        titles = extract_card_titles(items, band_width=1200.0)
        self.assertEqual(titles, ["尤里卡", "", "圣火"])

    def test_extracts_four_card_titles(self) -> None:
        band_width = 1200.0
        items = [
            OcrItem(text="尤里卡", cx=168.0, cy=140.0, score=0.98),
            OcrItem(text="功能", cx=168.0, cy=175.0, score=0.95),
            OcrItem(text="获得相当于30%法术强度的技能急速。", cx=168.0, cy=240.0, score=0.96),
            OcrItem(text="无限循环往复", cx=456.0, cy=142.0, score=0.99),
            OcrItem(text="功能", cx=456.0, cy=175.0, score=0.95),
            OcrItem(text="获得60技能急速，外加每次参与击杀3技能急速。", cx=456.0, cy=242.0, score=0.96),
            OcrItem(text="扳机炼狱", cx=744.0, cy=141.0, score=0.98),
            OcrItem(text="伤害", cx=744.0, cy=175.0, score=0.95),
            OcrItem(text="获得爆裂本色，在你达到S评价等级时，自动使用炼狱扳机。", cx=744.0, cy=245.0, score=0.96),
            OcrItem(text="大法师", cx=1032.0, cy=140.0, score=0.99),
            OcrItem(text="功能", cx=1032.0, cy=175.0, score=0.95),
            OcrItem(text="施放一个技能会返还另一个随机技能的花费。", cx=1032.0, cy=243.0, score=0.96),
        ]
        titles = extract_card_titles(items, band_width=band_width)
        self.assertEqual(titles, ["尤里卡", "无限循环往复", "扳机炼狱", "大法师"])

    def test_more_than_four_clusters_keeps_main_title_row(self) -> None:
        band_width = 1200.0
        items = [
            OcrItem(text="尤里卡", cx=168.0, cy=140.0, score=0.98),
            OcrItem(text="无限循环往复", cx=456.0, cy=142.0, score=0.99),
            OcrItem(text="玩家名字", cx=600.0, cy=40.0, score=0.80),
            OcrItem(text="扳机炼狱", cx=744.0, cy=141.0, score=0.98),
            OcrItem(text="大法师", cx=1032.0, cy=140.0, score=0.99),
        ]
        titles = extract_card_titles(items, band_width=band_width)
        self.assertEqual(titles, ["尤里卡", "无限循环往复", "扳机炼狱", "大法师"])


if __name__ == "__main__":
    unittest.main()
