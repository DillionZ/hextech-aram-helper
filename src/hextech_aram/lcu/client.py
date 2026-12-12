from __future__ import annotations

import base64
import logging
import os
import threading
from pathlib import Path
from typing import Any, Callable, Sequence

from hextech_aram.models import LcuCredentials, LcuState, LivePlayerInfo

logger = logging.getLogger(__name__)


def parse_lockfile(content: str) -> LcuCredentials | None:
    """Parse LeagueClient lockfile format: `name:pid:port:password:protocol`."""
    text = content.strip()
    if not text:
        return None
    parts = text.split(":")
    if len(parts) < 5:
        return None
    try:
        pid = int(parts[1])
        port = int(parts[2])
    except ValueError:
        return None
    token = parts[3].strip()
    if port <= 0 or not token:
        return None
    return LcuCredentials(port=port, token=token, pid=pid)


def parse_cmdline_args(cmdline: Sequence[str], pid: int | None = None) -> LcuCredentials | None:
    """Extract `--app-port` and `--remoting-auth-token` from LeagueClientUx args."""
    port: int | None = None
    token: str | None = None
    for arg in cmdline:
        if arg.startswith("--app-port="):
            raw_port = arg.split("=", 1)[1].strip().strip('"')
            try:
                port = int(raw_port)
            except ValueError:
                return None
        elif arg.startswith("--remoting-auth-token="):
            token = arg.split("=", 1)[1].strip().strip('"')
    if port and port > 0 and token:
        return LcuCredentials(port=port, token=token, pid=pid)
    return None


def parse_champ_select_session(session: Any) -> tuple[str | None, list[str]]:
    """
    Parse `/lol-champ-select/v1/session` JSON.
    Returns `(my_champion_key, bench_champion_keys)`.
    """
    if not isinstance(session, dict):
        return None, []

    my_champ: str | None = None
    local_cell = session.get("localPlayerCellId")
    for member in session.get("myTeam", []) or []:
        if isinstance(member, dict) and member.get("cellId") == local_cell:
            champ_id = member.get("championId") or member.get("championPickIntent") or 0
            try:
                if int(champ_id) > 0:
                    my_champ = str(int(champ_id))
            except (TypeError, ValueError):
                pass
            break

    bench_keys: list[str] = []
    for bench_entry in session.get("benchChampions", []) or []:
        if isinstance(bench_entry, dict):
            cid = bench_entry.get("championId") or 0
        else:
            cid = bench_entry
        try:
            if int(cid) > 0:
                bench_keys.append(str(int(cid)))
        except (TypeError, ValueError):
            continue

    return my_champ, bench_keys


