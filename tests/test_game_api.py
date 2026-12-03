import time
import unittest

from fastapi import HTTPException

import weihnachtsfeier as server
from game.challenge import BUGGY_CODE, REFERENCE_CODE


class GameApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        server._active_game = None

    async def _join_both(self, subject="informatik"):
        created = await server.create_game(
            server.CreateGameRequest(subject=subject)
        )
        room_code = created["room_code"]
        left = await server.join_game(
            server.JoinRequest(room_code=room_code, name="Ada")
        )
        right = await server.join_game(
            server.JoinRequest(room_code=room_code, name="Grace")
        )
        return room_code, left, right

    async def test_live_progress_is_visible_on_projector_state(self):
        room_code, left, right = await self._join_both()
        self.assertEqual(left["player"], "player1")
        self.assertEqual(right["player"], "player2")

        await server.begin_game(server.RoomRequest(room_code=room_code))
        server._active_game["status"] = "playing"
        server._active_game["starts_at"] = time.time() - 1
        progress = await server.report_activity(
            server.CodeRequest(
                room_code=room_code,
                token=left["token"],
                code=BUGGY_CODE,
            )
        )
        state = await server.game_state(room_code)

        self.assertFalse(progress["syntax_ok"])
        self.assertIn("SyntaxError in Zeile", progress["diagnostics"][0])
        self.assertEqual(state["players"][0]["name"], "Ada")
        self.assertIn("Syntaxfehler", state["players"][0]["activity"])
        self.assertEqual(state["players"][0]["diagnostics"], progress["diagnostics"])

    async def test_only_authenticated_players_can_submit(self):
        room_code, left, _ = await self._join_both()
        await server.begin_game(server.RoomRequest(room_code=room_code))
        server._active_game["status"] = "playing"
        server._active_game["starts_at"] = time.time() - 1

        with self.assertRaises(HTTPException) as error:
            await server.report_activity(
                server.CodeRequest(
                    room_code=room_code,
                    token="not-a-valid-player-token",
                    code=BUGGY_CODE,
                )
            )
        self.assertEqual(error.exception.status_code, 403)

    async def test_hints_advance_every_minute_without_progress(self):
        room_code, left, _ = await self._join_both()
        await server.begin_game(server.RoomRequest(room_code=room_code))
        server._active_game["status"] = "playing"
        player = server._active_game["players"]["player1"]
        player["last_progress_at"] = time.time()

        initial = await server.report_activity(
            server.CodeRequest(
                room_code=room_code,
                token=left["token"],
                code=BUGGY_CODE,
            )
        )
        self.assertFalse(initial["hints_unlocked"])
        self.assertEqual(initial["tips"], [])
        self.assertIn("SyntaxError", initial["diagnostics"][0])

        player["last_progress_at"] = time.time() - server.HINT_DELAY_SECONDS + 1
        state = await server.game_state(room_code)
        player_state = state["players"][0]
        self.assertFalse(player_state["hints_unlocked"])
        self.assertEqual(player_state["tips"], [])

        player["last_progress_at"] = time.time() - server.HINT_DELAY_SECONDS - 1
        state = await server.game_state(room_code)
        player_state = state["players"][0]
        self.assertTrue(player_state["hints_unlocked"])
        self.assertEqual(player_state["hint_level"], 1)
        self.assertTrue(any("markierte Zeile" in tip for tip in player_state["tips"]))

        player["last_progress_at"] = time.time() - 2 * server.HINT_DELAY_SECONDS - 1
        state = await server.game_state(room_code)
        player_state = state["players"][0]
        self.assertEqual(player_state["hint_level"], 2)
        self.assertTrue(any("== verglichen" in tip for tip in player_state["tips"]))
        self.assertFalse(any(check["message"] for check in player_state["checks"]))

        source = BUGGY_CODE.replace(
            'eintrag["kind"] = kind',
            'eintrag["kind"] == kind',
        )
        await server.report_activity(
            server.CodeRequest(room_code=room_code, token=left["token"], code=source)
        )
        self.assertFalse(player["hints_unlocked"])
        player["last_progress_at"] = time.time() - server.HINT_DELAY_SECONDS - 1
        state = await server.game_state(room_code)
        player_state = state["players"][0]
        self.assertTrue(player_state["hints_unlocked"])
        self.assertTrue(any("Felder" in tip for tip in player_state["tips"]))
        self.assertFalse(player_state["checks"][0]["message"])

        player["last_progress_at"] = time.time() - 3 * server.HINT_DELAY_SECONDS - 1
        state = await server.game_state(room_code)
        player_state = state["players"][0]
        self.assertEqual(player_state["hint_level"], 3)
        self.assertTrue(player_state["checks"][0]["message"])

    async def test_progress_resets_hint_delay_and_hides_task_hints(self):
        room_code, left, _ = await self._join_both()
        await server.begin_game(server.RoomRequest(room_code=room_code))
        server._active_game["status"] = "playing"
        player = server._active_game["players"]["player1"]
        player["last_progress_at"] = time.time() - server.HINT_DELAY_SECONDS - 1
        player["hints_unlocked"] = True
        source = BUGGY_CODE.replace(
            'eintrag["kind"] = kind',
            'eintrag["kind"] == kind',
        )

        result = await server.report_activity(
            server.CodeRequest(
                room_code=room_code,
                token=left["token"],
                code=source,
            )
        )

        self.assertEqual(result["repairs"], 1)
        self.assertFalse(result["hints_unlocked"])
        self.assertEqual(result["tips"], [])
        self.assertTrue(all(not check["message"] for check in result["checks"] if not check["passed"]))

    async def test_simultaneous_finish_is_a_tie(self):
        room_code, left, right = await self._join_both()
        await server.begin_game(server.RoomRequest(room_code=room_code))
        server._active_game["status"] = "playing"
        server._active_game["starts_at"] = time.time() - 1

        first = await server.run_program(
            server.CodeRequest(room_code=room_code, token=left["token"], code=REFERENCE_CODE)
        )
        second = await server.run_program(
            server.CodeRequest(room_code=room_code, token=right["token"], code=REFERENCE_CODE)
        )

        self.assertEqual(first["winner"], "player1")
        self.assertEqual(second["winner"], "tie")
        self.assertIn("Weihnachten", second["expected_output"])


if __name__ == "__main__":
    unittest.main()
