"""LAN-hosted web server for Operation Weihnachtsmann."""

import asyncio
import ipaddress
import secrets
import socket
import time
from fractions import Fraction
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from game.challenge import BUGGY_CODE, CHECKS, EXPECTED_OUTPUT
from game.checker import check_code
from game.geography_challenge import GEOGRAPHY_TASKS
from game.history_challenge import HISTORY_TASKS
from game.math_challenge import MATH_TASKS

ROOT = Path(__file__).resolve().parent
PORT = 8000
TIE_WINDOW_SECONDS = 0.5
HINT_DELAY_SECONDS = 60
_INITIAL_CHALLENGE_RESULT = check_code(BUGGY_CODE)
app = FastAPI(title="Operation Weihnachtsmann")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

_game_lock = asyncio.Lock()
_active_game = None


class JoinRequest(BaseModel):
    room_code: str = Field(min_length=8, max_length=8)
    name: str = Field(min_length=1, max_length=32)


class CreateGameRequest(BaseModel):
    subject: Literal["informatik", "mathematik", "geografie", "geschichte"]


class RoomRequest(BaseModel):
    room_code: str = Field(min_length=8, max_length=8)


class CodeRequest(BaseModel):
    room_code: str = Field(min_length=8, max_length=8)
    token: str = Field(min_length=20, max_length=64)
    code: str = Field(max_length=12000)


class MathAnswer(BaseModel):
    task_id: str = Field(min_length=1, max_length=32)
    answer: str = Field(max_length=100)


class AnswersRequest(BaseModel):
    room_code: str = Field(min_length=8, max_length=8)
    token: str = Field(min_length=20, max_length=64)
    answers: list[MathAnswer] = Field(max_length=4)


class MathActivityRequest(BaseModel):
    room_code: str = Field(min_length=8, max_length=8)
    token: str = Field(min_length=20, max_length=64)
    activity: Literal["Rechnet auf Papier", "Trägt Antworten ein"]


class GeographyAnswer(BaseModel):
    task_id: str = Field(min_length=1, max_length=32)
    answer: str = Field(max_length=8)


class GeographyAnswersRequest(BaseModel):
    room_code: str = Field(min_length=8, max_length=8)
    token: str = Field(min_length=20, max_length=64)
    answers: list[GeographyAnswer] = Field(max_length=5)


class GeographyActivityRequest(BaseModel):
    room_code: str = Field(min_length=8, max_length=8)
    token: str = Field(min_length=20, max_length=64)
    activity: Literal["Liest die Expeditionsfragen", "Wählt Antworten aus"]


class HistoryAnswer(GeographyAnswer):
    pass


class HistoryAnswersRequest(BaseModel):
    room_code: str = Field(min_length=8, max_length=8)
    token: str = Field(min_length=20, max_length=64)
    answers: list[HistoryAnswer] = Field(max_length=5)


class HistoryActivityRequest(BaseModel):
    room_code: str = Field(min_length=8, max_length=8)
    token: str = Field(min_length=20, max_length=64)
    activity: Literal["Liest die Zeitreise-Fragen", "Ordnet die Geschichte ein"]


@app.get("/")
async def projector_page():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/play")
async def teacher_page():
    return FileResponse(ROOT / "static" / "index.html")


