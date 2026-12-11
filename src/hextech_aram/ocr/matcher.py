from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Sequence

from hextech_aram.models import Augment, AugmentMatch

_TIER_SCORES = {
    "S+": 100.0,
    "S": 85.0,
    "A": 70.0,
    "B": 55.0,
    "C": 40.0,
}

_CLEAN_RE = re.compile(r"[\s·•\-_:：,，。!！?？()（）\[\]【】'\"]+")


def normalize_cn_text(text: str) -> str:
    """Strip whitespace and punctuation for resilient Chinese OCR comparison."""
    return _CLEAN_RE.sub("", text).strip().lower()


def _similarity(query_norm: str, target_norm: str) -> float:
    if not query_norm or not target_norm:
        return 0.0
    if query_norm == target_norm:
        return 1.0
    if target_norm in query_norm:
        return 0.94
    if query_norm in target_norm and len(query_norm) >= 2:
        return 0.88
    seq_ratio = SequenceMatcher(None, query_norm, target_norm).ratio()
    overlap = len(set(query_norm) & set(target_norm)) / max(1, len(set(target_norm)))
    return max(seq_ratio, overlap * 0.85)


def match_augment_name(
    raw_lines: Sequence[str] | str,
    augments: Sequence[Augment],
    preferred_tags: Sequence[str] | None = None,
    min_confidence: float = 0.45,
) -> AugmentMatch:
    """Match OCR text lines from one card against known Hextech augments."""
    if isinstance(raw_lines, str):
        lines = [line.strip() for line in raw_lines.splitlines() if line.strip()]
    else:
        lines = [line.strip() for line in raw_lines if line and line.strip()]

    raw_text = " ".join(lines)
    if not lines or not augments:
        return AugmentMatch(raw_text=raw_text, augment=None, confidence=0.0)

    best_aug: Augment | None = None
    best_conf = 0.0

    # Check both individual lines (often the title line is cleanest) and joined text
    candidates = list(lines)
    if len(lines) > 1:
        candidates.append("".join(lines[:2]))
        candidates.append("".join(lines))

    for cand in candidates:
        cand_norm = normalize_cn_text(cand)
        if len(cand_norm) < 2:
            continue
        for aug in augments:
            aug_norm = normalize_cn_text(aug.name)
            score = _similarity(cand_norm, aug_norm)
            if score > best_conf:
                best_conf = score
                best_aug = aug

    if best_aug is None or best_conf < min_confidence:
        return AugmentMatch(raw_text=raw_text, augment=None, confidence=round(best_conf, 3))

    base_tier = _TIER_SCORES.get(best_aug.tier.upper(), 50.0)
    synergy = 0.0
    if preferred_tags:
        pref_set = set(preferred_tags)
        matched_tags = pref_set & set(best_aug.tags)
        synergy = min(30.0, len(matched_tags) * 12.0)

    return AugmentMatch(
        raw_text=raw_text,
        augment=best_aug,
        confidence=round(best_conf, 3),
        synergy_score=synergy,
        total_score=base_tier + synergy,
        is_recommended=False,
    )


def match_three_cards(
    cards_texts: Sequence[Sequence[str] | str],
    augments: Sequence[Augment],
    preferred_tags: Sequence[str] | None = None,
) -> list[AugmentMatch]:
    """Match 3 augment cards and mark the highest-scoring option as recommended."""
    matches = [
        match_augment_name(card_text, augments, preferred_tags=preferred_tags)
        for card_text in cards_texts
    ]
    valid_indices = [i for i, m in enumerate(matches) if m.augment is not None]
    if valid_indices:
        best_idx = max(valid_indices, key=lambda i: (matches[i].total_score, matches[i].confidence))
        matches[best_idx].is_recommended = True
    return matches
