from __future__ import annotations

from typing import Callable, Sequence

from hextech_aram.models import (
    BuildPath,
    BuildStep,
    Champion,
    ChampionGuide,
    LivePlayerInfo,
    MatchupAdvice,
)

# ── Archetype Classification ─────────────────────────────────────────────────

_AP_BURN_ITEMS = {
    "兰德里的折磨",
    "黯炎火炬",
    "瑞莱的冰晶节杖",
    "峡谷制造者",
}
_AP_BURST_ITEMS = {
    "卢登的伙伴",
    "影焰",
    "灭世者的死亡之帽",
    "风暴狂涌",
    "视界专注",
    "恶意",
    "大天使之杖",
    "炽天使之拥",
    "巫妖之祸",
    "纳什之牙",
    "海克斯科技火箭腰带",
}
_AD_ONHIT_ITEMS = {
    "鬼索的狂暴之刃",
    "破败王者之刃",
    "海妖杀手",
    "智慧末刃",
    "界弓",
    "卢安娜的飓风",
    "斯塔缇克电刃",
}
_AD_LETHALITY_ITEMS = {
    "幽梦之灵",
    "收集者",
    "公理圆弧",
    "夜之锋刃",
    "机会",
    "亵渎九头蛇",
    "星蚀",
    "赛瑞尔达的怨恨",
    "巨蛇之牙",
    "傲慢",
    "感电三轮刃",
}
_AD_CRIT_ITEMS = {
    "无尽之刃",
    "幻影之舞",
    "疾射火炮",
    "育恩塔尔荒野箭",
    "夺萃之镰",
    "多米尼克领主的致意",
    "凡性的提醒",
    "饮血剑",
    "不朽盾弓",
}
_TANK_ITEMS = {
    "心之钢",
    "日炎圣盾",
    "璀璨回响",
    "无终恨意",
    "兰顿之兆",
    "冰霜之心",
    "荆棘之甲",
    "自然之力",
    "振奋铠甲",
    "败魔",
    "狂徒铠甲",
    "冰脉护手",
    "深渊面具",
    "千变者贾修",
}
_BRUISER_ITEMS = {
    "焚天",
    "斯特拉克的挑战护手",
    "死亡之舞",
    "挺进破坏者",
    "黑色切割者",
    "三相之力",
    "朔极之矛",
    "贪欲九头蛇",
    "巨型九头蛇",
    "玛莫提乌斯之噬",
    "海克斯实验型装甲",
}
_SUPPORT_ITEMS = {
    "月石再生器",
    "海利亚的回响",
    "流水法杖",
    "炽热香炉",
    "救赎",
    "米凯尔的祝福",
    "帝国指令",
    "黎明核心",
}

_ARCHETYPE_META: dict[str, tuple[str, list[str]]] = {
    "ap_burn": ("AP持续灼烧流", ["法师", "技能急速", "消耗"]),
    "ap_burst": ("AP爆发消耗流", ["法师", "爆发", "技能急速"]),
    "ad_onhit": ("攻速特效流", ["射手", "攻速", "普攻"]),
    "ad_lethality": ("穿甲爆发流", ["刺客", "穿甲", "爆发"]),
    "ad_crit": ("暴击射手流", ["射手", "暴击", "普攻"]),
    "tank": ("坦度前排流", ["坦克", "生命值", "护甲"]),
    "bruiser": ("重装战士流", ["战士", "生命值", "技能急速"]),
    "support": ("辅助增益流", ["辅助", "护盾", "治疗", "技能急速"]),
}


