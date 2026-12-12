from __future__ import annotations

import math
from dataclasses import replace
from typing import Any, Sequence

from hextech_aram.models import BuildPath, ChampionGuide, PlaystyleDecision

_NON_LEGENDARY_KEYWORDS = (
    "药水",
    "合剂",
    "靴",
    "鞋",
    "草鞋",
    "守望者",
    "守护者",
    "女神之泪",
    "长剑",
    "增幅典籍",
    "红水晶",
    "布甲",
    "抗魔斗篷",
    "短剑",
    "灵巧披风",
    "仙女护符",
    "治疗宝珠",
    "暴风之剑",
    "无用大棒",
    "反曲之弓",
    "十字镐",
    "锯齿短匕",
    "考尔菲德的战锤",
    "遗失的章节",
    "斑比的熔渣",
    "探索者的护臂",
    "幽魂面具",
    "吸血鬼节杖",
    "狂热",
    "耀光",
    "净蚀",
    "巨人腰带",
    "锁子甲",
    "负极斗篷",
    "燃烧宝石",
    "恶魔法典",
    "爆裂魔杖",
    "最后的轻语",
)


def count_completed_legendaries(
    purchased_items: Sequence[str],
    known_builds: Sequence[BuildPath] = (),
) -> int:
    """Count completed legendary/mythic items from purchased item names."""
    known_completed: set[str] = set()
    for b in known_builds:
        known_completed.update(b.core_items)
        known_completed.update(b.situational_items)
        known_completed.update(b.signature_items)
        known_completed.update(b.prerequisite_items)

    count = 0
    for item in purchased_items:
        name = item.strip()
        if not name:
            continue
        if name in known_completed:
            count += 1
            continue
        if any(kw in name for kw in _NON_LEGENDARY_KEYWORDS):
            continue
        # Treat remaining unrecognized non-starter items as completed if >= 3 chars
        if len(name) >= 3:
            count += 1
    return count


def infer_playstyle(
    guide: ChampionGuide,
    purchased_items: Sequence[str],
    chosen_augments: Sequence[str],
    manual_playstyle: str | None = None,
    matchup_bonuses: dict[str, tuple[float, str]] | None = None,
    augment_tags_by_name: dict[str, Sequence[str]] | None = None,
) -> PlaystyleDecision:
    """
    Infer current playstyle probabilistically from purchased items,
    chosen augments (using actual tags when available), and live matchup.
    """
    if not guide.builds:
        empty_build = BuildPath(playstyle="通用流")
        return PlaystyleDecision(
            playstyle=empty_build.playstyle,
            confidence=1.0,
            is_confirmed=True,
            build=empty_build,
        )

    if len(guide.builds) == 1:
        b = guide.builds[0]
        m_reason = matchup_bonuses.get(b.playstyle, (0.0, ""))[1] if matchup_bonuses else ""
        return PlaystyleDecision(
            playstyle=b.playstyle,
            confidence=1.0,
            is_confirmed=True,
            build=b,
            matchup_reason=m_reason,
        )

    if manual_playstyle:
        for b in guide.builds:
            if b.playstyle == manual_playstyle:
                return PlaystyleDecision(
                    playstyle=b.playstyle,
                    confidence=1.0,
                    is_confirmed=True,
                    build=b,
                )

    purchased_set = {i.strip() for i in purchased_items if i.strip()}
    completed_count = count_completed_legendaries(purchased_items, guide.builds)
    scores: list[float] = []
    for b in guide.builds:
        # Prior based on playstyle win rate
        score = (b.win_rate - 50.0) * 0.15

        sig_set = set(b.signature_items or b.core_items[:2])
        build_item_set = set(b.core_items) | set(b.situational_items) | sig_set

        for item in purchased_set:
            if item in sig_set:
                score += 4.0
            elif item in build_item_set:
                score += 2.2
            else:
                # Bought a legendary item belonging to another build of this champion
                other_items = set()
                for ob in guide.builds:
                    if ob is not b:
                        other_items.update(ob.signature_items or ob.core_items[:2])
                if item in other_items:
                    score -= 2.5

        # Chosen augments steering playstyle
        if chosen_augments and b.preferred_augment_tags:
            pref_tag_set = set(b.preferred_augment_tags)
            for aug_name in chosen_augments:
                if augment_tags_by_name and aug_name in augment_tags_by_name:
                    matched_tags = pref_tag_set & set(augment_tags_by_name[aug_name])
                    score += min(2.4, len(matched_tags) * 1.4)
                else:
                    if "法" in aug_name and "法师" in pref_tag_set:
                        score += 0.8
                    if ("攻速" in aug_name or "双刀" in aug_name) and "攻速" in pref_tag_set:
                        score += 0.8

        # Early-game matchup composition steering (before player commits to >=2 legendaries)
        if matchup_bonuses and completed_count < 2 and b.playstyle in matchup_bonuses:
            score += matchup_bonuses[b.playstyle][0]

        scores.append(score)

    max_s = max(scores)
    exps = [math.exp(min(20.0, s - max_s)) for s in scores]
    total_exp = sum(exps) or 1.0
    probs = [e / total_exp for e in exps]

    best_idx = max(range(len(guide.builds)), key=lambda i: probs[i])
    best_prob = probs[best_idx]
    best_build = guide.builds[best_idx]
    m_reason = ""
    if matchup_bonuses and completed_count < 2 and best_build.playstyle in matchup_bonuses:
        m_reason = matchup_bonuses[best_build.playstyle][1]

    return PlaystyleDecision(
        playstyle=best_build.playstyle,
        confidence=round(best_prob, 3),
        is_confirmed=(best_prob >= 0.80),
        build=best_build,
        matchup_reason=m_reason,
    )


