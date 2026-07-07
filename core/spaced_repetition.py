"""Simplified SM-2 spaced repetition.

Grades map to SM-2 quality values:
    again -> 1, hard -> 3, good -> 4, easy -> 5

A grade below 3 resets the card (repetitions = 0, review again tomorrow).
Otherwise the interval grows 1 -> 6 -> round(interval * ease_factor) and the
ease factor is nudged by the standard SM-2 formula, floored at 1.3.
"""

from dataclasses import dataclass
from datetime import date, timedelta

GRADES = {"again": 1, "hard": 3, "good": 4, "easy": 5}

MIN_EASE = 1.3


@dataclass
class ReviewResult:
    ease_factor: float
    interval_days: float
    repetitions: int
    next_review: str  # ISO date


def review(ease_factor: float, interval_days: float, repetitions: int,
           grade: str, today: date | None = None) -> ReviewResult:
    if grade not in GRADES:
        raise ValueError(f"unknown grade: {grade!r}")
    quality = GRADES[grade]
    today = today or date.today()

    ease = ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    ease = max(MIN_EASE, ease)

    if quality < 3:
        repetitions = 0
        interval = 1.0
    else:
        repetitions += 1
        if repetitions == 1:
            interval = 1.0
        elif repetitions == 2:
            interval = 6.0
        else:
            interval = round(interval_days * ease)
        if grade == "hard":
            interval = max(1.0, interval * 0.8)

    next_review = today + timedelta(days=int(round(max(1.0, interval))))
    return ReviewResult(
        ease_factor=round(ease, 3),
        interval_days=float(interval),
        repetitions=repetitions,
        next_review=next_review.isoformat(),
    )
