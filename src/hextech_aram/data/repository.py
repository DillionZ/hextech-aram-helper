from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hextech_aram.config import default_data_dir
from hextech_aram.engine.matchup_advisor import classify_build_archetype
from hextech_aram.models import Augment, BenchChampionInfo, BuildPath, Champion, ChampionGuide, Item

_BUILTIN_CHAMPIONS: list[dict[str, Any]] = [
    {"key": "145", "id": "Kaisa", "name": "虚空之女", "title": "卡莎", "tags": ["Marksman", "Mage"], "aliases": ["卡莎", "kaisa"], "win_rate": 50.4},
    {"key": "21", "id": "MissFortune", "name": "赏金猎人", "title": "厄运小姐", "tags": ["Marksman", "Mage"], "aliases": ["女枪", "赏金", "MF"], "win_rate": 52.8},
    {"key": "157", "id": "Yasuo", "name": "疾风剑豪", "title": "亚索", "tags": ["Fighter", "Assassin"], "aliases": ["亚索", "孤儿索", "快乐风男"], "win_rate": 49.5},
    {"key": "4", "id": "TwistedFate", "name": "卡牌大师", "title": "崔斯特", "tags": ["Mage", "Marksman"], "aliases": ["卡牌", "TF"], "win_rate": 51.6},
    {"key": "120", "id": "Hecarim", "name": "战争之影", "title": "赫卡里姆", "tags": ["Fighter", "Tank"], "aliases": ["人马", "赫卡里姆"], "win_rate": 50.9},
    {"key": "104", "id": "Graves", "name": "法外狂徒", "title": "格雷福斯", "tags": ["Marksman", "Fighter"], "aliases": ["男枪", "格雷福斯"], "win_rate": 50.6},
    {"key": "136", "id": "AurelionSol", "name": "铸星龙王", "title": "奥瑞利安·索尔", "tags": ["Mage"], "aliases": ["龙王", "索尔"], "win_rate": 52.3},
    {"key": "875", "id": "Sett", "name": "腕豪", "title": "瑟提", "tags": ["Fighter", "Tank"], "aliases": ["腕豪", "瑟提"], "win_rate": 51.8},
    {"key": "35", "id": "Shaco", "name": "恶魔小丑", "title": "萨科", "tags": ["Mage", "Assassin"], "aliases": ["小丑", "萨科"], "win_rate": 50.1},
    {"key": "99", "id": "Lux", "name": "光辉女郎", "title": "拉克丝", "tags": ["Mage", "Support"], "aliases": ["拉克丝", "光辉"], "win_rate": 52.6},
    {"key": "81", "id": "Ezreal", "name": "探险家", "title": "伊泽瑞尔", "tags": ["Marksman", "Mage"], "aliases": ["EZ", "ez", "小黄毛", "伊泽瑞尔"], "win_rate": 50.8},
    {"key": "101", "id": "Xerath", "name": "远古巫灵", "title": "泽拉斯", "tags": ["Mage"], "aliases": ["泽拉斯", "泽三炮"], "win_rate": 53.4},
    {"key": "222", "id": "Jinx", "name": "暴走萝莉", "title": "金克丝", "tags": ["Marksman"], "aliases": ["金克丝"], "win_rate": 53.2},
    {"key": "51", "id": "Caitlyn", "name": "皮城女警", "title": "凯特琳", "tags": ["Marksman"], "aliases": ["女警", "凯特琳"], "win_rate": 49.6},
    {"key": "22", "id": "Ashe", "name": "寒冰射手", "title": "艾希", "tags": ["Marksman", "Support"], "aliases": ["寒冰", "艾希"], "win_rate": 48.2},
    {"key": "63", "id": "Brand", "name": "复仇焰魂", "title": "布兰德", "tags": ["Mage"], "aliases": ["火男", "布兰德"], "win_rate": 53.7},
    {"key": "54", "id": "Malphite", "name": "熔岩巨兽", "title": "墨菲特", "tags": ["Tank", "Mage"], "aliases": ["石头人", "墨菲特"], "win_rate": 52.9},
    {"key": "111", "id": "Nautilus", "name": "深海泰坦", "title": "诺提勒斯", "tags": ["Tank", "Support"], "aliases": ["泰坦", "诺提勒斯"], "win_rate": 51.9},
    {"key": "31", "id": "Chogath", "name": "虚空恐惧", "title": "科加斯", "tags": ["Tank", "Mage"], "aliases": ["大虫子", "科加斯"], "win_rate": 52.5},
    {"key": "11", "id": "MasterYi", "name": "无极剑圣", "title": "易", "tags": ["Assassin", "Fighter"], "aliases": ["剑圣", "易大师"], "win_rate": 51.2},
    {"key": "238", "id": "Zed", "name": "影流之主", "title": "劫", "tags": ["Assassin"], "aliases": ["劫", "儿童劫"], "win_rate": 48.7},
    {"key": "555", "id": "Pyke", "name": "血港鬼影", "title": "派克", "tags": ["Assassin", "Support"], "aliases": ["派克"], "win_rate": 49.4},
    {"key": "117", "id": "Lulu", "name": "仙灵女巫", "title": "璐璐", "tags": ["Support", "Mage"], "aliases": ["露露", "璐璐"], "win_rate": 52.1},
    {"key": "43", "id": "Karma", "name": "天启者", "title": "卡尔玛", "tags": ["Mage", "Support"], "aliases": ["卡尔玛", "扇子妈"], "win_rate": 51.7},
]