def resolve_effective_build(
    guide: ChampionGuide,
    decision: PlaystyleDecision,
    purchased_items: Sequence[str],
    chosen_augments: Sequence[str],
    synergies: dict[str, Any],
    locked_override: str | None = None,
    current_ability_haste: float = 0.0,
) -> tuple[PlaystyleDecision, str | None]:
    """
    Apply cheese builds (< 3 completed items) or locked item-override augments
    (first triggered override sticks), and compute Archmage haste gap if active.
    """
    completed_count = count_completed_legendaries(purchased_items, guide.builds)
    chosen_set = set(chosen_augments)
    active_decision = replace(decision, build=replace(decision.build))

    # 1. Check Archmage ("大法师") ability haste loop gap
    if "大法师" in chosen_set:
        target_ah = 120.0 if guide.champion_id in {"Ashe", "MissFortune"} else 100.0
        if current_ability_haste >= target_ah:
            active_decision.haste_gap_note = (
                f"大法师互刷：当前急速 {int(current_ability_haste)}，已达标成型！"
            )
        else:
            gap = int(round(target_ah - current_ability_haste))
            active_decision.haste_gap_note = (
                f"大法师互刷：当前急速 {int(current_ability_haste)}，还差 {gap} 急速成型（目标 {int(target_ah)}）"
            )

    # 2. Check cheese builds (only if < 3 completed legendary items)
    for cheese in synergies.get("cheese_builds", []):
        if cheese.get("champion") != guide.champion_id:
            continue
        req_aug = cheese.get("augment", "")
        max_items = int(cheese.get("max_completed_items", 2))
        if req_aug in chosen_set and completed_count <= max_items:
            cheese_build = BuildPath(
                playstyle=str(cheese.get("title", active_decision.playstyle)),
                core_items=list(cheese.get("core_items", active_decision.build.core_items)),
                situational_items=list(cheese.get("situational_items", active_decision.build.situational_items)),
                boots=str(cheese.get("boots", active_decision.build.boots)),
                runes=str(cheese.get("runes", active_decision.build.runes)),
                win_rate=active_decision.build.win_rate,
                signature_items=list(cheese.get("core_items", [])[:2]),
                preferred_augment_tags=list(cheese.get("preferred_augment_tags", [])),
            )
            active_decision.playstyle = cheese_build.playstyle
            active_decision.is_confirmed = True
            active_decision.confidence = 1.0
            active_decision.build = cheese_build
            active_decision.cheese_title = str(cheese.get("title", ""))
            active_decision.cheese_desc = str(cheese.get("desc", ""))
            return active_decision, locked_override

    # 3. Check item-override augments (lock-in rule: first override wins and never thrashes)
    overrides_cfg = synergies.get("item_overrides", {})
    selected_override = locked_override

    if selected_override is None:
        for aug_name in chosen_augments:
            rule = overrides_cfg.get(aug_name)
            if not isinstance(rule, dict):
                continue
            max_leg = int(rule.get("max_legendary_items", 99))
            if completed_count <= max_leg:
                selected_override = aug_name
                break

    if selected_override and selected_override in overrides_cfg:
        rule = overrides_cfg[selected_override]
        champ_override = rule.get("by_champion", {}).get(guide.champion_id)
        role_override = None
        if champ_override is None:
            for role in guide.role_tags:
                if role in rule.get("by_role", {}):
                    role_override = rule["by_role"][role]
                    break
        patch = champ_override or role_override or {}

        new_build = replace(active_decision.build)
        if "core_items" in patch:
            new_build.core_items = list(patch["core_items"])
        elif "replace_first" in patch and new_build.core_items:
            new_build.core_items = [str(patch["replace_first"])] + list(new_build.core_items[1:])
        if "situational_items" in patch:
            new_build.situational_items = list(patch["situational_items"])
        if "boots" in patch:
            new_build.boots = str(patch["boots"])
        if "prerequisite_items" in rule:
            new_build.prerequisite_items = list(rule["prerequisite_items"])

        active_decision.build = new_build
        active_decision.override_reason = str(rule.get("reason", f"已触发「{selected_override}」换装方案"))

    return active_decision, selected_override
