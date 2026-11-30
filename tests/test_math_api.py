import time
import unittest

from fastapi import HTTPException

import weihnachtsfeier as server
from game.math_challenge import MATH_TASKS


class MathApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        server._active_game = None

    async def _start_math_game(self):
        game = await server.create_game(
            server.CreateGameRequest(subject="mathematik")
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

    def _answers(self, values):
        return [
            {"task_id": task["id"], "answer": str(values.get(task["id"], ""))}
            for task in MATH_TASKS
        ]

    async def test_math_questions_are_public_but_answers_are_not(self):
        room_code, players = await self._start_math_game()
        state = await server.game_state(room_code)

        self.assertEqual(len(state["tasks"]), 4)
        self.assertTrue(all(set(task) == {"id", "prompt"} for task in state["tasks"]))
        self.assertIsNone(players[0]["code"])
        self.assertNotIn("answer", str(state).lower())
        self.assertTrue(all("math_results" not in player for player in state["players"]))

    async def test_partial_paper_answers_show_only_correctness(self):
        room_code, players = await self._start_math_game()
        values = {task["id"]: task["answer"] for task in MATH_TASKS}
        values["q1"] = "0"
        result = await server.submit_math_answers(
            server.AnswersRequest(
                room_code=room_code,
                token=players[0]["token"],
                answers=self._answers(values),
            )
        )

        self.assertEqual(result["repairs"], 3)
        self.assertFalse(result["results"][0]["correct"])
        self.assertTrue(all("answer" not in item for item in result["results"]))

    async def test_first_complete_math_solution_wins_and_tie_is_supported(self):
        room_code, players = await self._start_math_game()
        values = {task["id"]: task["answer"] for task in MATH_TASKS}
        results = []
        for player in players:
            results.append(
                await server.submit_math_answers(
                    server.AnswersRequest(
                        room_code=room_code,
                        token=player["token"],
                        answers=self._answers(values),
                    )
                )
            )

        self.assertEqual(results[0]["winner"], "player1")
        self.assertEqual(results[1]["winner"], "tie")
        self.assertEqual(results[1]["status"], "finished")

    async def test_late_answers_cannot_change_finished_score(self):
        room_code, players = await self._start_math_game()
        values = {task["id"]: task["answer"] for task in MATH_TASKS}
        await server.submit_math_answers(
            server.AnswersRequest(
                room_code=room_code,
                token=players[0]["token"],
                answers=self._answers(values),
            )
        )
        server._active_game["winner_at"] = time.time() - 2

        with self.assertRaises(HTTPException) as error:
            await server.submit_math_answers(
                server.AnswersRequest(
                    room_code=room_code,
                    token=players[1]["token"],
                    answers=self._answers(values),
                )
            )

        self.assertEqual(error.exception.status_code, 409)
        state = await server.game_state(room_code)
        self.assertEqual(state["winner"], "player1")
        self.assertEqual(state["players"][1]["repairs"], 0)

    async def test_probability_answer_accepts_fraction_and_decimal(self):
        room_code, players = await self._start_math_game()
        answers = self._answers({"q1": "2", "q2": "4", "q3": "0,3", "q4": "12"})
        result = await server.submit_math_answers(
            server.AnswersRequest(
                room_code=room_code,
                token=players[0]["token"],
                answers=answers,
            )
        )
        self.assertEqual(result["repairs"], 4)
        self.assertTrue(all(item["correct"] for item in result["results"]))

    async def test_math_answers_are_rejected_in_informatics_round(self):
        server._active_game = None
        game = await server.create_game(
            server.CreateGameRequest(subject="informatik")
        )
        player = await server.join_game(
            server.JoinRequest(room_code=game["room_code"], name="Ada")
        )
        with self.assertRaises(HTTPException) as error:
            await server.submit_math_answers(
                server.AnswersRequest(
                    room_code=game["room_code"],
                    token=player["token"],
                    answers=[],
                )
            )
        self.assertEqual(error.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