@app.post("/api/game")
async def create_game(request: CreateGameRequest):
    global _active_game
    async with _game_lock:
        room_code = secrets.token_hex(4).upper()
        _active_game = {
            "room_code": room_code,
            "subject": request.subject,
            "status": "waiting",
            "starts_at": None,
            "winner": None,
            "winner_at": None,
            "players": {
                player_id: {
                    "id": player_id,
                    "name": None,
                    "token": None,
                    "repairs": 0,
                    "total": _total_for_subject(request.subject),
                    "syntax_ok": (
                        _INITIAL_CHALLENGE_RESULT["syntax_ok"]
                        if request.subject == "informatik"
                        else True
                    ),
                    "checks": (
                        _INITIAL_CHALLENGE_RESULT["checks"]
                        if request.subject == "informatik"
                        else []
                    ),
                    "diagnostics": (
                        [_INITIAL_CHALLENGE_RESULT["syntax_error"]]
                        if request.subject == "informatik"
                        and _INITIAL_CHALLENGE_RESULT["syntax_error"]
                        else []
                    ),
                    "syntax_error": (
                        _INITIAL_CHALLENGE_RESULT["syntax_error"]
                        if request.subject == "informatik"
                        else None
                    ),
                    "tips": (
                        _INITIAL_CHALLENGE_RESULT["tips"]
                        if request.subject == "informatik"
                        else []
                    ),
                    "hints_unlocked": False,
                    "hint_level": 0,
                    "hint_stages": (
                        _INITIAL_CHALLENGE_RESULT["hint_stages"]
                        if request.subject == "informatik"
                        else []
                    ),
                    "last_progress_at": None,
                    "math_results": [False] * len(MATH_TASKS),
                    "geography_results": [False] * len(GEOGRAPHY_TASKS),
                    "history_results": [False] * len(HISTORY_TASKS),
                    "code_lines": 0,
                    "activity": "Wartet auf Beitritt",
                }
                for player_id in ("player1", "player2")
            },
        }
        addresses = _lan_addresses()
        return {
            "room_code": room_code,
            "subject": request.subject,
            "join_urls": [f"http://{address}:{PORT}/play" for address in addresses],
            "state": _public_state(_active_game),
        }


@app.post("/api/join")
async def join_game(request: JoinRequest):
    global _active_game
    name = request.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Bitte einen Namen eingeben.")

    async with _game_lock:
        game = _require_game(request.room_code)
        if game["status"] != "waiting":
            raise HTTPException(status_code=409, detail="Diese Runde nimmt keine Mitspieler mehr auf.")
        player = next(
            (slot for slot in game["players"].values() if slot["token"] is None),
            None,
        )
        if player is None:
            raise HTTPException(status_code=409, detail="Beide Plätze sind bereits belegt.")
        token = secrets.token_urlsafe(24)
        player["name"] = name
        player["token"] = token
        player["activity"] = (
            "Rechnet auf Papier"
            if game["subject"] == "mathematik"
            else "Bereitet die Polarmission vor"
            if game["subject"] == "geografie"
            else "Bereitet die Zeitreise vor"
            if game["subject"] == "geschichte"
            else "Verbunden – wartet auf den Start"
        )
        return {
            "player": player["id"],
            "name": name,
            "token": token,
            "room_code": game["room_code"],
            "code": BUGGY_CODE if game["subject"] == "informatik" else None,
            "state": _public_state(game),
        }


@app.post("/api/begin")
async def begin_game(request: RoomRequest):
    async with _game_lock:
        game = _require_game(request.room_code)
        if game["status"] != "waiting":
            raise HTTPException(status_code=409, detail="Diese Runde wurde bereits gestartet.")
        if any(slot["token"] is None for slot in game["players"].values()):
            raise HTTPException(status_code=409, detail="Es müssen erst beide Lehrkräfte beitreten.")
        game["starts_at"] = time.time() + 5
        game["status"] = "countdown"
        for slot in game["players"].values():
            slot["last_progress_at"] = game["starts_at"]
            slot["activity"] = (
                "Der Countdown läuft"
                if game["subject"] == "informatik"
                else "Macht euch für die Polarmission bereit"
                if game["subject"] == "geografie"
                else "Macht euch für die Zeitreise bereit"
                if game["subject"] == "geschichte"
                else "Bereitet Stift und Papier vor"
            )
        return _public_state(game)


@app.get("/api/state")
async def game_state(room_code: str = Query(min_length=8, max_length=8)):
    async with _game_lock:
        game = _require_game(room_code)
        _refresh_game(game)
        return _public_state(game)


