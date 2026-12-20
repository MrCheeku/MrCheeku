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


def _require_object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object.")
    return value


def _require_count(value: Any, label: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{label} must be a non-negative integer.")
    return value


def validate_profile_user(user: Any) -> dict[str, Any]:
    """Validate the parts of a GitHub GraphQL user payload used by the SVG generator.

    Validate upstream data before indexing nested GraphQL objects or interpolating
    values into generated assets. Return the original mapping when it is valid.
    """
    user_data = _require_object(user, "GitHub user")

    for key in ("followers", "following"):
        connection = _require_object(user_data.get(key), f"user.{key}")
        _require_count(connection.get("totalCount"), f"user.{key}.totalCount")

    contributions = _require_object(
        user_data.get("contributionsCollection"),
        "user.contributionsCollection",
    )
    for key in (
        "totalCommitContributions",
        "totalPullRequestContributions",
        "totalIssueContributions",
        "totalPullRequestReviewContributions",
    ):
        _require_count(contributions.get(key), f"contributionsCollection.{key}")

    calendar = _require_object(
        contributions.get("contributionCalendar"),
        "contributionsCollection.contributionCalendar",
    )
    _require_count(calendar.get("totalContributions"), "contributionCalendar.totalContributions")
    weeks = calendar.get("weeks")
    if not isinstance(weeks, list):
        raise ValueError("contributionCalendar.weeks must be a list.")

    days: list[dict[str, Any]] = []
    for week_index, week in enumerate(weeks):
        week_data = _require_object(week, f"contributionCalendar.weeks[{week_index}]")
        contribution_days = week_data.get("contributionDays")
        if not isinstance(contribution_days, list):
            raise ValueError(
                f"contributionCalendar.weeks[{week_index}].contributionDays must be a list."
            )
        days.extend(contribution_days)
    # Reuse the same strict date/count validation as streak computation.
    calculate_streaks(days, date.today())

    # The GraphQL calendar total is the sum of its daily counts. Reject
    # duplicated or internally inconsistent days instead of publishing
    # misleading contribution totals and streaks.
    seen_dates: set[str] = set()
    for day in days:
        day_text = day["date"]
        if day_text in seen_dates:
            raise ValueError(f"contributionCalendar contains duplicate date {day_text}.")
        seen_dates.add(day_text)
    daily_total = sum(day["contributionCount"] for day in days)
    if daily_total != calendar["totalContributions"]:
        raise ValueError(
            "contributionCalendar.totalContributions does not match the daily counts."
        )

    repositories = _require_object(user_data.get("repositories"), "user.repositories")
    repository_total = _require_count(
        repositories.get("totalCount"),
        "repositories.totalCount",
    )
    nodes = repositories.get("nodes")
    if not isinstance(nodes, list):
        raise ValueError("repositories.nodes must be a list.")
    if len(nodes) > repository_total:
        raise ValueError("repositories.nodes cannot exceed repositories.totalCount.")

    for repo_index, repository in enumerate(nodes):
        repo_data = _require_object(repository, f"repositories.nodes[{repo_index}]")
        name = repo_data.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"repositories.nodes[{repo_index}].name must be a non-empty string.")
        if "stargazerCount" in repo_data:
            _require_count(
                repo_data["stargazerCount"],
                f"repositories.nodes[{repo_index}].stargazerCount",
            )

        languages = _require_object(
            repo_data.get("languages"),
            f"repositories.nodes[{repo_index}].languages",
        )
        edges = languages.get("edges")
        if not isinstance(edges, list):
            raise ValueError(
                f"repositories.nodes[{repo_index}].languages.edges must be a list."
            )
        for edge_index, edge in enumerate(edges):
            edge_data = _require_object(
                edge,
                f"repositories.nodes[{repo_index}].languages.edges[{edge_index}]",
            )
            _require_count(
                edge_data.get("size"),
                f"repositories.nodes[{repo_index}].languages.edges[{edge_index}].size",
            )
            language_node = _require_object(
                edge_data.get("node"),
                f"repositories.nodes[{repo_index}].languages.edges[{edge_index}].node",
            )
            language_name = language_node.get("name")
            if not isinstance(language_name, str) or not language_name.strip():
                raise ValueError(
                    f"repositories.nodes[{repo_index}].languages.edges[{edge_index}].node.name "
                    "must be a non-empty string."
                )

    return user_data