def classify_build_archetype(
    core_items: Sequence[str],
    role_tags: Sequence[str] = (),
) -> tuple[str, str, list[str]]:
    """
    Classify a build into `(archetype_key, chinese_label, preferred_augment_tags)`
    from its item names and fallback champion role_tags.
    """
    item_set = {str(x).strip() for x in core_items if str(x).strip()}
    counts = {
        "ap_burn": len(item_set & _AP_BURN_ITEMS),
        "ap_burst": len(item_set & _AP_BURST_ITEMS),
        "ad_onhit": len(item_set & _AD_ONHIT_ITEMS),
        "ad_lethality": len(item_set & _AD_LETHALITY_ITEMS),
        "ad_crit": len(item_set & _AD_CRIT_ITEMS),
        "tank": len(item_set & _TANK_ITEMS),
        "bruiser": len(item_set & _BRUISER_ITEMS),
        "support": len(item_set & _SUPPORT_ITEMS),
    }

    best_key = max(counts, key=lambda k: counts[k])
    if counts[best_key] > 0:
        # Tie-breaker: if burn + burst both present and burn >= 1, prefer ap_burn when >=2 AP items
        if best_key == "ap_burst" and counts["ap_burn"] >= 1 and counts["ap_burn"] >= counts["ap_burst"]:
            best_key = "ap_burn"
        label, tags = _ARCHETYPE_META[best_key]
        return best_key, label, list(tags)

    role_set = set(role_tags)
    if "Tank" in role_set:
        label, tags = _ARCHETYPE_META["tank"]
        return "tank", label, list(tags)
    if "Support" in role_set and "Mage" not in role_set:
        label, tags = _ARCHETYPE_META["support"]
        return "support", label, list(tags)
    if "Marksman" in role_set:
        label, tags = _ARCHETYPE_META["ad_crit"]
        return "ad_crit", label, list(tags)
    if "Assassin" in role_set:
        label, tags = _ARCHETYPE_META["ad_lethality"]
        return "ad_lethality", label, list(tags)
    if "Fighter" in role_set:
        label, tags = _ARCHETYPE_META["bruiser"]
        return "bruiser", label, list(tags)

    label, tags = _ARCHETYPE_META["ap_burst"]
    return "ap_burst", label, list(tags)


# ── Threat & Composition Analysis ────────────────────────────────────────────

_ARMOR_ITEMS = {
    "荆棘之甲",
    "兰顿之兆",
    "冰霜之心",
    "日炎圣盾",
    "无终恨意",
    "冰脉护手",
    "铁板靴",
    "锁子甲",
    "棘刺背心",
    "守护天使",
    "死亡之舞",
    "中娅沙漏",
    "千变者贾修",
}
_MR_ITEMS = {
    "自然之力",
    "振奋铠甲",
    "败魔",
    "璀璨回响",
    "深渊面具",
    "水银之靴",
    "智慧末刃",
    "玛莫提乌斯之噬",
    "女妖面纱",
    "负极斗篷",
    "千变者贾修",
}
_HEAL_CHAMPIONS = {
    "Aatrox",
    "DrMundo",
    "Soraka",
    "Vladimir",
    "Swain",
    "Warwick",
    "Sylas",
    "Briar",
    "Yuumi",
    "Zac",
    "Maokai",
    "Volibear",
    "Illaoi",
    "Fiora",
    "Kayn",
    "Hecarim",
    "Sona",
    "Nami",
    "Milio",
}
_HEAL_ITEMS = {
    "饮血剑",
    "破败王者之刃",
    "贪欲九头蛇",
    "峡谷制造者",
    "月石再生器",
    "振奋铠甲",
    "焚天",
    "救赎",
    "海克斯科技枪刃",
}
_SHIELD_CHAMPIONS = {
    "Lulu",
    "Janna",
    "Karma",
    "Orianna",
    "Lux",
    "Seraphine",
    "TahmKench",
    "Sett",
    "Mordekaiser",
    "Ivern",
    "Shen",
    "Riven",
    "Vi",
    "Yone",
    "Yasuo",
    "Nautilus",
}
_SHIELD_ITEMS = {
    "斯特拉克的挑战护手",
    "钢铁烈阳之匣",
    "炽天使之拥",
    "玛莫提乌斯之噬",
    "不朽盾弓",
    "星蚀",
}
_CC_CHAMPIONS = {
    "Morgana",
    "Leona",
    "Nautilus",
    "Alistar",
    "Ashe",
    "Lissandra",
    "Lux",
    "Amumu",
    "Maokai",
    "Sejuani",
    "Thresh",
    "Rell",
    "Braum",
    "Fiddlesticks",
    "Malzahar",
    "TwistedFate",
    "Veigar",
    "Zyra",
    "Seraphine",
    "Neeko",
}

_AD_ITEMS = _AD_ONHIT_ITEMS | _AD_LETHALITY_ITEMS | _AD_CRIT_ITEMS | _BRUISER_ITEMS
_AP_ITEMS = _AP_BURN_ITEMS | _AP_BURST_ITEMS | _SUPPORT_ITEMS


def _resolve_champ(
    name: str,
    find_champion_fn: Callable[[str], Champion | None] | None,
) -> Champion | None:
    if find_champion_fn is None or not name:
        return None
    return find_champion_fn(name)


