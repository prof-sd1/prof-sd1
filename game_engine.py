#!/usr/bin/env python3
"""Process an issue-backed Tic-Tac-Toe move and update the profile README."""

import html
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode


ROOT = Path(__file__).resolve().parent
STATE_PATH = ROOT / "game_state.json"
README_PATH = ROOT / "README.md"
START_MARKER = "<!-- GAME_START -->"
END_MARKER = "<!-- GAME_END -->"
WINNING_LINES = (
    (0, 1, 2),
    (3, 4, 5),
    (6, 7, 8),
    (0, 3, 6),
    (1, 4, 7),
    (2, 5, 8),
    (0, 4, 8),
    (2, 4, 6),
)


def new_game():
    return {
        "board": [None] * 9,
        "players": {"X": None, "O": None},
        "current_turn": "X",
        "status": "in_progress",
        "winner": None,
    }


def new_state():
    return {
        "version": 1,
        "game": new_game(),
        "leaderboard": {},
        "turn_history": [],
    }


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )


def record_attempt(state, player, move, accepted, message, **details):
    entry = {
        "timestamp": timestamp(),
        "player": player,
        "move": move,
        "accepted": accepted,
        "message": message,
    }
    entry.update(details)
    state["turn_history"].append(entry)


def winner_for(board):
    for line in WINNING_LINES:
        first = board[line[0]]
        if first is not None and all(board[index] == first for index in line[1:]):
            return first
    return None


def player_stats(state, player):
    return state["leaderboard"].setdefault(
        player, {"wins": 0, "draws": 0, "losses": 0, "played": 0}
    )


def process_move(state, title, player):
    """Apply one move, or append a rejected attempt, and return a status message."""
    move_match = re.fullmatch(r"\s*move:([A-Ca-c][1-3])\s*", title)
    if not player or len(player) > 39:
        raise ValueError("PLAYER_NAME must be a non-empty GitHub login.")

    if not move_match:
        message = "Move not recognized. Use a cell from A1 to C3."
        record_attempt(state, player, title, False, message)
        return message

    coordinate = move_match.group(1).upper()
    row = ord(coordinate[0]) - ord("A")
    column = int(coordinate[1]) - 1
    cell = row * 3 + column

    if state["game"]["status"] != "in_progress":
        state["game"] = new_game()

    game = state["game"]
    symbol = next(
        (mark for mark, assigned_player in game["players"].items()
         if assigned_player == player),
        None,
    )
    if symbol is None:
        symbol = game["current_turn"]
        if game["players"][symbol] is not None:
            message = "It is not your turn."
            record_attempt(state, player, coordinate, False, message)
            return message
        game["players"][symbol] = player

    if symbol != game["current_turn"]:
        message = "It is not your turn."
        record_attempt(state, player, coordinate, False, message)
        return message
    if game["board"][cell] is not None:
        message = "That cell is already occupied."
        record_attempt(state, player, coordinate, False, message)
        return message

    game["board"][cell] = symbol
    record_attempt(
        state,
        player,
        coordinate,
        True,
        f"{player} placed {symbol} at {coordinate}.",
        symbol=symbol,
        board=game["board"].copy(),
    )

    winning_symbol = winner_for(game["board"])
    if winning_symbol:
        game["status"] = "finished"
        game["winner"] = game["players"][winning_symbol]
        for mark, assigned_player in game["players"].items():
            if assigned_player is None:
                continue
            stats = player_stats(state, assigned_player)
            stats["played"] += 1
            stats["wins" if mark == winning_symbol else "losses"] += 1
        message = f"{game['winner']} wins!"
        state["turn_history"][-1]["message"] = message
        return message

    if all(mark is not None for mark in game["board"]):
        game["status"] = "finished"
        game["winner"] = None
        for assigned_player in game["players"].values():
            if assigned_player is None:
                continue
            stats = player_stats(state, assigned_player)
            stats["played"] += 1
            stats["draws"] += 1
        message = "The game is a draw."
        state["turn_history"][-1]["message"] = message
        return message

    game["current_turn"] = "O" if symbol == "X" else "X"
    return f"{player} placed {symbol} at {coordinate}. Next: {game['current_turn']}."