def parse_live_game_snapshot(
    all_data: Any,
) -> tuple[str | None, list[str], float, float, list[LivePlayerInfo], list[LivePlayerInfo]]:
    """
    Parse Riot Live Client Data `/liveclientdata/allgamedata` JSON.
    Returns `(champion_name, purchased_item_names, game_time, ability_haste, enemies, allies)`.
    """
    if not isinstance(all_data, dict):
        return None, [], 0.0, 0.0, [], []

    active = all_data.get("activePlayer") or {}
    game_data = all_data.get("gameData") or {}
    game_time = float(game_data.get("gameTime", 0.0) or 0.0)

    stats = active.get("championStats") or {}
    ability_haste = float(stats.get("abilityHaste", 0.0) or 0.0)

    active_summoner = str(active.get("summonerName", "") or "").strip()
    active_riot_id = str(active.get("riotId", "") or "").strip()
    active_game_name = str(active.get("riotIdGameName", "") or "").strip()
    active_base = active_summoner.split("#", 1)[0].strip() if active_summoner else active_game_name

    champ_name: str | None = None
    items: list[str] = []
    all_players = [p for p in (all_data.get("allPlayers") or []) if isinstance(p, dict)]

    matched_player: dict[str, Any] | None = None
    for player in all_players:
        p_sum = str(player.get("summonerName", "") or "").strip()
        p_rid = str(player.get("riotId", "") or "").strip()
        p_gname = str(player.get("riotIdGameName", "") or "").strip()
        p_base = p_sum.split("#", 1)[0].strip() if p_sum else p_gname
        if (
            (active_summoner and p_sum == active_summoner)
            or (active_riot_id and p_rid == active_riot_id)
            or (active_game_name and p_gname == active_game_name)
            or (active_base and p_base == active_base)
        ):
            matched_player = player
            break

    if matched_player is None and len(all_players) == 1:
        matched_player = all_players[0]

    my_team = ""
    if matched_player is not None:
        my_team = str(matched_player.get("team", "") or "").strip().upper()
        if matched_player.get("championName"):
            champ_name = str(matched_player["championName"])
        for it in matched_player.get("items", []) or []:
            if isinstance(it, dict) and it.get("displayName"):
                items.append(str(it["displayName"]))

    enemies: list[LivePlayerInfo] = []
    allies: list[LivePlayerInfo] = []
    for player in all_players:
        p_champ = str(player.get("championName", "") or "").strip()
        if not p_champ:
            continue
        p_team = str(player.get("team", "") or "").strip().upper()
        p_items = [
            str(it["displayName"])
            for it in (player.get("items", []) or [])
            if isinstance(it, dict) and it.get("displayName")
        ]
        scores = player.get("scores") or {}
        is_self = player is matched_player
        info = LivePlayerInfo(
            champion_name=p_champ,
            team=p_team,
            items=p_items,
            kills=int(scores.get("kills", 0) or 0),
            deaths=int(scores.get("deaths", 0) or 0),
            assists=int(scores.get("assists", 0) or 0),
            is_active=is_self,
        )
        if my_team and p_team and p_team != my_team:
            enemies.append(info)
        elif not is_self and my_team and p_team == my_team:
            allies.append(info)

    return champ_name, items, game_time, ability_haste, enemies, allies


def parse_live_game_data(all_data: Any) -> tuple[str | None, list[str], float, float]:
    """
    Parse Riot Live Client Data `/liveclientdata/allgamedata` JSON.
    Returns `(champion_name, purchased_item_names, game_time, ability_haste)`.
    """
    champ_name, items, game_time, ability_haste, _, _ = parse_live_game_snapshot(all_data)
    return champ_name, items, game_time, ability_haste


def _candidate_lockfiles() -> list[Path]:
    candidates: list[Path] = []
    for drive in ("C:", "D:", "E:", "F:"):
        candidates.extend(
            [
                Path(f"{drive}/Riot Games/League of Legends/lockfile"),
                Path(f"{drive}/WeGameApps/英雄联盟/LeagueClient/lockfile"),
                Path(f"{drive}/Program Files/Tencent/英雄联盟/LeagueClient/lockfile"),
                Path(f"{drive}/英雄联盟/LeagueClient/lockfile"),
            ]
        )
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates.append(Path(local_app_data) / "Riot Games" / "League of Legends" / "lockfile")
    return candidates


def discover_lcu_credentials() -> LcuCredentials | None:
    """Discover active LCU credentials from running LeagueClientUx process or lockfile."""
    import psutil

    target_names = {"leagueclientux.exe", "leagueclientux"}
    try:
        for proc in psutil.process_iter(["pid", "name", "cmdline", "exe"]):
            name = (proc.info.get("name") or "").lower()
            if name not in target_names:
                continue
            cmdline = proc.info.get("cmdline") or []
            creds = parse_cmdline_args(cmdline, pid=proc.info.get("pid"))
            if creds:
                return creds
            exe_path = proc.info.get("exe")
            if exe_path:
                lock_path = Path(exe_path).parent / "lockfile"
                if lock_path.exists():
                    creds = parse_lockfile(lock_path.read_text(encoding="utf-8", errors="ignore"))
                    if creds:
                        return creds
    except (psutil.Error, OSError) as exc:
        logger.debug("Process inspection failed: %s", exc)

    for lock_path in _candidate_lockfiles():
        if lock_path.exists():
            try:
                creds = parse_lockfile(lock_path.read_text(encoding="utf-8", errors="ignore"))
                if creds:
                    return creds
            except OSError:
                continue
    return None