@app.post("/api/activity")
async def report_activity(request: CodeRequest):
    async with _game_lock:
        game = _require_game(request.room_code)
        _refresh_game(game)
        if game["status"] != "playing":
            raise HTTPException(status_code=409, detail="Das Spiel läuft noch nicht.")
        if game["subject"] != "informatik":
            raise HTTPException(status_code=409, detail="Diese Runde spielt kein Informatikspiel.")
        player = _player_from_token(game, request.token)
        result = _check_player_code(player, request.code)
        player["activity"] = (
            "Syntaxfehler – sucht den Tippfehler"
            if not result["syntax_ok"]
            else f"Bearbeitet den Code · {result['repairs']}/{result['total']} Aufgaben"
        )
        return _player_feedback(player, result)


@app.post("/api/math-activity")
async def report_math_activity(request: MathActivityRequest):
    async with _game_lock:
        game = _require_game(request.room_code)
        _refresh_game(game)
        if game["status"] != "playing":
            raise HTTPException(status_code=409, detail="Das Spiel läuft noch nicht.")
        if game["subject"] != "mathematik":
            raise HTTPException(status_code=409, detail="Diese Runde spielt Informatik.")
        player = _player_from_token(game, request.token)
        player["activity"] = request.activity
        return {"ok": True}


@app.post("/api/math-answers")
async def submit_math_answers(request: AnswersRequest):
    received_at = time.time()
    async with _game_lock:
        game = _require_game(request.room_code)
        _refresh_game(game)
        if game["status"] not in ("playing", "finished"):
            raise HTTPException(status_code=409, detail="Das Spiel läuft noch nicht.")
        if game["subject"] != "mathematik":
            raise HTTPException(status_code=409, detail="Diese Runde spielt Informatik.")
        player = _player_from_token(game, request.token)

        submitted = {}
        task_ids = {task["id"] for task in MATH_TASKS}
        for answer in request.answers:
            if answer.task_id not in task_ids or answer.task_id in submitted:
                raise HTTPException(status_code=422, detail="Ungültige oder doppelte Aufgabennummer.")
            submitted[answer.task_id] = _normalize_answer(answer.answer)

        results = [
            {
                "id": task["id"],
                "correct": _normalize_answer(submitted.get(task["id"], ""))
                == _normalize_answer(task["answer"]),
            }
            for task in MATH_TASKS
        ]
        complete = all(result["correct"] for result in results)
        if (
            game["status"] == "finished"
            and player["id"] != game["winner"]
            and (
                not complete
                or game["winner"] == "tie"
                or game["winner_at"] is None
                or abs(received_at - game["winner_at"]) > TIE_WINDOW_SECONDS
            )
        ):
            raise HTTPException(status_code=409, detail="Die Runde ist bereits beendet.")

        player["math_results"] = [result["correct"] for result in results]
        player["repairs"] = sum(player["math_results"])
        player["total"] = len(MATH_TASKS)
        player["activity"] = (
            "Alle Aufgaben richtig!"
            if complete
            else f"Papierlösungen geprüft · {player['repairs']}/{player['total']} richtig"
        )
        if complete:
            _record_winner(game, player, received_at)

        return {
            "results": results,
            "repairs": player["repairs"],
            "total": player["total"],
            "status": game["status"],
            "winner": game["winner"],
            "players": _public_state(game)["players"],
        }


@app.post("/api/geography-activity")
async def report_geography_activity(request: GeographyActivityRequest):
    async with _game_lock:
        game = _require_game(request.room_code)
        _refresh_game(game)
        if game["status"] != "playing":
            raise HTTPException(status_code=409, detail="Das Spiel läuft noch nicht.")
        if game["subject"] != "geografie":
            raise HTTPException(status_code=409, detail="Diese Runde spielt kein Geografiequiz.")
        player = _player_from_token(game, request.token)
        player["activity"] = request.activity
        return {"ok": True}


