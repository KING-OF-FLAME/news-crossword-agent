"""Every setting in one place. Nothing here is edited between rounds."""
from dataclasses import dataclass, field, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIZE, WORDS = 9, 8
TARGET = (5, 6)
TOPICS = ("sports", "entertainment", "current_affairs", "other")

# Persona -> (topic read in full, misses in a row before giving up). Fixed by the brief.
PERSONAS = {
    "sports_fan": ("sports", 3),
    "entertainment_fan": ("entertainment", 4),
    "current_affairs_fan": ("current_affairs", 6),
}

# USD per million tokens: input, cached input, output (OpenAI price page, 30 Dec 2026).
PRICES = {
    "gpt-6.3-astra": (8.00, 0.40, 40.00),
    "gpt-6.2-sol": (2.00, 0.10, 10.00),
    "gpt-6.1-terra": (1.00, 0.05, 5.00),
    "gpt-6-luna": (0.10, 0.01, 0.50),
}

# Who writes, who edits (the writer, unless "edit" is given) and who fact-checks, cheapest first. `python run.py models` climbs this ladder and stops at the
# first one whose clues are good enough (models.py). gpt-6-luna is the cheapest text model on the price page.
# Tests of 31 Dec 2026 on the news of Dec 22 and 23, 16 clues a step. Bar: true 95%, fair 85%, nice 3.5 of 5.
#   First way of writing clues:      luna 81%, 94%, 3.0    luna-high 88%, 94%, 2.8    luna+terra 75%, 100%, 2.75
#                                    terra 94%, 100%, 2.88                    none cleared it, sol was not finished
#   With an editor and quoted facts: terra 88%, 100%, 3.12, not enough    terra+sol 100%, 100%, 3.5, just enough
# So terra+sol is the default, at about $0.10 a puzzle. luna steps were not tried again with the new way.
CREATORS = {
    "luna": {"about": "the cheapest model does everything", "write": ("gpt-6-luna", "low"), "check": ("gpt-6-luna", "low")},
    "luna-high": {"about": "the cheapest model, but it thinks longer", "write": ("gpt-6-luna", "high"), "check": ("gpt-6-luna", "high")},
    "luna+terra": {"about": "the cheapest model writes, a stronger one checks the facts", "write": ("gpt-6-luna", "high"), "check": ("gpt-6.1-terra", "low")},
    "terra": {"about": "the middle model does everything", "write": ("gpt-6.1-terra", "low"), "check": ("gpt-6.1-terra", "low")},
    "terra+sol": {"about": "the middle model finds the words, the strong one edits and checks the clues", "write": ("gpt-6.1-terra", "low"), "edit": ("gpt-6.2-sol", "low"), "check": ("gpt-6.2-sol", "low")},
    "sol": {"about": "the strong model does everything", "write": ("gpt-6.2-sol", "low"), "check": ("gpt-6.2-sol", "low")},
}


@dataclass
class Settings:
    creator: str = "terra+sol"       # a name from CREATORS
    creator_model: str = ""          # filled in from CREATORS
    creator_effort: str = ""
    editor_model: str = ""
    editor_effort: str = ""
    checker_model: str = ""
    checker_effort: str = ""
    guesser_model: str = "gpt-6-luna"      # the blind test of clues: it needs ordinary knowledge, not a big model
    guesser_effort: str = "low"
    creator_backup: str = ""         # a second model for the creator if the first gives no answer. Off unless set.
    player_model: str = "gpt-6-luna"
    player_effort: str = "low"
    budget_usd: float = 3.0          # hard stop for one command
    pool: dict = field(default_factory=lambda: {
        "sports": 14, "entertainment": 14, "current_affairs": 16, "other": 4})
    propose_articles: dict = field(default_factory=lambda: {
        "sports": 8, "entertainment": 8, "current_affairs": 8, "other": 2})
    article_chars: int = 3500
    layouts: int = 500               # legal grids to choose from per puzzle
    max_rules: int = 6
    step_back: bool = True           # go back when a change made the beliefs worse (policy.py)
    spare_days: tuple = ("2026-12-22", "2026-12-23")          # for trying things out, never scored
    train_days: tuple = ("2026-12-24", "2026-12-25", "2026-12-26", "2026-12-27", "2026-12-28")
    fair_days: tuple = ("2026-12-18", "2026-12-19", "2026-12-21")              # first against learned creator, never looked at before
    final_days: tuple = ("2026-12-31", "2027-01-01", "2027-01-02")
    seed: int = 9

    def __post_init__(self):
        c = CREATORS[self.creator]
        (self.creator_model, self.creator_effort), (self.checker_model, self.checker_effort) = c["write"], c["check"]
        self.editor_model, self.editor_effort = c.get("edit", c["write"])

    def with_creator(self, name):
        return replace(self, creator=name)
