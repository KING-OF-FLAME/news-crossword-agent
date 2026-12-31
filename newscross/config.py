"""Every setting in one place. Nothing here is edited between rounds."""
from dataclasses import dataclass, field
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


@dataclass
class Settings:
    creator_model: str = "gpt-6.2-sol"
    creator_effort: str = "low"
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
    train_days: tuple = ("2026-12-24", "2026-12-25", "2026-12-26", "2026-12-27", "2026-12-28")
    final_days: tuple = ("2026-12-31", "2027-01-01", "2027-01-02")
    seed: int = 9
