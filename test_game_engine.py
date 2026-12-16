import unittest

from game_engine import new_state, process_move, render_game, replace_readme_block


class GameEngineTests(unittest.TestCase):
    def test_move_requires_the_assigned_player_turn(self):
        state = new_state()
        process_move(state, "move:A1", "alice")

        message = process_move(state, "move:B1", "alice")

        self.assertEqual(message, "It is not your turn.")
        self.assertIsNone(state["game"]["board"][1])
        self.assertFalse(state["turn_history"][-1]["accepted"])

    def test_winner_updates_leaderboard_and_round_board(self):
        state = new_state()
        moves = [
            ("alice", "A1"),
            ("bob", "B1"),
            ("alice", "A2"),
            ("bob", "B2"),
            ("alice", "A3"),
        ]
        for player, cell in moves:
            process_move(state, f"move:{cell}", player)

        self.assertEqual(state["game"]["winner"], "alice")
        self.assertEqual(state["leaderboard"]["alice"]["wins"], 1)
        self.assertEqual(state["leaderboard"]["bob"]["losses"], 1)
        self.assertIn("Start the next round:", render_game(state))

    def test_draw_updates_both_players_leaderboard(self):
        state = new_state()
        moves = [
            ("alice", "A1"),
            ("bob", "B1"),
            ("alice", "C1"),
            ("bob", "B2"),
            ("alice", "A2"),
            ("bob", "C2"),
            ("alice", "C3"),
            ("bob", "A3"),
            ("alice", "B3"),
        ]
        for player, cell in moves:
            process_move(state, f"move:{cell}", player)

        self.assertEqual(state["game"]["status"], "finished")
        self.assertIsNone(state["game"]["winner"])
        self.assertEqual(state["leaderboard"]["alice"]["draws"], 1)
        self.assertEqual(state["leaderboard"]["bob"]["draws"], 1)

    def test_readme_replaces_only_the_marked_game_block(self):
        readme = "Before\n\n<!-- GAME_START -->old<!-- GAME_END -->\n\nAfter\n"

        updated = replace_readme_block(readme, "new game")

        self.assertIn("Before\n\n<!-- GAME_START -->\nnew game\n<!-- GAME_END -->", updated)
        self.assertTrue(updated.endswith("\n\nAfter\n"))


if __name__ == "__main__":
    unittest.main()
