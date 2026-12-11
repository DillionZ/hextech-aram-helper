from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Champion:
    """Represents a League of Legends champion."""

    key: str
    id: str
    name: str
    title: str = ""
    tags: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    win_rate: float = 50.0


@dataclass
class Item:
    """Represents a League of Legends item."""

    id: str
    name: str
    plaintext: str = ""
    gold_total: int = 0


@dataclass
class Augment:
    """Represents a Hextech / Arena augment with tier, win rate, and stage metadata."""

    id: str
    name: str
    tier: str = "B"
    rarity: str = "silver"
    tags: list[str] = field(default_factory=list)
    description: str = ""
    tip: str = ""
    win_rate: float = 50.0
    sample_games: int = 1000
    stage_weights: dict[str, float] = field(default_factory=dict)
    pick_rate: float = 0.0
    best_heroes: list[str] = field(default_factory=list)


@dataclass
class BuildPath:
    """Recommended item build for a champion playstyle."""

    playstyle: str
    core_items: list[str] = field(default_factory=list)
    situational_items: list[str] = field(default_factory=list)
    boots: str = ""
    runes: str = ""
    win_rate: float = 50.0
    signature_items: list[str] = field(default_factory=list)
    preferred_augment_tags: list[str] = field(default_factory=list)
    prerequisite_items: list[str] = field(default_factory=list)


@dataclass
class ChampionGuide:
    """Complete ARAM one-sheet guide for a champion."""

    champion_key: str
    champion_id: str
    champion_name: str
    role_tags: list[str] = field(default_factory=list)
    win_rate: float = 50.0
    summoner_spells: list[str] = field(default_factory=lambda: ["闪现", "标记"])
    builds: list[BuildPath] = field(default_factory=list)
    preferred_augment_tags: list[str] = field(default_factory=list)
    top_augments: list[str] = field(default_factory=list)
    tips: list[str] = field(default_factory=list)
    is_fallback: bool = False
    hero_augment_tiers: dict[str, dict] = field(default_factory=dict)
    data_source_date: str = ""


@dataclass
class BenchChampionInfo:
    """Win-rate summary for a champion in ChampSelect (self or bench)."""

    key: str
    id: str
    name: str
    win_rate: float
    tier: str
    is_current: bool = False


@dataclass
class PlaystyleDecision:
    """Live playstyle and effective build decision."""

    playstyle: str
    confidence: float
    is_confirmed: bool
    build: BuildPath
    override_reason: str = ""
    cheese_title: str = ""
    cheese_desc: str = ""
    haste_gap_note: str = ""


@dataclass
class StatAnvilAdvice:
    """Recommendation score and reason for a stat anvil shard (锻体碎片)."""

    name: str
    score: float
    reason: str
    is_recommended: bool = False


@dataclass
class AugmentMatch:
    """Result of matching and scoring one OCR-recognized card against known augments."""

    raw_text: str
    augment: Augment | None
    confidence: float
    synergy_score: float = 0.0
    total_score: float = 0.0
    is_recommended: bool = False
    reroll_advice: str = "留"
    better_prob: float = 0.0
    combo_notes: list[str] = field(default_factory=list)
    conflict_note: str = ""
    cheese_note: str = ""
    effective_win_rate: float = 50.0


@dataclass
class LcuCredentials:
    """Connection credentials discovered from the local LoL client."""

    port: int
    token: str
    pid: int | None = None


@dataclass
class LcuState:
    """Snapshot of the current League Client and Live Client state."""

    connected: bool = False
    phase: str = "Disconnected"
    champion_key: str | None = None
    champion_name: str | None = None
    bench_champion_keys: list[str] = field(default_factory=list)
    purchased_items: list[str] = field(default_factory=list)
    game_time: float = 0.0
    ability_haste: float = 0.0