def _summarize_team_threats(
    players: Sequence[LivePlayerInfo],
    find_champion_fn: Callable[[str], Champion | None] | None,
) -> dict[str, int]:
    stats = {
        "tank_count": 0,
        "squishy_count": 0,
        "armor_items": 0,
        "mr_items": 0,
        "heal_sources": 0,
        "shield_sources": 0,
        "ad_threats": 0,
        "ap_threats": 0,
        "marksman_count": 0,
        "assassin_count": 0,
        "cc_threats": 0,
    }
    for p in players:
        champ = _resolve_champ(p.champion_name, find_champion_fn)
        tags = set(champ.tags) if champ else set()
        cid = champ.id if champ else p.champion_name
        item_set = {it.strip() for it in p.items if it.strip()}

        armor_n = len(item_set & _ARMOR_ITEMS)
        mr_n = len(item_set & _MR_ITEMS)
        tank_item_n = len(item_set & _TANK_ITEMS)
        ad_n = len(item_set & _AD_ITEMS)
        ap_n = len(item_set & _AP_ITEMS)

        stats["armor_items"] += armor_n
        stats["mr_items"] += mr_n

        is_tank = "Tank" in tags or tank_item_n >= 2
        if is_tank:
            stats["tank_count"] += 1
        elif "Fighter" not in tags and tank_item_n == 0:
            stats["squishy_count"] += 1

        if cid in _HEAL_CHAMPIONS or (item_set & _HEAL_ITEMS):
            stats["heal_sources"] += 1
        if cid in _SHIELD_CHAMPIONS or (item_set & _SHIELD_ITEMS):
            stats["shield_sources"] += 1
        if cid in _CC_CHAMPIONS:
            stats["cc_threats"] += 1

        if "Marksman" in tags:
            stats["marksman_count"] += 1
        if "Assassin" in tags:
            stats["assassin_count"] += 1

        if ap_n > ad_n or ("Mage" in tags or "Support" in tags) and ad_n == 0:
            stats["ap_threats"] += 1
        elif ad_n > 0 or (tags & {"Marksman", "Assassin", "Fighter"}):
            stats["ad_threats"] += 1

    return stats


def score_playstyles_for_matchup(
    guide: ChampionGuide,
    enemies: Sequence[LivePlayerInfo],
    allies: Sequence[LivePlayerInfo],
    find_champion_fn: Callable[[str], Champion | None] | None = None,
) -> dict[str, tuple[float, str]]:
    """
    Score each BuildPath in `guide.builds` for live enemy/ally compositions.
    Returns `{playstyle_name: (score_delta, reason)}`.
    """
    if not enemies and not allies:
        return {}

    enemy_stats = _summarize_team_threats(enemies, find_champion_fn)
    ally_stats = _summarize_team_threats(allies, find_champion_fn)

    # Include self in ally balance if role tags are known
    self_tags = set(guide.role_tags)
    ally_tanks = ally_stats["tank_count"] + (1 if "Tank" in self_tags else 0)
    ally_ap = ally_stats["ap_threats"]
    ally_ad = ally_stats["ad_threats"]

    bonuses: dict[str, tuple[float, str]] = {}
    for b in guide.builds:
        arch, _, _ = classify_build_archetype(b.core_items, guide.role_tags)
        delta = 0.0
        reasons: list[str] = []

        if enemy_stats["tank_count"] >= 2 or enemy_stats["armor_items"] >= 3:
            if arch in {"ad_onhit", "ap_burn", "ad_crit", "bruiser"}:
                delta += 2.2
                reasons.append("敌方前排较多，优先持续输出/打坦流派")
            elif arch == "ad_lethality":
                delta -= 1.8
        elif enemy_stats["squishy_count"] >= 3 and enemy_stats["tank_count"] == 0:
            if arch in {"ad_lethality", "ap_burst"}:
                delta += 1.8
                reasons.append("敌方脆皮偏多，优先爆发/消耗流派")

        if ally_stats["tank_count"] == 0 and arch in {"tank", "bruiser"} and ally_tanks <= 1:
            delta += 2.0
            reasons.append("我方缺少前排，建议补坦度/战士流")

        if ally_ap >= 3 and arch in {"ad_onhit", "ad_crit", "ad_lethality", "bruiser"}:
            delta += 1.8
            reasons.append("我方 AP 偏多，建议走物理输出流")
        elif ally_ad >= 4 and arch in {"ap_burst", "ap_burn", "support"}:
            delta += 1.8
            reasons.append("我方全 AD，建议走法系输出流")

        if delta != 0.0 or reasons:
            bonuses[b.playstyle] = (round(delta, 2), "；".join(dict.fromkeys(reasons)))
    return bonuses


