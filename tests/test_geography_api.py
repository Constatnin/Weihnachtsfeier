import time
import unittest

from fastapi import HTTPException

import weihnachtsfeier as server
from game.geography_challenge import GEOGRAPHY_TASKS


class GeographyApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        server._active_game = None

    async def _start_geography_game(self):
        game = await server.create_game(
            server.CreateGameRequest(subject="geografie")
        )
        room_code = game["room_code"]
        players = []
        for name in ("Ada", "Grace"):
            players.append(
                await server.join_game(
                    server.JoinRequest(room_code=room_code, name=name)
                )
            )
        await server.begin_game(server.RoomRequest(room_code=room_code))
        server._active_game["status"] = "playing"
        server._active_game["starts_at"] = time.time() - 1
        return room_code, players

    def _answers(self, values=None):
        values = values or {}
        return [
            {"task_id": task["id"], "answer": values.get(task["id"], "")}
            for task in GEOGRAPHY_TASKS
        ]

    def _correct_answers(self):
        return {task["id"]: task["answer"] for task in GEOGRAPHY_TASKS}

    async def test_questions_are_public_without_answer_keys(self):
        room_code, players = await self._start_geography_game()
        state = await server.game_state(room_code)

        self.assertEqual(state["subject"], "geografie")
        self.assertEqual(len(state["geography_tasks"]), 5)
        self.assertTrue(
            all(
                set(task) == {"id", "prompt", "options"}
                and all(set(option) == {"id", "text"} for option in task["options"])
                for task in state["geography_tasks"]
            )
        )
        self.assertNotIn("answer", str(state).lower())
        self.assertIsNone(players[0]["code"])
        self.assertEqual(state["players"][0]["checks"], [])

    async def test_incorrect_geography_answer_does_not_count_or_reveal_solution(self):
        room_code, players = await self._start_geography_game()
        answers = self._correct_answers()
        answers["g1"] = "a"

        result = await server.submit_geography_answers(
            server.GeographyAnswersRequest(
                room_code=room_code,
                token=players[0]["token"],
                answers=self._answers(answers),
            )
        )

        self.assertEqual(result["repairs"], 4)
        self.assertFalse(result["results"][0]["correct"])
        self.assertTrue(all(set(item) == {"id", "correct"} for item in result["results"]))
        self.assertEqual(result["status"], "playing")

    async def test_first_complete_solution_wins_and_simultaneous_finish_is_a_tie(self):
        room_code, players = await self._start_geography_game()
        results = []
        for player in players:
            results.append(
                await server.submit_geography_answers(
                    server.GeographyAnswersRequest(
                        room_code=room_code,
                        token=player["token"],
                        answers=self._answers(self._correct_answers()),
                    )
                )
            )

        self.assertEqual(results[0]["winner"], "player1")
        self.assertEqual(results[1]["winner"], "tie")
        self.assertEqual(results[1]["status"], "finished")

    async def test_invalid_selection_and_foreign_subject_are_rejected(self):
        room_code, players = await self._start_geography_game()
        answers = self._answers()
        answers[0]["answer"] = "x"
        with self.assertRaises(HTTPException) as invalid_answer:
            await server.submit_geography_answers(
                server.GeographyAnswersRequest(
                    room_code=room_code,
                    token=players[0]["token"],
                    answers=answers,
                )
            )
        self.assertEqual(invalid_answer.exception.status_code, 422)

        await server.create_game(server.CreateGameRequest(subject="mathematik"))
        with self.assertRaises(HTTPException) as wrong_subject:
            await server.submit_geography_answers(
                server.GeographyAnswersRequest(
                    room_code=server._active_game["room_code"],
                    token="a" * 24,
                    answers=[],
                )
            )
        self.assertEqual(wrong_subject.exception.status_code, 409)

    async def test_geography_answers_require_the_player_token(self):
        room_code, _ = await self._start_geography_game()
        with self.assertRaises(HTTPException) as error:
            await server.submit_geography_answers(
                server.GeographyAnswersRequest(
                    room_code=room_code,
                    token="invalid-token-" + "x" * 20,
                    answers=self._answers(),
                )
            )
        self.assertEqual(error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
