from __future__ import annotations

import json
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

KIWI_AUGMENTS_URL = "https://game.gtimg.cn/images/lol/act/img/js/kiwi/kiwi_augments.json"
HERO_LIST_URL = "https://game.gtimg.cn/images/lol/act/img/js/heroList/hero_list.js"
ITEMS_LIST_URL = "https://game.gtimg.cn/images/lol/act/img/js/items/items.js"
RUNE_RANK_URL = "https://mlol.qt.qq.com/go/battle_info/odp_proxy/fuwen_aram_rune_rank_v2?augmentid_level=255"
HERO_RANK_URL = "https://mlol.qt.qq.com/go/battle_info/odp_proxy/fuwen_aram_hero_rank_v2?dtstatdate={date}"
HERO_DETAIL_URL = "https://mlol.qt.qq.com/go/battle_info/odp_proxy/fuwen_hero_rank?championid={champion_key}"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://101.qq.com/",
}
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_SKILL_LETTER = {"1": "Q", "2": "W", "3": "E", "4": "R"}


def _clean_text(text: str) -> str:
    return _HTML_TAG_RE.sub("", text).replace("@", "").strip()


def _extract_inner_json(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {}
    data = payload.get("data")
    if not isinstance(data, dict):
        return {}
    fv = data.get("_fieldValues")
    if not isinstance(fv, dict) or not fv:
        return {}
    first_val = next(iter(fv.values()))
    if isinstance(first_val, dict):
        return first_val
    if isinstance(first_val, str):
        try:
            parsed = json.loads(first_val)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def parse_kiwi_augments(raw_list: Any) -> dict[str, dict[str, Any]]:
    """Parse Tencent `kiwi_augments.json` into `{augment_id: metadata}`."""
    if not isinstance(raw_list, list):
        return {}
    level_map = {
        "kPrismatic": "prismatic",
        "kGold": "gold",
        "kSilver": "silver",
    }
    out: dict[str, dict[str, Any]] = {}
    for entry in raw_list:
        if not isinstance(entry, dict):
            continue
        aug_id = str(entry.get("augmentID", "")).strip()
        name = str(entry.get("name_cn", "")).strip()
        if not aug_id or not name:
            continue
        desc = _clean_text(str(entry.get("tooltip") or entry.get("desc") or ""))
        out[aug_id] = {
            "id": aug_id,
            "name": name,
            "rarity": level_map.get(str(entry.get("level", "")), "silver"),
            "description": desc,
        }
    return out


def parse_rune_rank_payload(payload: Any) -> tuple[str, dict[str, dict[str, Any]]]:
    """
    Parse `fuwen_aram_rune_rank_v2` payload.
    Record format (`#`-delimited):
      `id_level_pickRate_pickRank_pickChange_winRate_winRank_winChange_bestHeroesCsv`
    Returns `(dtstatdate, {augment_id: stats})`.
    """
    inner = _extract_inner_json(payload)
    dtstatdate = str(inner.get("dtstatdate", "")).strip()
    raw_list = str(inner.get("augmentlist", "")).strip()
    if not raw_list:
        return dtstatdate, {}

    stats: dict[str, dict[str, Any]] = {}
    for rec in raw_list.split("#"):
        parts = rec.split("_")
        if len(parts) < 7:
            continue
        aug_id = parts[0].strip()
        if not aug_id:
            continue
        try:
            pick_rate = round(float(parts[2]) * 100.0, 2)
            win_rate = round(float(parts[5]) * 100.0, 2)
            win_rank = int(parts[6])
        except (ValueError, IndexError):
            continue
        best_heroes = [h.strip() for h in parts[8].split(",") if h.strip()] if len(parts) >= 9 else []
        stats[aug_id] = {
            "win_rate": win_rate,
            "pick_rate": pick_rate,
            "win_rank": win_rank,
            "best_heroes": best_heroes,
        }
    return dtstatdate, stats


def parse_hero_rank_payload(payload: Any) -> dict[str, dict[str, Any]]:
    """
    Parse `fuwen_aram_hero_rank_v2` `listcollect` string.
    Returns `{hero_key: {"rank": int, "win_rate": float, "pick_rate": float, "top_augment_ids": list[str]}}`.
    """
    inner = _extract_inner_json(payload)
    raw = str(inner.get("listcollect", "")).strip()
    if not raw:
        return {}

    out: dict[str, dict[str, Any]] = {}
    for rec in raw.split("#"):
        parts = rec.split("_")
        if len(parts) < 5:
            continue
        hero_key = parts[0].strip()
        if not hero_key:
            continue
        try:
            rank = int(parts[1])
            win_rate = round(float(parts[3]) * 100.0, 2)
            pick_rate = round(float(parts[4]) * 100.0, 2)
        except ValueError:
            continue
        top_augs = [x.strip() for x in parts[-1].split(",") if x.strip()] if len(parts) >= 6 else []
        out[hero_key] = {
            "rank": rank,
            "win_rate": win_rate,
            "pick_rate": pick_rate,
            "top_augment_ids": top_augs,
        }
    return out


def parse_hero_detail_payload(
    payload: Any,
    items_by_id: dict[str, str],
    augments_by_id: dict[str, str],
) -> dict[str, Any]:
    """
    Parse `fuwen_hero_rank` single-champion detail payload into official
    per-augment S/A/B/C/D tiers, top core builds, boots, and skill order.
    """
    inner = _extract_inner_json(payload)
    if not inner:
        return {}

    dtstatdate = str(inner.get("dtstatdate", "")).strip()

    # 1. Per-hero augment S/A/B/C/D ratings
    hero_augment_tiers: dict[str, dict[str, Any]] = {}
    top_augments: list[str] = []
    raw_irank = str(inner.get("augment_json_irank", "")).strip()
    if raw_irank:
        # Strip optional leading "255:" prefix
        if ":" in raw_irank and raw_irank.split(":", 1)[0].isdigit():
            raw_irank = raw_irank.split(":", 1)[1]
        for entry in raw_irank.split("#"):
            parts = entry.split("|")
            if len(parts) < 6:
                continue
            try:
                rank = int(parts[0])
                aug_id = parts[2].strip()
                pick_rate = round(float(parts[4]) * 100.0, 2)
                tier = parts[5].strip().upper()
            except (ValueError, IndexError):
                continue
            aug_name = augments_by_id.get(aug_id, "").strip()
            if not aug_name:
                continue
            hero_augment_tiers[aug_name] = {
                "tier": tier,
                "rank": rank,
                "pick_rate": pick_rate,
            }
            if tier == "S" and aug_name not in top_augments and len(top_augments) < 6:
                top_augments.append(aug_name)

    # 2. Boots (highest pick rate)
    boots_name = ""
    raw_shoes = str(inner.get("itemshoes", "")).strip()
    best_shoe_pick = -1.0
    for seg in raw_shoes.split("#"):
        parts = seg.split("$")
        if len(parts) >= 2:
            try:
                pick = float(parts[1])
            except ValueError:
                pick = 0.0
            if pick > best_shoe_pick:
                best_shoe_pick = pick
                boots_name = items_by_id.get(parts[0].strip(), parts[0].strip())

    # 3. Skill max order
    skill_note = ""
    raw_skill = str(inner.get("skill_json", "")).strip()
    if raw_skill:
        try:
            skill_obj = json.loads(raw_skill)
            first_sk = skill_obj.get("1", {}) if isinstance(skill_obj, dict) else {}
            qwe = str(first_sk.get("qwe", "")).split("&")
            letters = [_SKILL_LETTER.get(x.strip(), "") for x in qwe if x.strip()]
            if len(letters) >= 2 and letters[0] and letters[1]:
                skill_note = f"主{letters[0]}副{letters[1]}"
        except json.JSONDecodeError:
            pass

    # 4. Core 3-item builds from itemcore_json
    builds: list[dict[str, Any]] = []
    seen_cores: set[tuple[str, ...]] = set()
    raw_cores = str(inner.get("itemcore_json", "")).strip()
    if raw_cores:
        try:
            cores_obj = json.loads(raw_cores)
            if isinstance(cores_obj, dict):
                ordered = sorted(
                    cores_obj.values(),
                    key=lambda v: int(v.get("showrate", 0)) if isinstance(v, dict) else 0,
                    reverse=True,
                )
                for idx, b in enumerate(ordered):
                    if not isinstance(b, dict):
                        continue
                    item_ids = [x.strip() for x in str(b.get("itemcore", "")).split("&") if x.strip()]
                    item_names = [items_by_id.get(iid, iid) for iid in item_ids]
                    if not item_names:
                        continue
                    key_t = tuple(item_names)
                    if key_t in seen_cores:
                        continue
                    seen_cores.add(key_t)
                    wr = round(float(b.get("winrate", 5000)) / 100.0, 2)
                    style_label = f"国服热门方案 {len(builds) + 1}"
                    if skill_note and len(builds) == 0:
                        style_label = f"国服热门 ({skill_note})"
                    builds.append(
                        {
                            "playstyle": style_label,
                            "win_rate": wr,
                            "core_items": item_names,
                            "situational_items": [],
                            "signature_items": item_names[:2],
                            "boots": boots_name,
                            "runes": skill_note or "国服高胜率加点",
                        }
                    )
                    if len(builds) >= 2:
                        break
        except (json.JSONDecodeError, ValueError):
            pass

    return {
        "dtstatdate": dtstatdate,
        "hero_augment_tiers": hero_augment_tiers,
        "top_augments": top_augments,
        "builds": builds,
    }


def _wr_to_aug_tier(win_rate: float) -> str:
    if win_rate >= 55.5:
        return "S+"
    if win_rate >= 53.0:
        return "S"
    if win_rate >= 50.5:
        return "A"
    if win_rate >= 48.0:
        return "B"
    return "C"


def sync_tencent_101_global(cache_dir: Path, timeout: float = 12.0) -> dict[str, Any]:
    """Fetch official Tencent 101 Guofu champions, items, 242 augments, and win-rate rankings."""
    import requests

    cache_dir.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update(_HEADERS)

    # 1. Rune rank (provides latest dtstatdate + 242 augment win rates)
    rune_resp = session.get(RUNE_RANK_URL, timeout=timeout)
    rune_resp.raise_for_status()
    dtstatdate, rune_stats = parse_rune_rank_payload(rune_resp.json())

    # 2. Kiwi augments dictionary
    kiwi_resp = session.get(KIWI_AUGMENTS_URL, timeout=timeout)
    kiwi_resp.raise_for_status()
    kiwi_map = parse_kiwi_augments(kiwi_resp.json())

    merged_augments: list[dict[str, Any]] = []
    for aug_id, info in kiwi_map.items():
        st = rune_stats.get(aug_id, {})
        wr = float(st.get("win_rate", 50.0))
        pr = float(st.get("pick_rate", 0.0))
        merged_augments.append(
            {
                "id": aug_id,
                "name": info["name"],
                "rarity": info["rarity"],
                "description": info["description"],
                "win_rate": wr,
                "pick_rate": pr,
                "tier": _wr_to_aug_tier(wr) if st else "B",
                "sample_games": 20000 if st else 300,
                "best_heroes": list(st.get("best_heroes", [])),
            }
        )
    if merged_augments:
        (cache_dir / "augments_101.json").write_text(
            json.dumps(merged_augments, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # 3. Hero rank (170+ champions Guofu win rates)
    hero_ranks: dict[str, dict[str, Any]] = {}
    dates_to_try = [dtstatdate] if dtstatdate else []
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
    if yesterday not in dates_to_try:
        dates_to_try.append(yesterday)

    for d_str in dates_to_try:
        try:
            hr_resp = session.get(HERO_RANK_URL.format(date=d_str), timeout=timeout)
            if hr_resp.status_code == 200:
                parsed = parse_hero_rank_payload(hr_resp.json())
                if parsed:
                    hero_ranks = parsed
                    break
        except (requests.RequestException, ValueError):
            continue

    if hero_ranks:
        (cache_dir / "hero_ranks_101.json").write_text(
            json.dumps(hero_ranks, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # 4. Hero list (170+ champions Chinese names + numeric keys)
    hl_resp = session.get(HERO_LIST_URL, timeout=timeout)
    hl_resp.raise_for_status()
    raw_heroes = hl_resp.json().get("hero", [])
    role_cap = {"mage": "Mage", "marksman": "Marksman", "tank": "Tank", "fighter": "Fighter", "assassin": "Assassin", "support": "Support"}
    champions: list[dict[str, Any]] = []
    for h in raw_heroes:
        if not isinstance(h, dict):
            continue
        key = str(h.get("heroId", "")).strip()
        cid = str(h.get("alias", "")).strip()
        name = str(h.get("name", "")).strip()
        title = str(h.get("title", "")).strip()
        roles = [role_cap.get(str(r).lower(), str(r)) for r in (h.get("roles") or [])]
        wr = float(hero_ranks.get(key, {}).get("win_rate", 50.0))
        if key and cid:
            champions.append(
                {
                    "key": key,
                    "id": cid,
                    "name": name,
                    "title": title,
                    "tags": roles,
                    "win_rate": wr,
                }
            )
    if champions:
        (cache_dir / "champions.json").write_text(
            json.dumps(champions, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # 5. Items dictionary
    it_resp = session.get(ITEMS_LIST_URL, timeout=timeout)
    it_resp.raise_for_status()
    raw_items = it_resp.json().get("items", [])
    items: list[dict[str, Any]] = []
    for it in raw_items:
        if not isinstance(it, dict):
            continue
        iid = str(it.get("itemId", "")).strip()
        iname = str(it.get("name", "")).strip()
        if iid and iname:
            try:
                gold_total = int(it.get("total", 0) or 0)
            except ValueError:
                gold_total = 0
            items.append(
                {
                    "id": iid,
                    "name": iname,
                    "plaintext": str(it.get("plaintext", "")),
                    "gold_total": gold_total,
                }
            )
    if items:
        (cache_dir / "items.json").write_text(
            json.dumps(items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return {
        "version": f"国服 {dtstatdate}" if dtstatdate else "国服最新",
        "dtstatdate": dtstatdate,
        "champion_count": len(champions),
        "item_count": len(items),
        "augment_count": len(merged_augments),
        "augments_synced": bool(merged_augments),
        "source": "tencent_101",
    }


def fetch_and_cache_hero_detail(
    champion_key: str,
    cache_dir: Path,
    items_by_id: dict[str, str],
    augments_by_id: dict[str, str],
    max_age_hours: float = 12.0,
    timeout: float = 8.0,
) -> dict[str, Any] | None:
    """Fetch and cache official Tencent 101 hero-specific augment tiers and builds."""
    import requests

    if not champion_key or not champion_key.isdigit():
        return None
    heroes_dir = cache_dir / "heroes_101"
    heroes_dir.mkdir(parents=True, exist_ok=True)
    cache_file = heroes_dir / f"{champion_key}.json"

    if cache_file.exists():
        try:
            age_hours = (time.time() - cache_file.stat().st_mtime) / 3600.0
            if age_hours < max_age_hours:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
                # Self-heal if an older cache stored raw numeric item IDs before items dictionary loaded
                has_raw_digits = any(
                    str(it).isdigit()
                    for b in (cached.get("builds") or [])
                    for it in (b.get("core_items") or [])
                )
                if not (has_raw_digits and items_by_id):
                    return cached
        except (OSError, json.JSONDecodeError):
            pass

    try:
        resp = requests.get(
            HERO_DETAIL_URL.format(champion_key=champion_key),
            headers=_HEADERS,
            timeout=timeout,
        )
        if resp.status_code != 200:
            return None
        parsed = parse_hero_detail_payload(resp.json(), items_by_id=items_by_id, augments_by_id=augments_by_id)
        if parsed and (parsed.get("hero_augment_tiers") or parsed.get("builds")):
            if items_by_id:
                cache_file.write_text(
                    json.dumps(parsed, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
            return parsed
    except (requests.RequestException, ValueError):
        return None
    return None