@app.post("/api/geography-answers")
async def submit_geography_answers(request: GeographyAnswersRequest):
    return await _submit_choice_answers(
        request,
        subject="geografie",
        tasks=GEOGRAPHY_TASKS,
        result_field="geography_results",
        complete_activity="Polarmission abgeschlossen!",
        progress_label="Polarmission geprüft",
    )


@app.post("/api/history-activity")
async def report_history_activity(request: HistoryActivityRequest):
    async with _game_lock:
        game = _require_game(request.room_code)
        _refresh_game(game)
        if game["status"] != "playing":
            raise HTTPException(status_code=409, detail="Das Spiel läuft noch nicht.")
        if game["subject"] != "geschichte":
            raise HTTPException(status_code=409, detail="Diese Runde spielt kein Geschichtsquiz.")
        player = _player_from_token(game, request.token)
        player["activity"] = request.activity
        return {"ok": True}


@app.post("/api/history-answers")
async def submit_history_answers(request: HistoryAnswersRequest):
    return await _submit_choice_answers(
        request,
        subject="geschichte",
        tasks=HISTORY_TASKS,
        result_field="history_results",
        complete_activity="Zeitreise abgeschlossen!",
        progress_label="Zeitreise geprüft",
    )


async def _submit_choice_answers(
    request,
    subject,
    tasks,
    result_field,
    complete_activity,
    progress_label,
):
    received_at = time.time()
    async with _game_lock:
        game = _require_game(request.room_code)
        _refresh_game(game)
        if game["status"] not in ("playing", "finished"):
            raise HTTPException(status_code=409, detail="Das Spiel läuft noch nicht.")
        if game["subject"] != subject:
            subject_name = "Geografie" if subject == "geografie" else "Geschichte"
            raise HTTPException(
                status_code=409,
                detail=f"Diese Runde spielt kein {subject_name}quiz.",
            )
        player = _player_from_token(game, request.token)
        submitted = {}
        task_map = {task["id"]: task for task in tasks}
        for answer in request.answers:
            task = task_map.get(answer.task_id)
            if task is None or answer.task_id in submitted:
                raise HTTPException(status_code=422, detail="Ungültige oder doppelte Fragennummer.")
            if answer.answer and answer.answer not in {
                option["id"] for option in task["options"]
            }:
                raise HTTPException(status_code=422, detail="Ungültige Antwortauswahl.")
            submitted[answer.task_id] = answer.answer

        results = [
            {
                "id": task["id"],
                "correct": submitted.get(task["id"], "") == task["answer"],
            }
            for task in tasks
        ]
        complete = all(result["correct"] for result in results)
        if (
            game["status"] == "finished"
            and player["id"] != game["winner"]
            and (
                not complete
                or game["winner"] == "tie"
                or game["winner_at"] is None
                or abs(received_at - game["winner_at"]) > TIE_WINDOW_SECONDS
            )
        ):
            raise HTTPException(status_code=409, detail="Die Runde ist bereits beendet.")

        player[result_field] = [result["correct"] for result in results]
        player["repairs"] = sum(player[result_field])
        player["total"] = len(tasks)
        player["activity"] = (
            complete_activity
            if complete
            else f"{progress_label} · {player['repairs']}/{player['total']} richtig"
        )
        if complete:
            _record_winner(game, player, received_at)

        return {
            "results": results,
            "repairs": player["repairs"],
            "total": player["total"],
            "status": game["status"],
            "winner": game["winner"],
            "players": _public_state(game)["players"],
        }