def markdown_player(player):
    return html.escape(player, quote=True).replace("|", "&#124;")


def render_game(state):
    game = state["game"]
    board = game["board"]
    lines = ["## Issue-powered Tic-Tac-Toe", "", "```text"]
    for row in range(3):
        lines.append("+---+---+---+")
        lines.append(
            "| {} | {} | {} |".format(
                *(board[index] or "." for index in range(row * 3, row * 3 + 3))
            )
        )
    lines.append("+---+---+---+")
    lines.extend(["```", ""])

    if game["status"] == "in_progress":
        turn_player = game["players"][game["current_turn"]]
        turn = game["current_turn"]
        lines.append(
            f"**Turn:** {turn}{' (' + markdown_player(turn_player) + ')' if turn_player else ''}"
        )
        available = [index for index, mark in enumerate(board) if mark is None]
        lines.append("Choose an empty cell:")
    else:
        lines.append(
            f"**Result:** {markdown_player(game['winner']) + ' wins' if game['winner'] else 'Draw'}"
        )
        lines.append("Start the next round:")
        available = list(range(9))

    issue_base = "https://github.com/prof-sd1/prof-sd1/issues/new?"
    links = []
    for index in available:
        coordinate = f"{chr(ord('A') + index // 3)}{index % 3 + 1}"
        href = issue_base + urlencode({"title": f"move:{coordinate}"})
        links.append(f"[{coordinate}]({href})")
    lines.append(" | ".join(links) if links else "No moves remain.")
    lines.append("")

    lines.extend(["### Leaderboard", ""])
    if state["leaderboard"]:
        lines.extend(
            [
                "| Player | Wins | Draws | Losses | Played |",
                "| --- | ---: | ---: | ---: | ---: |",
            ]
        )
        ranked = sorted(
            state["leaderboard"].items(),
            key=lambda item: (-item[1]["wins"], -item[1]["draws"], item[0].lower()),
        )
        for player, stats in ranked:
            lines.append(
                f"| {markdown_player(player)} | {stats['wins']} | {stats['draws']} "
                f"| {stats['losses']} | {stats['played']} |"
            )
    else:
        lines.append("No completed games yet.")

    lines.extend(["", f"Turns recorded: {len(state['turn_history'])}."])
    recent = state["turn_history"][-5:]
    if recent:
        lines.extend(["", "### Recent turns", ""])
        for entry in reversed(recent):
            outcome = "accepted" if entry["accepted"] else "rejected"
            lines.append(
                f"- {markdown_player(entry['player'])}: {entry['move']} "
                f"({outcome}; {html.escape(entry['message'])})"
            )
    return "\n".join(lines)


def replace_readme_block(readme, content):
    start_count = readme.count(START_MARKER)
    end_count = readme.count(END_MARKER)
    block = f"{START_MARKER}\n{content}\n{END_MARKER}"
    if start_count == 0 and end_count == 0:
        return f"{readme.rstrip()}\n\n{block}\n" if readme.strip() else f"{block}\n"
    if start_count != 1 or end_count != 1:
        raise ValueError("README.md must contain exactly one game marker pair.")

    start = readme.index(START_MARKER)
    end = readme.index(END_MARKER)
    if end < start:
        raise ValueError("README.md game markers are out of order.")
    return readme[:start] + block + readme[end + len(END_MARKER):]


def main():
    title = os.environ.get("ISSUE_TITLE", "")
    player = os.environ.get("PLAYER_NAME", "")
    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    if state.get("version") != 1:
        raise ValueError("Unsupported game_state.json version.")

    message = process_move(state, title, player)
    readme = README_PATH.read_text(encoding="utf-8") if README_PATH.exists() else ""
    updated_readme = replace_readme_block(readme, render_game(state))
    STATE_PATH.write_text(
        json.dumps(state, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    README_PATH.write_text(updated_readme, encoding="utf-8")
    print(message)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"game_engine.py: {error}", file=sys.stderr)
        sys.exit(1)
