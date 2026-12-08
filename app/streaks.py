"""Streak maths for habits. Pure functions (no database), so they are easy to test."""

from datetime import date, timedelta


def current_streak(days: set[date], today: date) -> int:
    """Days in a row that end today. If today is not checked yet, the streak
    may still end yesterday — the user has the whole day to keep it."""
    start = today if today in days else today - timedelta(days=1)
    n = 0
    while start - timedelta(days=n) in days:
        n += 1
    return n


def best_streak(days: set[date]) -> int:
    """Longest run of consecutive days. Sort once, then walk through the dates."""
    best = run = 0
    prev = None
    for d in sorted(days):
        run = run + 1 if prev is not None and d - prev == timedelta(days=1) else 1
        best = max(best, run)
        prev = d
    return best


def last_n(days: set[date], today: date, n: int) -> list[bool]:
    """[oldest, ..., today]: was the habit done on each of the last n days?"""
    return [today - timedelta(days=i) in days for i in range(n - 1, -1, -1)]
