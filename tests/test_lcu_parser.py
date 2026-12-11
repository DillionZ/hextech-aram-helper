from __future__ import annotations

import unittest

from hextech_aram.lcu.client import (
    parse_champ_select_session,
    parse_cmdline_args,
    parse_live_game_data,
    parse_lockfile,
)


class TestLcuParser(unittest.TestCase):
    def test_parse_lockfile_valid(self) -> None:
        creds = parse_lockfile("LeagueClient:12345:54321:secret_token_123:https")
        self.assertIsNotNone(creds)
        assert creds is not None
        self.assertEqual(creds.pid, 12345)
        self.assertEqual(creds.port, 54321)
        self.assertEqual(creds.token, "secret_token_123")

    def test_parse_lockfile_invalid(self) -> None:
        self.assertIsNone(parse_lockfile(""))
        self.assertIsNone(parse_lockfile("bad:format"))
        self.assertIsNone(parse_lockfile("LeagueClient:abc:54321:tok:https"))

    def test_parse_cmdline_args_valid(self) -> None:
        args = [
            "LeagueClientUx.exe",
            "--riotclient-auth-token=ignored",
            "--app-port=61234",
            "--remoting-auth-token=my_remoting_tok",
        ]
        creds = parse_cmdline_args(args, pid=999)
        self.assertIsNotNone(creds)
        assert creds is not None
        self.assertEqual(creds.port, 61234)
        self.assertEqual(creds.token, "my_remoting_tok")
        self.assertEqual(creds.pid, 999)

    def test_parse_cmdline_args_missing(self) -> None:
        self.assertIsNone(parse_cmdline_args(["LeagueClientUx.exe", "--app-port=61234"]))

    def test_parse_champ_select_session_with_bench(self) -> None:
        session = {
            "localPlayerCellId": 2,
            "myTeam": [
                {"cellId": 1, "championId": 99},
                {"cellId": 2, "championId": 145},
            ],
            "benchChampions": [
                {"championId": 101},
                {"championId": 21},
            ],
        }
        my_key, bench = parse_champ_select_session(session)
        self.assertEqual(my_key, "145")
        self.assertEqual(bench, ["101", "21"])

    def test_parse_live_game_data_items_and_haste(self) -> None:
        payload = {
            "activePlayer": {
                "summonerName": "PlayerOne",
                "championStats": {"abilityHaste": 65.0},
            },
            "gameData": {"gameTime": 420.5},
            "allPlayers": [
                {
                    "summonerName": "PlayerOne",
                    "championName": "虚空之女",
                    "items": [
                        {"displayName": "鬼索的狂暴之刃"},
                        {"displayName": "狂战士胫甲"},
                    ],
                }
            ],
        }
        champ, items, gtime, haste = parse_live_game_data(payload)
        self.assertEqual(champ, "虚空之女")
        self.assertEqual(items, ["鬼索的狂暴之刃", "狂战士胫甲"])
        self.assertAlmostEqual(gtime, 420.5)
        self.assertAlmostEqual(haste, 65.0)

    def test_parse_live_game_data_with_riot_id_tag_mismatch(self) -> None:
        payload = {
            "activePlayer": {
                "summonerName": "HappyGamer#CN1",
                "championStats": {"abilityHaste": 40.0},
            },
            "gameData": {"gameTime": 180.0},
            "allPlayers": [
                {
                    "summonerName": "HappyGamer",
                    "championName": "德玛西亚之力",
                    "items": [{"displayName": "三相之力"}],
                }
            ],
        }
        champ, items, gtime, haste = parse_live_game_data(payload)
        self.assertEqual(champ, "德玛西亚之力")
        self.assertEqual(items, ["三相之力"])
        self.assertAlmostEqual(haste, 40.0)

    def test_parse_malformed_inputs(self) -> None:
        self.assertEqual(parse_champ_select_session(None), (None, []))
        self.assertEqual(parse_live_game_data("bad"), (None, [], 0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
