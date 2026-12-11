from __future__ import annotations

from dataclasses import replace
from typing import Any, Sequence

from hextech_aram.models import (
    Augment,
    AugmentMatch,
    ChampionGuide,
    PlaystyleDecision,
    StatAnvilAdvice,
)

_TIER_SCORES = {
    "S+": 96.0,
    "S": 84.0,
    "A": 70.0,
    "B": 56.0,
    "C": 42.0,
    "D": 30.0,
}


def bayesian_win_rate(
    raw_wr: float,
    games: int,
    baseline_wr: float,
    prior: float = 300.0,
) -> float:
    """Shrink low-sample augment win rates toward the champion's baseline win rate."""
    g = max(0, int(games))
    return round((raw_wr * g + baseline_wr * prior) / (g + prior), 2)


def score_single_augment(
    aug: Augment,
    guide: ChampionGuide,
    active_playstyle: PlaystyleDecision | None,
    chosen_augments: Sequence[str],
    round_index: int,
    synergies: dict[str, Any],
    completed_items_count: int = 0,
) -> tuple[float, float, list[str], str, str]:
    """
    Compute context-aware score and effective win rate for a single augment.
    Returns (score, effective_wr, combo_notes, conflict_note, cheese_note).
    """
    chosen_set = set(chosen_augments)
    combo_notes: list[str] = []
    conflict_note = ""
    cheese_note = ""

    # 1. Conflict filtering
    for conflict in synergies.get("conflicts", []):
        if conflict.get("chosen") in chosen_set:
            ex_names = set(conflict.get("exclude_names", []))
            ex_tags = set(conflict.get("exclude_tags", []))
            if aug.name in ex_names or (ex_tags & set(aug.tags)):
                conflict_note = str(conflict.get("note", "与已选海克斯冲突"))
                return -999.0, 0.0, combo_notes, conflict_note, cheese_note

    # 2. Bayesian smoothed win rate + stage weight
    smoothed_wr = bayesian_win_rate(aug.win_rate, aug.sample_games, guide.win_rate)
    stage_mult = float(aug.stage_weights.get(str(round_index), 1.0))
    effective_wr = round(smoothed_wr * stage_mult, 2)

    # Prefer official Tencent 101 hero-specific tier when available
    hero_tier_info = guide.hero_augment_tiers.get(aug.name)
    if isinstance(hero_tier_info, dict) and hero_tier_info.get("tier"):
        tier_str = str(hero_tier_info["tier"]).upper()
        base_tier = _TIER_SCORES.get(tier_str, 56.0)
        rank_num = int(hero_tier_info.get("rank", 30))
        rank_bonus = max(0.0, 8.0 - rank_num * 0.35)
        score = base_tier + rank_bonus + (effective_wr - 50.0) * 1.8
    else:
        base_tier = _TIER_SCORES.get(aug.tier.upper(), 56.0)
        score = base_tier + (effective_wr - 50.0) * 2.5

    # Best-hero match bonus from Tencent 101 global rune rank
    if guide.champion_key and guide.champion_key in aug.best_heroes:
        score += 12.0
        effective_wr = round(effective_wr + 2.5, 2)

    # 3. Playstyle-aware tag synergy (only penalize when aug.tags is explicitly known & off-role)
    pref_tags = (
        list(active_playstyle.build.preferred_augment_tags)
        if active_playstyle and active_playstyle.build.preferred_augment_tags
        else list(guide.preferred_augment_tags)
    )
    if pref_tags and aug.tags:
        matched_tags = set(pref_tags) & set(aug.tags)
        if matched_tags:
            score += min(24.0, len(matched_tags) * 10.0)
            effective_wr = round(effective_wr + min(3.0, len(matched_tags) * 1.1), 2)
        elif "通用" not in aug.tags:
            score -= 14.0
            effective_wr = round(effective_wr - 2.8, 2)

    # 4. Combo synergy with already-chosen augments
    for combo in synergies.get("combos", []):
        pair = list(combo.get("pair", []))
        if len(pair) != 2 or aug.name not in pair:
            continue
        other = pair[1] if pair[0] == aug.name else pair[0]
        allowed_champs = combo.get("champions", [])
        if allowed_champs and guide.champion_id not in allowed_champs:
            continue
        if other in chosen_set:
            bonus = float(combo.get("bonus", 20.0))
            score += bonus
            effective_wr = round(effective_wr + bonus * 0.35, 2)
            combo_notes.append(str(combo.get("note", f"与「{other}」强力联动")))

    # 5. Cheese build detection (< 3 completed legendary items)
    if completed_items_count < 3:
        for cheese in synergies.get("cheese_builds", []):
            if cheese.get("champion") == guide.champion_id and cheese.get("augment") == aug.name:
                score += 26.0
                effective_wr = round(effective_wr + 6.5, 2)
                cheese_note = f"⚡ 可开启骚套路：{cheese.get('title', '')}"
                break

    return round(score, 2), effective_wr, combo_notes, conflict_note, cheese_note