class DataRepository:
    """Loads bundled + Tencent 101 Guofu live caches + synergies + user custom overrides."""

    def __init__(self, user_data_dir: Path | None = None) -> None:
        self._package_data_dir = Path(__file__).resolve().parent
        self._user_data_dir = user_data_dir or default_data_dir()
        self.champions: list[Champion] = []
        self.items: dict[str, Item] = {}
        self.augments: list[Augment] = []
        self._guides_raw: dict[str, Any] = {}
        self._custom_champion_ids: set[str] = set()
        self._synergies_raw: dict[str, Any] = {}
        self._hero_ranks_101: dict[str, dict[str, Any]] = {}
        self.reload()

    @property
    def cache_dir(self) -> Path:
        return self._user_data_dir / "cache"

    def has_global_101_cache(self) -> bool:
        return (self.cache_dir / "augments_101.json").exists()

    def items_name_map(self) -> dict[str, str]:
        return {iid: item.name for iid, item in self.items.items()}

    def augments_name_map(self) -> dict[str, str]:
        return {aug.id: aug.name for aug in self.augments}

    def reload(self) -> None:
        """Reload bundled JSONs, Tencent 101 synced cache, and user custom_guides.json."""
        cache_dir = self.cache_dir

        # 1. Guides (bundled -> remote cache -> user custom_guides)
        bundled_guides = self._read_json_if_exists(self._package_data_dir / "guides.json") or {}
        cached_guides = self._read_json_if_exists(cache_dir / "guides.json") or {}
        custom_guides = self._read_json_if_exists(self._user_data_dir / "custom_guides.json") or {}
        self._custom_champion_ids = set((custom_guides.get("champions") or {}).keys())

        merged_champions = dict(bundled_guides.get("champions", {}))
        merged_champions.update(cached_guides.get("champions", {}))
        merged_champions.update(custom_guides.get("champions", {}))
        merged_templates = dict(bundled_guides.get("default_templates", {}))
        merged_templates.update(cached_guides.get("default_templates", {}))
        self._guides_raw = {
            "default_templates": merged_templates,
            "champions": merged_champions,
        }

        # 2. Tencent 101 hero ranks + Champions (cache -> bundled snapshot)
        self._hero_ranks_101 = (
            self._read_json_if_exists(cache_dir / "hero_ranks_101.json")
            or self._read_json_if_exists(self._package_data_dir / "hero_ranks_101.json")
            or {}
        )
        champ_list = (
            self._read_json_if_exists(cache_dir / "champions.json")
            or self._read_json_if_exists(self._package_data_dir / "champions_101.json")
        )
        if not isinstance(champ_list, list) or not champ_list:
            champ_list = _BUILTIN_CHAMPIONS
        alias_map = {c["id"]: c.get("aliases", []) for c in _BUILTIN_CHAMPIONS}
        builtin_wr_map = {c["id"]: float(c.get("win_rate", 50.0)) for c in _BUILTIN_CHAMPIONS}

        self.champions = []
        for c in champ_list:
            key = str(c.get("key", ""))
            cid = str(c.get("id", ""))
            guide_entry = merged_champions.get(cid, {})
            rank_101 = self._hero_ranks_101.get(key, {})
            if "win_rate" in rank_101:
                wr = float(rank_101["win_rate"])
            else:
                wr = float(
                    guide_entry.get(
                        "win_rate",
                        c.get("win_rate", builtin_wr_map.get(cid, 50.0)),
                    )
                )
            self.champions.append(
                Champion(
                    key=key,
                    id=cid,
                    name=str(c.get("name", "")),
                    title=str(c.get("title", "")),
                    tags=list(c.get("tags", [])),
                    aliases=list(c.get("aliases", alias_map.get(cid, []))),
                    win_rate=wr,
                )
            )

        # 3. Items (cache -> bundled snapshot)
        item_list = (
            self._read_json_if_exists(cache_dir / "items.json")
            or self._read_json_if_exists(self._package_data_dir / "items_101.json")
        )
        self.items = {}
        if isinstance(item_list, list):
            for entry in item_list:
                item_id = str(entry.get("id", ""))
                if item_id:
                    self.items[item_id] = Item(
                        id=item_id,
                        name=str(entry.get("name", "")),
                        plaintext=str(entry.get("plaintext", "")),
                        gold_total=int(entry.get("gold_total", 0)),
                    )

        # 4. Augments: merge curated metadata + Tencent 101 live 242 augments
        bundled_tiers = (
            self._read_json_if_exists(cache_dir / "augment_tiers.json")
            or self._read_json_if_exists(self._package_data_dir / "augment_tiers.json")
            or []
        )
        curated_by_name: dict[str, dict[str, Any]] = {
            str(e.get("name", "")).strip(): e for e in bundled_tiers if isinstance(e, dict) and e.get("name")
        }

        augments_101 = (
            self._read_json_if_exists(cache_dir / "augments_101.json")
            or self._read_json_if_exists(self._package_data_dir / "augments_101.json")
            or []
        )
        by_name: dict[str, Augment] = {}

        if isinstance(augments_101, list) and augments_101:
            for entry in augments_101:
                name = str(entry.get("name", "")).strip()
                if not name:
                    continue
                cur = curated_by_name.get(name, {})
                by_name[name] = Augment(
                    id=str(entry.get("id", name)),
                    name=name,
                    tier=str(entry.get("tier", cur.get("tier", "B"))),
                    rarity=str(entry.get("rarity", cur.get("rarity", "silver"))),
                    tags=list(cur.get("tags", [])),
                    description=str(entry.get("description", "")),
                    tip=str(cur.get("tip", "")),
                    win_rate=float(entry.get("win_rate", 50.0)),
                    sample_games=int(entry.get("sample_games", 10000)),
                    stage_weights={str(k): float(v) for k, v in dict(cur.get("stage_weights", {})).items()},
                    pick_rate=float(entry.get("pick_rate", 0.0)),
                    best_heroes=list(entry.get("best_heroes", [])),
                )
        else:
            for entry in bundled_tiers:
                name = str(entry.get("name", "")).strip()
                if not name:
                    continue
                by_name[name] = Augment(
                    id=str(entry.get("id", name)),
                    name=name,
                    tier=str(entry.get("tier", "A")),
                    rarity=str(entry.get("rarity", "gold")),
                    tags=list(entry.get("tags", [])),
                    description=str(entry.get("description", "")),
                    tip=str(entry.get("tip", "")),
                    win_rate=float(entry.get("win_rate", 52.0)),
                    sample_games=int(entry.get("sample_games", 10000)),
                    stage_weights={str(k): float(v) for k, v in dict(entry.get("stage_weights", {})).items()},
                )
        self.augments = list(by_name.values())

        # 5. Synergies / conflicts / item overrides / cheese builds
        self._synergies_raw = (
            self._read_json_if_exists(cache_dir / "synergies.json")
            or self._read_json_if_exists(self._package_data_dir / "synergies.json")
            or {}
        )

    def get_synergies(self) -> dict[str, Any]:
        return self._synergies_raw

    def find_champion(self, query: str) -> Champion | None:
        """Find a single champion by numeric key, English id, or Chinese name."""
        q = query.strip().lower()
        if not q:
            return None
        for champ in self.champions:
            if (
                champ.key == query.strip()
                or champ.id.lower() == q
                or champ.name.lower() == q
                or champ.title.lower() == q
            ):
                return champ
            if any(alias.lower() == q for alias in champ.aliases):
                return champ
        matches = self.search_champions(query)
        return matches[0] if matches else None

    def search_champions(self, query: str, limit: int = 12) -> list[Champion]:
        """Search champions across Chinese name, title, English id, key, and aliases."""
        q = query.strip().lower()
        if not q:
            return self.champions[:limit]
        results: list[Champion] = []
        for champ in self.champions:
            haystack = " ".join(
                [champ.key, champ.id, champ.name, champ.title, *champ.aliases]
            ).lower()
            if q in haystack:
                results.append(champ)
                if len(results) >= limit:
                    break
        return results

    def rank_bench_champions(
        self,
        current_key: str | None,
        bench_keys: list[str],
    ) -> list[BenchChampionInfo]:
        """Rank current + bench champions by win rate descending for ChampSelect display."""
        seen: set[str] = set()
        ordered_keys: list[str] = []
        if current_key:
            ordered_keys.append(current_key)
            seen.add(current_key)
        for bk in bench_keys:
            if bk and bk not in seen:
                ordered_keys.append(bk)
                seen.add(bk)

        items: list[BenchChampionInfo] = []
        for key in ordered_keys:
            champ = self.find_champion(key)
            if champ is None:
                items.append(
                    BenchChampionInfo(
                        key=key,
                        id=key,
                        name=f"英雄#{key}",
                        win_rate=50.0,
                        tier="B",
                        is_current=(key == current_key),
                    )
                )
            else:
                items.append(
                    BenchChampionInfo(
                        key=champ.key,
                        id=champ.id,
                        name=champ.name,
                        win_rate=champ.win_rate,
                        tier=_wr_to_tier(champ.win_rate),
                        is_current=(key == current_key),
                    )
                )
        items.sort(key=lambda x: x.win_rate, reverse=True)
        return items

    def get_guide(self, champion_key_or_id: str) -> ChampionGuide:
        """Return a guide combining curated/custom guides with Tencent 101 live meta builds & augment tiers."""
        champ = self.find_champion(champion_key_or_id)
        if champ is None:
            champ = Champion(key=champion_key_or_id, id=champion_key_or_id, name=champion_key_or_id, tags=["Mage"])

        champions_map = self._guides_raw.get("champions", {})
        raw_guide = champions_map.get(champ.id)
        if raw_guide is None:
            for item in champions_map.values():
                if str(item.get("key", "")) == champ.key:
                    raw_guide = item
                    break

        detail_101 = (
            self._read_json_if_exists(self.cache_dir / "heroes_101" / f"{champ.key}.json")
            if champ.key
            else None
        )

        if isinstance(raw_guide, dict):
            builds = [
                BuildPath(
                    playstyle=str(b.get("playstyle", "推荐出装")),
                    core_items=list(b.get("core_items", [])),
                    situational_items=list(b.get("situational_items", [])),
                    boots=str(b.get("boots", "")),
                    runes=str(b.get("runes", "")),
                    win_rate=float(b.get("win_rate", raw_guide.get("win_rate", champ.win_rate))),
                    signature_items=list(b.get("signature_items", b.get("core_items", [])[:2])),
                    preferred_augment_tags=list(
                        b.get("preferred_augment_tags", raw_guide.get("preferred_augment_tags", []))
                    ),
                )
                for b in raw_guide.get("builds", [])
            ]
            guide = ChampionGuide(
                champion_key=champ.key,
                champion_id=champ.id,
                champion_name=f"{champ.name} {champ.title}".strip(),
                role_tags=list(raw_guide.get("role_tags", champ.tags)),
                win_rate=champ.win_rate if champ.win_rate != 50.0 else float(raw_guide.get("win_rate", 50.0)),
                summoner_spells=list(raw_guide.get("summoner_spells", ["闪现", "标记"])),
                builds=builds,
                preferred_augment_tags=list(raw_guide.get("preferred_augment_tags", [])),
                top_augments=list(raw_guide.get("top_augments", [])),
                tips=list(raw_guide.get("tips", [])),
                is_fallback=False,
            )
        else:
            templates = self._guides_raw.get("default_templates", {})
            primary_role = champ.tags[0] if champ.tags else "Mage"
            tpl = templates.get(primary_role) or templates.get("Mage") or {}
            guide = ChampionGuide(
                champion_key=champ.key,
                champion_id=champ.id,
                champion_name=f"{champ.name} {champ.title}".strip(),
                role_tags=list(champ.tags),
                win_rate=champ.win_rate if champ.win_rate != 50.0 else float(tpl.get("win_rate", 50.0)),
                summoner_spells=["闪现", "标记"],
                builds=[
                    BuildPath(
                        playstyle=str(tpl.get("playstyle", "通用模板")),
                        core_items=list(tpl.get("core_items", [])),
                        situational_items=list(tpl.get("situational_items", [])),
                        boots=str(tpl.get("boots", "")),
                        runes=str(tpl.get("runes", "")),
                        win_rate=champ.win_rate,
                        signature_items=list(tpl.get("core_items", [])[:2]),
                        preferred_augment_tags=list(tpl.get("preferred_augment_tags", [])),
                    )
                ],
                preferred_augment_tags=list(tpl.get("preferred_augment_tags", [])),
                top_augments=list(tpl.get("top_augments", [])),
                tips=list(tpl.get("tips", [])),
                is_fallback=True,
            )

        # Overlay Tencent 101 per-hero official tiers & live meta builds (unless user custom_guides overrides)
        if isinstance(detail_101, dict):
            guide.hero_augment_tiers = dict(detail_101.get("hero_augment_tiers", {}))
            guide.data_source_date = str(detail_101.get("dtstatdate", ""))
            if detail_101.get("top_augments"):
                guide.top_augments = list(detail_101["top_augments"])
            if champ.id not in self._custom_champion_ids and detail_101.get("builds"):
                def _map_item(raw_name: str) -> str:
                    s = str(raw_name).strip()
                    if s.isdigit() and s in self.items:
                        return self.items[s].name
                    return s

                live_builds: list[BuildPath] = []
                used_labels: dict[str, int] = {}
                for b in detail_101["builds"]:
                    c_items = [_map_item(x) for x in b.get("core_items", [])]
                    _, arch_label, arch_tags = classify_build_archetype(c_items, guide.role_tags)
                    raw_style = str(b.get("playstyle", "")).strip()
                    skill_hint = ""
                    if "(" in raw_style and ")" in raw_style:
                        skill_hint = raw_style[raw_style.find("(") : raw_style.find(")") + 1]
                    base_label = f"{arch_label} {skill_hint}".strip() if skill_hint else arch_label
                    used_labels[base_label] = used_labels.get(base_label, 0) + 1
                    final_label = (
                        base_label
                        if used_labels[base_label] == 1
                        else f"{base_label} {used_labels[base_label]}"
                    )
                    live_builds.append(
                        BuildPath(
                            playstyle=final_label,
                            core_items=c_items,
                            situational_items=[_map_item(x) for x in b.get("situational_items", [])],
                            boots=_map_item(str(b.get("boots", ""))),
                            runes=str(b.get("runes", "")),
                            win_rate=float(b.get("win_rate", guide.win_rate)),
                            signature_items=[_map_item(x) for x in b.get("signature_items", [])],
                            preferred_augment_tags=arch_tags or list(guide.preferred_augment_tags),
                        )
                    )
                if guide.is_fallback:
                    guide.builds = live_builds
                    guide.is_fallback = False
                else:
                    guide.builds = live_builds + guide.builds

        return guide

    @staticmethod
    def _read_json_if_exists(path: Path) -> Any:
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None


def _wr_to_tier(win_rate: float) -> str:
    if win_rate >= 53.0:
        return "T1"
    if win_rate >= 51.0:
        return "T2"
    if win_rate >= 49.0:
        return "T3"
    return "T4"