@app.post("/api/run")
async def run_program(request: CodeRequest):
    received_at = time.time()
    async with _game_lock:
        game = _require_game(request.room_code)
        _refresh_game(game)
        if game["status"] not in ("playing", "finished"):
            raise HTTPException(status_code=409, detail="Das Spiel läuft noch nicht.")
        if game["subject"] != "informatik":
            raise HTTPException(status_code=409, detail="Diese Runde spielt kein Informatikspiel.")
        player = _player_from_token(game, request.token)
        result = _check_player_code(player, request.code)
        if result["repairs"] == result["total"] and not result["integrity_error"]:
            _record_winner(game, player, received_at)

        player["activity"] = (
            "Alle Aufgaben gelöst – Weihnachten ist gerettet!"
            if result["repairs"] == result["total"]
            else f"Testlauf: {result['repairs']}/{result['total']} Aufgaben erfüllt"
        )
        return {
            **result,
            **_player_feedback(player, result),
            "status": game["status"],
            "winner": game["winner"],
            "players": _public_state(game)["players"],
            "expected_output": (
                EXPECTED_OUTPUT if result["repairs"] == result["total"] else None
            ),
        }


def _require_game(room_code):
    game = _active_game
    if game is None or room_code.strip().upper() != game["room_code"]:
        raise HTTPException(status_code=404, detail="Raumcode nicht gefunden.")
    return game


def _total_for_subject(subject):
    if subject == "informatik":
        return len(CHECKS)
    if subject == "mathematik":
        return len(MATH_TASKS)
    if subject == "geografie":
        return len(GEOGRAPHY_TASKS)
    return len(HISTORY_TASKS)


def _normalize_answer(answer):
    normalized = "".join(answer.strip().split()).replace(",", ".")
    try:
        return str(Fraction(normalized))
    except (ValueError, ZeroDivisionError):
        return normalized


def _record_winner(game, player, finished_at):
    if game["winner"] is None:
        game["winner"] = player["id"]
        game["winner_at"] = finished_at
        game["status"] = "finished"
    elif (
        game["winner"] != player["id"]
        and game["winner"] != "tie"
        and abs(finished_at - game["winner_at"]) <= TIE_WINDOW_SECONDS
    ):
        game["winner"] = "tie"


def _player_from_token(game, token):
    player = next(
        (slot for slot in game["players"].values() if secrets.compare_digest(slot["token"] or "", token)),
        None,
    )
    if player is None:
        raise HTTPException(status_code=403, detail="Spielverbindung ungültig. Bitte erneut beitreten.")
    return player


def _check_player_code(player, code):
    previous_repairs = player["repairs"]
    result = check_code(code)
    if result["repairs"] > previous_repairs:
        player["last_progress_at"] = time.time()
        player["hints_unlocked"] = False
    player["repairs"] = result["repairs"]
    player["total"] = result["total"]
    player["syntax_ok"] = result["syntax_ok"]
    player["checks"] = result["checks"]
    player["syntax_error"] = result["syntax_error"]
    player["tips"] = result["tips"]
    player["hint_stages"] = result["hint_stages"]
    player["diagnostics"] = (
        [result["syntax_error"]] if result["syntax_error"] else []
    )
    _refresh_player_hints(player)
    player["code_lines"] = len(code.splitlines())
    return result