def analyze_matchup(
    guide: ChampionGuide,
    active_build: BuildPath,
    purchased_items: Sequence[str],
    enemies: Sequence[LivePlayerInfo],
    allies: Sequence[LivePlayerInfo],
    find_champion_fn: Callable[[str], Champion | None] | None = None,
) -> MatchupAdvice:
    """
    Analyze live enemy/ally compositions and enemy purchased items to generate
    dynamic boots, counter-item insertions, and a numbered per-match build order.
    """
    arch, _, _ = classify_build_archetype(active_build.core_items, guide.role_tags)
    purchased_set = {it.strip() for it in purchased_items if it.strip()}

    base_items: list[str] = []
    for it in list(active_build.core_items) + list(active_build.situational_items):
        s = it.strip()
        if s and s not in base_items:
            base_items.append(s)

    if not enemies and not allies:
        steps: list[BuildStep] = []
        next_item = ""
        for idx, it in enumerate(base_items[:5]):
            if it in purchased_set:
                steps.append(BuildStep(item_name=it, status="已出"))
            elif not next_item:
                next_item = it
                steps.append(BuildStep(item_name=it, status="下一步", reason="当前推荐顺位"))
            else:
                steps.append(BuildStep(item_name=it, status="核心" if idx < 3 else "备选"))
        return MatchupAdvice(
            recommended_boots=active_build.boots,
            ordered_steps=steps,
            next_item=next_item,
        )

    es = _summarize_team_threats(enemies, find_champion_fn)

    summary_parts: list[str] = []
    if es["tank_count"] > 0:
        summary_parts.append(f"{es['tank_count']}前排")
    if es["heal_sources"] > 0:
        summary_parts.append(f"{es['heal_sources']}回复")
    if es["shield_sources"] > 0:
        summary_parts.append(f"{es['shield_sources']}护盾")
    summary_parts.append(f"{es['ad_threats']}AD/{es['ap_threats']}AP")
    if es["armor_items"] >= 2:
        summary_parts.append(f"敌方已出{es['armor_items']}件护甲")
    if es["mr_items"] >= 2:
        summary_parts.append(f"敌方已出{es['mr_items']}件魔抗")
    enemy_summary = "敌方实时分析：" + " · ".join(summary_parts)

    # 1. Dynamic boots
    rec_boots = active_build.boots
    boots_reason = ""
    if es["ap_threats"] >= 3 or es["cc_threats"] >= 3:
        rec_boots = "水银之靴"
        boots_reason = "敌方 AP/控制偏多，换水银鞋"
    elif es["ad_threats"] >= 4 or (es["ad_threats"] >= 3 and es["marksman_count"] >= 2):
        rec_boots = "铁板靴"
        boots_reason = "敌方物理/普攻输出偏多，换铁板鞋"

    # 2. Counter-item detection (insert at slot 2 or 3)
    counter_insertions: list[tuple[str, str]] = []
    counter_notes: list[str] = []

    needs_antiheal = es["heal_sources"] >= 2
    needs_armor_pen = es["tank_count"] >= 2 or es["armor_items"] >= 2
    needs_mr_pen = es["tank_count"] >= 2 or es["mr_items"] >= 2
    needs_antishield = es["shield_sources"] >= 2

    if arch in {"ad_crit", "ad_onhit"}:
        if needs_antiheal:
            item = "凡性的提醒"
            reason = "敌方回复强，补重伤+穿甲"
            counter_insertions.append((item, reason))
            counter_notes.append(f"优先补「{item}」（{reason}）")
        elif needs_armor_pen:
            item = "多米尼克领主的致意"
            reason = "敌方护甲/坦克偏高，提前做百分比穿甲"
            counter_insertions.append((item, reason))
            counter_notes.append(f"第 3 件提前补「{item}」（{reason}）")
    elif arch == "ad_lethality":
        if needs_antishield:
            item = "巨蛇之牙"
            reason = "敌方护盾多，巨蛇之牙破盾收益极高"
            counter_insertions.append((item, reason))
            counter_notes.append(f"第 2/3 件补「{item}」（{reason}）")
        if needs_armor_pen:
            item = "赛瑞尔达的怨恨"
            reason = "敌方护甲偏高，需要穿透减速"
            counter_insertions.append((item, reason))
            counter_notes.append(f"补「{item}」（{reason}）")
        if needs_antiheal:
            item = "炼金朋克链锯剑"
            reason = "敌方回血强，补重伤"
            counter_insertions.append((item, reason))
            counter_notes.append(f"补「{item}」（{reason}）")
    elif arch == "bruiser":
        if needs_armor_pen:
            item = "黑色切割者"
            reason = "敌方护甲/前排多，黑切团队破甲"
            counter_insertions.append((item, reason))
            counter_notes.append(f"提前出「{item}」（{reason}）")
        if needs_antiheal:
            item = "炼金朋克链锯剑"
            reason = "敌方高回复，补重伤"
            counter_insertions.append((item, reason))
            counter_notes.append(f"补「{item}」（{reason}）")
    elif arch in {"ap_burst", "ap_burn"}:
        if needs_antiheal:
            item = "莫雷洛秘典"
            reason = "敌方高回复阵容，补鬼书重伤"
            counter_insertions.append((item, reason))
            counter_notes.append(f"第 2/3 件补「{item}」（{reason}）")
        if needs_mr_pen:
            item = "虚空之杖"
            reason = "敌方魔抗偏高，法穿棒收益更高"
            counter_insertions.append((item, reason))
            counter_notes.append(f"提前补「{item}」（{reason}）")
        if needs_antishield and "影焰" not in base_items[:2]:
            item = "影焰"
            reason = "敌方护盾多，影焰增伤显著"
            counter_insertions.append((item, reason))
        if es["tank_count"] >= 2 and "兰德里的折磨" not in base_items[:2]:
            item = "兰德里的折磨"
            reason = "敌方多前排，面具百分比灼烧打坦"
            counter_insertions.append((item, reason))
            counter_notes.append(f"优先补「{item}」（{reason}）")
    elif arch == "tank":
        if es["ad_threats"] >= 3 or es["marksman_count"] >= 2:
            if needs_antiheal:
                item = "荆棘之甲"
                reason = "敌方多AD+回复，反甲重伤护甲一举两得"
            else:
                item = "兰顿之兆"
                reason = "敌方物理暴击输出多，兰顿减伤"
            counter_insertions.append((item, reason))
            counter_notes.append(f"优先护甲装「{item}」（{reason}）")
        if es["ap_threats"] >= 3:
            item = "败魔"
            reason = "敌方 AP 伤害高，败魔魔抗盾极稳"
            counter_insertions.append((item, reason))
            counter_notes.append(f"优先魔抗装「{item}」（{reason}）")
    elif arch == "support":
        if needs_antiheal:
            item = "莫雷洛秘典"
            reason = "敌方回复强，辅助补鬼书挂重伤"
            counter_insertions.append((item, reason))
            counter_notes.append(f"补「{item}」（{reason}）")

    # Defensive survival item against heavy AD assassins / AP burst
    if arch in {"ap_burst", "ap_burn"} and (es["assassin_count"] >= 2 or es["ad_threats"] >= 4):
        counter_insertions.append(("中娅沙漏", "敌方刺客/物理切入多，金身保命"))
    elif arch in {"ad_crit", "ad_onhit"} and es["ap_threats"] >= 3:
        counter_insertions.append(("玛莫提乌斯之噬", "敌方 AP 爆发高，饮魔刀防秒"))

    # Merge base_items + counter_insertions into ordered 5-item list (slot 2 onward for counters)
    ordered_names: list[str] = []
    reason_map: dict[str, str] = {}

    for it in base_items[:2]:
        if it not in ordered_names:
            ordered_names.append(it)

    for c_item, c_reason in counter_insertions:
        if c_item not in reason_map:
            reason_map[c_item] = c_reason
        if c_item not in ordered_names:
            ordered_names.append(c_item)
        else:
            # Promote existing situational/late item up if not yet purchased
            idx = ordered_names.index(c_item)
            if idx >= 3 and c_item not in purchased_set:
                ordered_names.pop(idx)
                ordered_names.insert(2, c_item)

    for it in base_items:
        if it not in ordered_names:
            ordered_names.append(it)

    # Also ensure already-purchased items appear cleanly first
    final_names: list[str] = []
    for it in ordered_names:
        if it in purchased_set and it not in final_names:
            final_names.append(it)
    for it in ordered_names:
        if it not in final_names:
            final_names.append(it)

    steps: list[BuildStep] = []
    next_item = ""
    for it in final_names[:5]:
        if it in purchased_set:
            steps.append(BuildStep(item_name=it, status="已出", reason=reason_map.get(it, "")))
        elif not next_item:
            next_item = it
            steps.append(
                BuildStep(
                    item_name=it,
                    status="下一步",
                    reason=reason_map.get(it, "当前优先合成"),
                )
            )
        elif it in reason_map:
            steps.append(BuildStep(item_name=it, status="针对装", reason=reason_map[it]))
        else:
            steps.append(BuildStep(item_name=it, status="核心"))

    return MatchupAdvice(
        enemy_summary=enemy_summary,
        recommended_boots=rec_boots,
        boots_reason=boots_reason,
        ordered_steps=steps,
        counter_notes=counter_notes[:3],
        next_item=next_item,
    )
