from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from hextech_aram.config import default_data_dir
from hextech_aram.data.tencent_101 import sync_tencent_101_global

logger = logging.getLogger(__name__)

DDRAGON_VERSIONS_URL = "https://ddragon.leagueoflegends.com/api/versions.json"
DDRAGON_CHAMPION_URL = "https://ddragon.leagueoflegends.com/cdn/{version}/data/zh_CN/champion.json"
DDRAGON_ITEM_URL = "https://ddragon.leagueoflegends.com/cdn/{version}/data/zh_CN/item.json"
CDRAGON_ARENA_URL = "https://raw.communitydragon.org/latest/cdragon/arena/zh_cn.json"

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(text: str) -> str:
    return _HTML_TAG_RE.sub("", text).replace("@", "").strip()


def sync_official_data(
    cache_dir: Path | None = None,
    timeout: float = 12.0,
    remote_data_base_url: str = "",
) -> dict[str, Any]:
    """
    Sync official LoL Hextech ARAM data.
    Primary source: Tencent 101.qq.com Guofu live data (242 augments + 170+ hero win rates).
    Fallback: Riot Data Dragon + CommunityDragon.
    """
    import requests

    target_dir = cache_dir or (default_data_dir() / "cache")
    target_dir.mkdir(parents=True, exist_ok=True)

    meta: dict[str, Any] | None = None
    try:
        meta = sync_tencent_101_global(target_dir, timeout=timeout)
    except Exception as exc:
        logger.warning("Tencent 101 sync failed, falling back to Data Dragon: %s", exc)
        meta = None

    if meta is None:
        meta = _sync_ddragon_fallback(target_dir, timeout=timeout)

    # Optional remote JSON hot-update (synergies.json / guides.json / augment_tiers.json)
    remote_rules_synced = False
    base_url = remote_data_base_url.strip().rstrip("/")
    if base_url:
        synced_count = 0
        for fname in ("guides.json", "augment_tiers.json", "synergies.json"):
            try:
                r = requests.get(f"{base_url}/{fname}", timeout=timeout)
                if r.status_code == 200:
                    parsed = r.json()
                    if isinstance(parsed, (dict, list)) and parsed:
                        (target_dir / fname).write_text(
                            json.dumps(parsed, ensure_ascii=False, indent=2),
                            encoding="utf-8",
                        )
                        synced_count += 1
            except (requests.RequestException, ValueError):
                continue
        remote_rules_synced = synced_count > 0

    meta["remote_rules_synced"] = remote_rules_synced
    (target_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return meta


def _sync_ddragon_fallback(target_dir: Path, timeout: float) -> dict[str, Any]:
    import requests

    versions_resp = requests.get(DDRAGON_VERSIONS_URL, timeout=timeout)
    versions_resp.raise_for_status()
    versions = versions_resp.json()
    if not isinstance(versions, list) or not versions:
        raise ValueError("Data Dragon versions.json returned an empty list")
    latest_version = str(versions[0])

    champ_resp = requests.get(DDRAGON_CHAMPION_URL.format(version=latest_version), timeout=timeout)
    champ_resp.raise_for_status()
    champ_raw = champ_resp.json().get("data", {})
    champions: list[dict[str, Any]] = []
    for champ_id, info in champ_raw.items():
        champions.append(
            {
                "key": str(info.get("key", "")),
                "id": str(info.get("id", champ_id)),
                "name": str(info.get("name", champ_id)),
                "title": str(info.get("title", "")),
                "tags": list(info.get("tags", [])),
            }
        )
    (target_dir / "champions.json").write_text(
        json.dumps(champions, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    item_resp = requests.get(DDRAGON_ITEM_URL.format(version=latest_version), timeout=timeout)
    item_resp.raise_for_status()
    item_raw = item_resp.json().get("data", {})
    items: list[dict[str, Any]] = []
    for item_id, info in item_raw.items():
        gold = info.get("gold", {})
        items.append(
            {
                "id": str(item_id),
                "name": str(info.get("name", "")),
                "plaintext": str(info.get("plaintext", "")),
                "gold_total": int(gold.get("total", 0)) if isinstance(gold, dict) else 0,
            }
        )
    (target_dir / "items.json").write_text(
        json.dumps(items, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    augments: list[dict[str, Any]] = []
    augments_synced = False
    try:
        aug_resp = requests.get(CDRAGON_ARENA_URL, timeout=timeout)
        if aug_resp.status_code == 200:
            aug_payload = aug_resp.json()
            raw_list = aug_payload.get("augments", []) if isinstance(aug_payload, dict) else []
            for entry in raw_list:
                name = str(entry.get("name", "")).strip()
                if not name:
                    continue
                augments.append(
                    {
                        "id": str(entry.get("id", name)),
                        "name": name,
                        "rarity": _map_rarity(entry.get("rarity", 0)),
                        "description": _strip_html(str(entry.get("desc", ""))),
                    }
                )
            if augments:
                (target_dir / "augments.json").write_text(
                    json.dumps(augments, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                augments_synced = True
    except (requests.RequestException, ValueError):
        augments_synced = False

    return {
        "version": latest_version,
        "champion_count": len(champions),
        "item_count": len(items),
        "augment_count": len(augments),
        "augments_synced": augments_synced,
        "source": "ddragon",
    }


def _map_rarity(raw_rarity: Any) -> str:
    if isinstance(raw_rarity, str):
        lowered = raw_rarity.lower()
        if "prismatic" in lowered or "kprismatic" in lowered:
            return "prismatic"
        if "gold" in lowered or "kgold" in lowered:
            return "gold"
        return "silver"
    mapping = {0: "silver", 1: "gold", 2: "prismatic", 4: "gold", 8: "prismatic"}
    try:
        return mapping.get(int(raw_rarity), "silver")
    except (TypeError, ValueError):
        return "silver"