def _refresh_player_hints(player):
    last_progress_at = player["last_progress_at"]
    stages = player.get("hint_stages", [])
    if last_progress_at is None or not stages:
        player["hint_level"] = 0
        player["hints_unlocked"] = False
        return
    elapsed = max(0, time.time() - last_progress_at)
    player["hint_level"] = min(
        len(stages),
        int(elapsed // HINT_DELAY_SECONDS),
    )
    player["hints_unlocked"] = player["hint_level"] > 0


def _player_feedback(player, result):
    _refresh_player_hints(player)
    visible_tips = (
        player["hint_stages"][player["hint_level"] - 1]
        if player["hint_level"]
        else []
    )
    checks = [
        {
            "name": check["name"],
            "title": check["title"],
            "passed": check["passed"],
            "message": (
                check["message"]
                if player["hint_level"] >= len(player["hint_stages"])
                else ""
            ),
        }
        for check in result["checks"]
    ]
    return {
        "repairs": result["repairs"],
        "total": result["total"],
        "syntax_ok": result["syntax_ok"],
        "checks": checks,
        "error": (
            result["syntax_error"]
            or (result["error"] if player["hints_unlocked"] else None)
        ),
        "diagnostics": (
            [result["syntax_error"]]
            if result["syntax_error"]
            else ([result["error"]] if result["error"] and player["hints_unlocked"] else [])
        ),
        "hints_unlocked": player["hints_unlocked"],
        "hint_level": player["hint_level"],
        "hint_levels_total": len(player["hint_stages"]),
        "tips": visible_tips,
    }


def _refresh_game(game):
    if game["status"] == "countdown" and time.time() >= game["starts_at"]:
        game["status"] = "playing"
        for slot in game["players"].values():
            slot["activity"] = (
                "Debugging läuft"
                if game["subject"] == "informatik"
                else "Die Polarmission läuft"
                if game["subject"] == "geografie"
                else "Die Zeitreise läuft"
                if game["subject"] == "geschichte"
                else "Rechnet auf Papier"
            )


def _public_state(game):
    for player in game["players"].values():
        _refresh_player_hints(player)

    return {
        "room_code": game["room_code"],
        "subject": game["subject"],
        "status": game["status"],
        "starts_at": game["starts_at"],
        "winner": game["winner"],
        "expected_output": (
            EXPECTED_OUTPUT
            if game["status"] == "finished" and game["subject"] == "informatik"
            else None
        ),
        "tasks": [
            {"id": task["id"], "prompt": task["prompt"]}
            for task in MATH_TASKS
        ] if game["subject"] == "mathematik" else [],
        "geography_tasks": [
            {
                "id": task["id"],
                "prompt": task["prompt"],
                "options": task["options"],
            }
            for task in GEOGRAPHY_TASKS
        ] if game["subject"] == "geografie" else [],
        "history_tasks": [
            {
                "id": task["id"],
                "prompt": task["prompt"],
                "options": task["options"],
            }
            for task in HISTORY_TASKS
        ] if game["subject"] == "geschichte" else [],
        "players": [
            {
                "id": slot["id"],
                "name": slot["name"],
                "repairs": slot["repairs"],
                "total": slot["total"],
                "syntax_ok": slot["syntax_ok"],
                "checks": [
                    {
                        "name": check["name"],
                        "title": check["title"],
                        "passed": check["passed"],
                        "message": (
                            check["message"]
                            if slot["hint_level"] >= len(slot["hint_stages"])
                            else ""
                        ),
                    }
                    for check in slot["checks"]
                ],
                "diagnostics": slot["diagnostics"],
                "hints_unlocked": slot["hints_unlocked"],
                "hint_level": slot["hint_level"],
                "hint_levels_total": len(slot["hint_stages"]),
                "tips": (
                    slot["hint_stages"][slot["hint_level"] - 1]
                    if slot["hint_level"]
                    else []
                ),
                "last_progress_at": slot["last_progress_at"],
                "activity": slot["activity"],
            }
            for slot in game["players"].values()
        ],
    }


def _lan_addresses():
    addresses = set()
    try:
        entries = socket.getaddrinfo(
            socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM
        )
    except OSError:
        return []
    for entry in entries:
        address = entry[4][0]
        parsed_address = ipaddress.ip_address(address)
        if (
            parsed_address.is_private
            and not parsed_address.is_loopback
            and not parsed_address.is_link_local
        ):
            addresses.add(address)
    return sorted(addresses)


if __name__ == "__main__":
    print("Operation Weihnachtsmann – Projektor: http://127.0.0.1:8000")
    addresses = _lan_addresses()
    if addresses:
        print("Lehrkräfte verbinden sich mit einer dieser Adressen:")
        for address in addresses:
            print(f"  http://{address}:{PORT}/play")
    else:
        print("Keine LAN-Adresse gefunden; bitte Netzwerkverbindung prüfen.")
    uvicorn.run("weihnachtsfeier:app", host="0.0.0.0", port=PORT, reload=False)
    
    