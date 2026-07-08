# 🧠 Interactive Quiz Game with Leaderboard

A menu-driven, object-oriented Python quiz game that reads questions from a
JSON file, tracks scores, and maintains a persistent leaderboard.

## Project Structure

```
QuizGame/
│── main.py             # All game logic (classes + menu-driven CLI)
│── questions.json       # Question bank (20 questions, 3 categories, 3 difficulties)
│── leaderboard.json     # Persistent Top-10 leaderboard (seeded with sample scores)
│── player_stats.json    # Per-player stats — created automatically on first play
│── README.md            # This file
```

## How to Run

Requires Python 3.7+ (standard library only, no extra installs needed).

```bash
cd QuizGame
python3 main.py
```

## Features

- **Multiple categories** — General Knowledge, Science, and History (add more
  by tagging new questions with a `"category"` in `questions.json`).
- **Randomized order** — each round shuffles the selected question pool.
- **Optional per-question timer** — toggle on/off from the menu; default is
  15 seconds per question (adjust `TIME_LIMIT` in `main.py`).
- **Difficulty-based scoring** — `easy` = 10 pts, `medium` = 15 pts,
  `hard` = 20 pts (edit `DIFFICULTY_POINTS` to rebalance).
- **Persistent Top-10 leaderboard** — stored in `leaderboard.json`, updated
  after every completed round.
- **Player statistics** — attempts, average score, and best-performing
  category, stored per player name in `player_stats.json`.
- **Menu-driven interface**:
  1. Start Quiz
  2. View Leaderboard
  3. View My Stats
  4. Toggle Timer
  5. Exit

## Code Design

| Class                | Responsibility                                             |
|-----------------------|-------------------------------------------------------------|
| `Question`            | Holds question text/options/answer, checks correctness      |
| `TimedInput`           | Collects an answer with a soft time limit (via a thread)     |
| `Quiz`                 | Loads the question bank, builds randomized rounds, scores    |
| `Leaderboard`          | Loads/saves/sorts the Top-10 leaderboard                    |
| `PlayerStatsManager`   | Loads/saves per-player attempt history and stats             |

## Extending the Question Bank

Add new entries to `questions.json` following this shape:

```json
{
  "id": 21,
  "question": "Your question text?",
  "options": ["A", "B", "C", "D"],
  "answer": "The correct option text",
  "category": "Science",
  "difficulty": "medium"
}
```

## Notes / Known Limitations

- The timer uses a background thread to enforce a soft deadline. On most
  terminals this works well; in some non-interactive consoles the timeout
  may not interrupt a pending `input()` call cleanly — this is a common
  trade-off for a dependency-free, cross-platform CLI timer.
- Player identity is just the name typed at startup — there's no login
  system, so stats are keyed by whatever name is entered each session.
