"""Pure helpers for calculating GitHub contribution streaks."""

from datetime import date, timedelta
from typing import Any


def calculate_streaks(items: list[dict[str, Any]], today: date) -> tuple[int, int]:
    """Return the current and longest consecutive contribution-day streaks.

    GitHub's contribution calendar is external API data. Validate each entry
    before using it so malformed dates or counts fail with a useful message.
    """
    active_dates: set[date] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"Contribution entry {index} must be an object.")

        day_text = item.get("date")
        if not isinstance(day_text, str):
            raise ValueError(f"Contribution entry {index} must contain an ISO date string.")
        try:
            contribution_day = date.fromisoformat(day_text)
        except ValueError as exc:
            raise ValueError(
                f"Contribution entry {index} has an invalid date: {day_text!r}."
            ) from exc
        if contribution_day.isoformat() != day_text:
            raise ValueError(
                f"Contribution entry {index} date must use YYYY-MM-DD format."
            )

        count = item.get("contributionCount")
        if type(count) is not int or count < 0:
            raise ValueError(
                f"Contribution entry {index} count must be a non-negative integer."
            )
        if count > 0:
            active_dates.add(contribution_day)

    if not active_dates:
        return 0, 0

    best = current = 0
    cursor = min(active_dates)
    while cursor <= max(active_dates):
        if cursor in active_dates:
            current += 1
            best = max(best, current)
        else:
            current = 0
        cursor += timedelta(days=1)

    # A current streak can include today or yesterday; do not surface an old one.
    anchor = today if today in active_dates else today - timedelta(days=1)
    current_streak = 0
    cursor = anchor
    while cursor in active_dates:
        current_streak += 1
        cursor -= timedelta(days=1)

    return current_streak, best
