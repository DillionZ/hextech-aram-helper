from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Sequence

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_DESC_PUNCT_RE = re.compile(r"[。，,.%：:]")
_PUNCT_STRIP_RE = re.compile(r"[\s·•\-_:：,，。!！?？()（）\[\]【】'\"]+")


@dataclass
class OcrItem:
    """Single OCR detection box with center coordinates and confidence score."""

    text: str
    cx: float
    cy: float
    score: float = 1.0


def _is_candidate_title(item: OcrItem) -> bool:
    if item.score < 0.5:
        return False
    text = item.text.strip()
    if not text or _DESC_PUNCT_RE.search(text):
        return False
    cjk_count = len(_CJK_RE.findall(text))
    if cjk_count < 2:
        return False
    norm_len = len(_PUNCT_STRIP_RE.sub("", text))
    return 2 <= norm_len <= 10


def extract_card_titles(items: Sequence[OcrItem], band_width: float) -> list[str]:
    """
    Partition OCR items across 3 horizontal columns and pick the top-most
    card title in each column.
    """
    if band_width <= 0:
        return ["", "", ""]

    col_width = band_width / 3.0
    columns: list[list[OcrItem]] = [[], [], []]
    for item in items:
        if not _is_candidate_title(item):
            continue
        col_idx = int(item.cx // col_width)
        col_idx = max(0, min(2, col_idx))
        columns[col_idx].append(item)

    titles: list[str] = []
    for col in columns:
        if not col:
            titles.append("")
        else:
            top_item = min(col, key=lambda x: x.cy)
            titles.append(top_item.text.strip())
    return titles