class LcuClient:
    """Minimal read-only HTTP client for the local League Client Update (LCU) API."""

    def __init__(self, credentials: LcuCredentials, timeout: float = 1.5) -> None:
        import requests
        import urllib3

        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        self.credentials = credentials
        self.base_url = f"https://127.0.0.1:{credentials.port}"
        self.timeout = timeout
        raw = f"riot:{credentials.token}".encode("utf-8")
        encoded = base64.b64encode(raw).decode("ascii")
        self._session = requests.Session()
        self._session.verify = False
        self._session.headers.update({"Authorization": f"Basic {encoded}"})

    def get_json(self, path: str) -> Any:
        resp = self._session.get(f"{self.base_url}{path}", timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()

    def get_gameflow_phase(self) -> str:
        data = self.get_json("/lol-gameflow/v1/gameflow-phase")
        return str(data) if data is not None else "Unknown"

    def get_champ_select_info(self) -> tuple[str | None, list[str]]:
        session = self.get_json("/lol-champ-select/v1/session")
        return parse_champ_select_session(session)

    def get_live_game_snapshot(
        self,
    ) -> tuple[str | None, list[str], float, float, list[LivePlayerInfo], list[LivePlayerInfo]]:
        import requests

        try:
            resp = requests.get(
                "https://127.0.0.1:2999/liveclientdata/allgamedata",
                verify=False,
                timeout=0.8,
            )
            if resp.status_code != 200:
                return None, [], 0.0, 0.0, [], []
            return parse_live_game_snapshot(resp.json())
        except (requests.RequestException, ValueError):
            return None, [], 0.0, 0.0, [], []

    def get_live_game_state(self) -> tuple[str | None, list[str], float, float]:
        champ_name, items, game_time, ability_haste, _, _ = self.get_live_game_snapshot()
        return champ_name, items, game_time, ability_haste


class LcuWatcher:
    """Background poller that emits LcuState updates whenever phase, bench, items, or champion changes."""

    def __init__(
        self,
        on_state_changed: Callable[[LcuState], None],
        poll_interval: float = 1.5,
    ) -> None:
        self._on_state_changed = on_state_changed
        self._poll_interval = poll_interval
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_state = LcuState()
        self._client: LcuClient | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="LcuWatcher", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    def _run(self) -> None:
        while not self._stop_event.is_set():
            state = self._poll_once()
            if state != self._last_state:
                self._last_state = state
                try:
                    self._on_state_changed(state)
                except Exception as exc:  # pragma: no cover
                    logger.warning("LCU state callback failed: %s", exc)
            self._stop_event.wait(self._poll_interval)

    def _poll_once(self) -> LcuState:
        import requests

        if self._client is None:
            creds = discover_lcu_credentials()
            if creds is None:
                return LcuState(connected=False, phase="未检测到客户端")
            self._client = LcuClient(creds)

        try:
            phase = self._client.get_gameflow_phase()
        except requests.RequestException:
            self._client = None
            return LcuState(connected=False, phase="客户端已断开")

        champion_key: str | None = None
        champion_name: str | None = None
        bench_keys: list[str] = []
        purchased_items: list[str] = []
        game_time = 0.0
        ability_haste = 0.0

        enemies: list[LivePlayerInfo] = []
        allies: list[LivePlayerInfo] = []

        if phase == "ChampSelect":
            try:
                champion_key, bench_keys = self._client.get_champ_select_info()
            except requests.RequestException:
                champion_key, bench_keys = None, []
        elif phase in {"InProgress", "Reconnect"}:
            champion_name, purchased_items, game_time, ability_haste, enemies, allies = (
                self._client.get_live_game_snapshot()
            )
            champion_key = self._last_state.champion_key

        return LcuState(
            connected=True,
            phase=phase,
            champion_key=champion_key,
            champion_name=champion_name,
            bench_champion_keys=bench_keys,
            purchased_items=purchased_items,
            game_time=game_time,
            ability_haste=ability_haste,
            enemies=enemies,
            allies=allies,
        )
