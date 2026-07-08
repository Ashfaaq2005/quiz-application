"""
Interactive Quiz Game with Leaderboard
---------------------------------------
A menu-driven, object-oriented quiz game that:
  - Loads a question bank from questions.json
  - Supports multiple categories (General Knowledge, Science, History)
  - Randomizes question order each round
  - Optionally times each question
  - Scores answers based on question difficulty
  - Maintains a persistent Top-10 leaderboard (leaderboard.json)
  - Tracks per-player statistics: attempts, average score, best category
    (saved to player_stats.json, created automatically on first run)
"""

import json
import os
import random
import sys
import threading
from datetime import datetime


def _resolve_data_path(filename):
    base_dir = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
    return os.path.join(base_dir, filename) if not os.path.isabs(filename) else filename


QUESTIONS_FILE = _resolve_data_path("questions.json")
LEADERBOARD_FILE = _resolve_data_path("leaderboard.json")
STATS_FILE = _resolve_data_path("player_stats.json")

DIFFICULTY_POINTS = {"easy": 10, "medium": 15, "hard": 20}
TIME_LIMIT = 15  # seconds allowed per question when the timer is enabled


# --------------------------------------------------------------------------- #
# Question
# --------------------------------------------------------------------------- #
class Question:
    """Represents a single quiz question."""

    def __init__(self, data):
        self.id = data["id"]
        self.text = data["question"]
        self.options = data["options"]
        self.answer = data["answer"]
        self.category = data.get("category", "General Knowledge")
        self.difficulty = data.get("difficulty", "easy")
        self.points = DIFFICULTY_POINTS.get(self.difficulty, 10)

    def display(self, number):
        lines = [
            f"\nQ{number}. [{self.category} | {self.difficulty.title()} | {self.points} pts]",
            self.text,
        ]
        letters = ["A", "B", "C", "D"]
        for letter, option in zip(letters, self.options):
            lines.append(f"   {letter}. {option}")
        return "\n".join(lines)

    def is_correct(self, response):
        """Accepts either a letter (A/B/C/D) or the full option text."""
        letters = ["A", "B", "C", "D"]
        cleaned = response.strip()
        if cleaned.upper() in letters:
            index = letters.index(cleaned.upper())
            if index < len(self.options):
                return self.options[index] == self.answer
            return False
        return cleaned.lower() == self.answer.lower()


# --------------------------------------------------------------------------- #
# Timed input helper (used for the optional per-question timer)
# --------------------------------------------------------------------------- #
class TimedInput:
    """Collects a line of input with a soft time limit using a helper thread.

    Note: this is a lightweight, dependency-free approach suitable for a
    learning project. If the terminal doesn't support interactive input
    (e.g. some IDE consoles), it will simply behave like a normal input().
    """

    @staticmethod
    def get(prompt, timeout):
        answer_holder = {}

        def worker():
            try:
                answer_holder["value"] = input(prompt)
            except EOFError:
                answer_holder["value"] = ""

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        thread.join(timeout)

        if "value" in answer_holder:
            return answer_holder["value"], False  # answered in time
        print("\n⏰ Time's up!")
        return "", True  # timed out


