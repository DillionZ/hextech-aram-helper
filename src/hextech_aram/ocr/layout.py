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
    Partition OCR candidate titles into horizontal card clusters and pick the
    top-most title in each card.

    Supports both 3-card (3选1) and 4-card (4选1) Hextech layouts automatically,
    while preserving 3-slot positional alignment when <=2 cards are detected.
    """
    if band_width <= 0:
        return ["", "", ""]

    candidates = [item for item in items if _is_candidate_title(item)]
    if not candidates:
        return ["", "", ""]

    candidates.sort(key=lambda x: x.cx)
    cluster_gap = band_width * 0.08
    clusters: list[list[OcrItem]] = [[candidates[0]]]
    for item in candidates[1:]:
        if item.cx - clusters[-1][-1].cx > cluster_gap:
            clusters.append([item])
        else:
            clusters[-1].append(item)

    if len(clusters) >= 3:
        cluster_info: list[tuple[OcrItem, float]] = []
        for col in clusters:
            top_item = min(col, key=lambda x: x.cy)
            mean_cx = sum(x.cx for x in col) / len(col)
            cluster_info.append((top_item, mean_cx))

        if len(cluster_info) > 4:
            ys = sorted(info[0].cy for info in cluster_info)
            median_cy = ys[len(ys) // 2]
            cluster_info.sort(key=lambda info: (abs(info[0].cy - median_cy), -info[0].score))
            cluster_info = cluster_info[:4]
            cluster_info.sort(key=lambda info: info[1])

        return [info[0].text.strip() for info in cluster_info]

    col_width = band_width / 3.0
    columns: list[list[OcrItem]] = [[], [], []]
    for item in candidates:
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