def recommend_three_cards(
    matches: Sequence[AugmentMatch],
    guide: ChampionGuide,
    active_playstyle: PlaystyleDecision | None,
    chosen_augments: Sequence[str],
    round_index: int,
    all_augments: Sequence[Augment],
    synergies: dict[str, Any],
    completed_items_count: int = 0,
    rerolled_flags: Sequence[bool] = (False, False, False),
) -> list[AugmentMatch]:
    """
    Score 3 matched augment cards, pick the best option, and calculate
    same-rarity pool Reroll ("刷") vs Keep ("留") advice (>60% threshold).
    """
    chosen_set = set(chosen_augments)
    shown_names = {m.augment.name for m in matches if m.augment is not None}

    scored: list[AugmentMatch] = []
    for idx, m in enumerate(matches):
        if m.augment is None:
            scored.append(replace(m, is_recommended=False, reroll_advice="留", better_prob=0.0))
            continue

        aug = m.augment
        total_score, eff_wr, combo_notes, conflict_note, cheese_note = score_single_augment(
            aug=aug,
            guide=guide,
            active_playstyle=active_playstyle,
            chosen_augments=chosen_augments,
            round_index=round_index,
            synergies=synergies,
            completed_items_count=completed_items_count,
        )

        # Calculate probability of rolling a strictly better augment from the same-rarity pool
        same_rarity_pool = [
            pool_aug
            for pool_aug in all_augments
            if pool_aug.rarity == aug.rarity
            and pool_aug.name not in chosen_set
            and pool_aug.name not in shown_names
        ]
        better_prob = 0.0
        if same_rarity_pool:
            better_count = 0
            for cand in same_rarity_pool:
                cand_score, _, _, cand_conflict, _ = score_single_augment(
                    aug=cand,
                    guide=guide,
                    active_playstyle=active_playstyle,
                    chosen_augments=chosen_augments,
                    round_index=round_index,
                    synergies=synergies,
                    completed_items_count=completed_items_count,
                )
                if not cand_conflict and cand_score > total_score + 1.0:
                    better_count += 1
            better_prob = round(better_count / len(same_rarity_pool), 3)

        scored.append(
            replace(
                m,
                total_score=total_score,
                effective_win_rate=eff_wr,
                combo_notes=combo_notes,
                conflict_note=conflict_note,
                cheese_note=cheese_note,
                better_prob=better_prob,
                is_recommended=False,
            )
        )

    valid_indices = [
        i for i, item in enumerate(scored) if item.augment is not None and not item.conflict_note
    ]
    best_idx: int | None = None
    if valid_indices:
        best_idx = max(valid_indices, key=lambda i: (scored[i].total_score, scored[i].confidence))
        scored[best_idx].is_recommended = True

    for i, item in enumerate(scored):
        if item.augment is None:
            continue
        already_rerolled = rerolled_flags[i] if i < len(rerolled_flags) else False
        if already_rerolled:
            item.reroll_advice = "留"
        elif item.conflict_note:
            item.reroll_advice = "刷"
        elif i == best_idx:
            # Even the best of 3 should be rerolled if it's below champion baseline (or bottom tier) AND >60% chance of better
            if (item.effective_win_rate < guide.win_rate or item.better_prob >= 0.80) and item.better_prob > 0.60:
                item.reroll_advice = "刷"
            else:
                item.reroll_advice = "留"
        else:
            item.reroll_advice = "刷" if item.better_prob > 0.60 else "留"

    return scored


def recommend_stat_anvils(
    options: Sequence[str],
    active_playstyle: PlaystyleDecision | None,
    chosen_augments: Sequence[str],
) -> list[StatAnvilAdvice]:
    """Recommend which Stat Anvil shard (锻体碎片) to pick given playstyle & augments."""
    chosen_set = set(chosen_augments)
    pref_tags = set(active_playstyle.build.preferred_augment_tags) if active_playstyle else set()

    advices: list[StatAnvilAdvice] = []
    for raw_opt in options:
        opt = raw_opt.strip()
        if not opt:
            continue
        score = 50.0
        reasons: list[str] = []

        if "物理转魔法" in chosen_set and ("攻击力" in opt or "AD" in opt.upper()):
            score += 45.0
            reasons.append("已选「物理转魔法」，攻击力可转为高额法强，优先留！")
        elif "尤里卡" in chosen_set and ("法强" in opt or "法术强度" in opt):
            score += 35.0
            reasons.append("已选「尤里卡」，法强可同步转化为技能急速")
        elif "大法师" in chosen_set and ("急速" in opt or "技能急速" in opt):
            score += 35.0
            reasons.append("已选「大法师」，技能急速加快互刷成型")
        else:
            if ("法强" in opt or "法术强度" in opt or "法术穿透" in opt) and "法师" in pref_tags:
                score += 24.0
                reasons.append("契合法师输出流派")
            if ("攻速" in opt or "攻击速度" in opt or "暴击" in opt or "攻击力" in opt) and (
                {"射手", "攻速", "暴击"} & pref_tags
            ):
                score += 22.0
                reasons.append("契合普攻/暴击流派")
            if ("生命" in opt or "护甲" in opt or "魔抗" in opt or "双抗" in opt) and (
                {"坦克", "生命值"} & pref_tags
            ):
                score += 22.0
                reasons.append("契合前排承伤流派")
            if "急速" in opt and ("技能急速" in pref_tags or "辅助" in pref_tags):
                score += 20.0
                reasons.append("高通用性技能急速")

        advices.append(
            StatAnvilAdvice(
                name=opt,
                score=score,
                reason="；".join(reasons) if reasons else "通用过渡属性",
            )
        )

    if advices:
        best_i = max(range(len(advices)), key=lambda idx: advices[idx].score)
        advices[best_i].is_recommended = True
    return advices