# --------------------------------------------------------------------------- #
# Leaderboard
# --------------------------------------------------------------------------- #
class Leaderboard:
    """Loads, updates, and persists the Top-10 leaderboard."""

    def __init__(self, path=LEADERBOARD_FILE):
        self.path = path
        self.entries = self._load()

    def _load(self):
        if not os.path.exists(self.path):
            return []
        try:
            with open(self.path, "r") as f:
                data = json.load(f)
                return data.get("leaderboard", [])
        except (json.JSONDecodeError, FileNotFoundError):
            return []

    def save(self):
        with open(self.path, "w") as f:
            json.dump({"leaderboard": self.entries}, f, indent=2)

    def add_score(self, name, score):
        self.entries.append(
            {
                "name": name,
                "score": score,
                "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
        )
        self.entries.sort(key=lambda e: e["score"], reverse=True)
        self.entries = self.entries[:10]
        self.save()

    def display(self):
        if not self.entries:
            print("\nLeaderboard is empty. Be the first to set a score!")
            return
        print("\n===== TOP 10 LEADERBOARD =====")
        print(f"{'Rank':<6}{'Name':<18}{'Score':<8}{'Date':<18}")
        print("-" * 50)
        for i, entry in enumerate(self.entries, start=1):
            print(
                f"{i:<6}{entry['name']:<18}{entry['score']:<8}{entry.get('date', ''):<18}"
            )


# --------------------------------------------------------------------------- #
# Player statistics
# --------------------------------------------------------------------------- #
class PlayerStatsManager:
    """Loads, updates, and persists per-player statistics."""

    def __init__(self, path=STATS_FILE):
        self.path = path
        self.data = self._load()

    def _load(self):
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return {}

    def save(self):
        with open(self.path, "w") as f:
            json.dump(self.data, f, indent=2)

    def record_attempt(self, name, score, max_score, category_breakdown):
        player = self.data.setdefault(
            name,
            {"attempts": 0, "total_score": 0, "total_possible": 0, "category_scores": {}},
        )
        player["attempts"] += 1
        player["total_score"] += score
        player["total_possible"] += max_score
        for category, pts in category_breakdown.items():
            player["category_scores"][category] = player["category_scores"].get(category, 0) + pts
        self.save()

    def get_summary(self, name):
        player = self.data.get(name)
        if not player or player["attempts"] == 0:
            return None
        avg = player["total_score"] / player["attempts"]
        best_category = None
        if player["category_scores"]:
            best_category = max(player["category_scores"], key=player["category_scores"].get)
        return {
            "attempts": player["attempts"],
            "average_score": round(avg, 2),
            "best_category": best_category,
            "category_scores": player["category_scores"],
        }


# --------------------------------------------------------------------------- #
# Quiz engine
# --------------------------------------------------------------------------- #
class Quiz:
    """Loads the question bank and runs quiz rounds."""

    def __init__(self, questions_path=QUESTIONS_FILE, use_timer=True):
        self.questions = self._load_questions(questions_path)
        self.use_timer = use_timer

    def _load_questions(self, path):
        with open(path, "r") as f:
            data = json.load(f)
        return [Question(q) for q in data["questions"]]

    def categories(self):
        return sorted(set(q.category for q in self.questions))

    def build_round(self, category=None, num_questions=10):
        pool = self.questions if category in (None, "All") else [
            q for q in self.questions if q.category == category
        ]
        pool = pool.copy()
        random.shuffle(pool)  # randomized order every round
        return pool[:num_questions] if num_questions else pool

    def run(self, player_name, category=None, num_questions=10):
        round_questions = self.build_round(category, num_questions)
        if not round_questions:
            print("No questions found for that category.")
            return 0, 0, {}

        score = 0
        max_score = sum(q.points for q in round_questions)
        category_breakdown = {}

        print(f"\nStarting quiz — {len(round_questions)} question(s). Good luck, {player_name}!")
        for i, q in enumerate(round_questions, start=1):
            print(q.display(i))
            if self.use_timer:
                answer, timed_out = TimedInput.get(
                    f"Your answer (A/B/C/D) [{TIME_LIMIT}s]: ", TIME_LIMIT
                )
            else:
                answer, timed_out = input("Your answer (A/B/C/D): "), False

            if not timed_out and q.is_correct(answer):
                print("✅ Correct!")
                score += q.points
                category_breakdown[q.category] = category_breakdown.get(q.category, 0) + q.points
            elif timed_out:
                print(f"Correct answer was: {q.answer}")
            else:
                print(f"❌ Wrong. Correct answer: {q.answer}")

        print(f"\nFinished! You scored {score}/{max_score} points.")
        return score, max_score, category_breakdown


# --------------------------------------------------------------------------- #
# Menu-driven CLI
# --------------------------------------------------------------------------- #
def print_header():
    print("\n" + "=" * 42)
    print("        🧠  PYTHON QUIZ GAME  🧠")
    print("=" * 42)


def choose_category(quiz):
    cats = ["All"] + quiz.categories()
    print("\nAvailable categories:")
    for i, c in enumerate(cats, start=1):
        print(f"  {i}. {c}")
    choice = input("Choose a category (number): ").strip()
    try:
        index = int(choice) - 1
        if 0 <= index < len(cats):
            return None if cats[index] == "All" else cats[index]
    except ValueError:
        pass
    print("Invalid choice — defaulting to All categories.")
    return None


def main():
    quiz = Quiz()
    leaderboard = Leaderboard()
    stats_manager = PlayerStatsManager()

    player_name = input("Enter your name: ").strip() or "Player"

    while True:
        print_header()
        print("1. Start Quiz")
        print("2. View Leaderboard")
        print("3. View My Stats")
        print(f"4. Toggle Timer (currently: {'ON' if quiz.use_timer else 'OFF'})")
        print("5. Exit")
        choice = input("Choose an option: ").strip()

        if choice == "1":
            category = choose_category(quiz)
            num_q_raw = input("How many questions? (default 10): ").strip()
            num_questions = int(num_q_raw) if num_q_raw.isdigit() else 10
            score, max_score, breakdown = quiz.run(player_name, category, num_questions)
            if max_score:
                leaderboard.add_score(player_name, score)
                stats_manager.record_attempt(player_name, score, max_score, breakdown)

        elif choice == "2":
            leaderboard.display()

        elif choice == "3":
            summary = stats_manager.get_summary(player_name)
            if not summary:
                print("\nNo stats yet — play a quiz first!")
            else:
                print(f"\n===== STATS FOR {player_name} =====")
                print(f"Attempts: {summary['attempts']}")
                print(f"Average score: {summary['average_score']}")
                print(f"Best category: {summary['best_category']}")
                print("Points by category:")
                for cat, pts in summary["category_scores"].items():
                    print(f"   - {cat}: {pts}")

        elif choice == "4":
            quiz.use_timer = not quiz.use_timer
            print(f"Timer is now {'ON' if quiz.use_timer else 'OFF'}.")

        elif choice == "5":
            print("\nThanks for playing! Goodbye 👋")
            sys.exit(0)

        else:
            print("Invalid option, please try again.")


if __name__ == "__main__":
    main()
