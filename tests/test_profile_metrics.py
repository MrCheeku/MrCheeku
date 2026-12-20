import unittest
from datetime import date

from scripts.profile_metrics import calculate_streaks


def contribution(day: str, count: int = 1) -> dict[str, object]:
    return {"date": day, "contributionCount": count}


class ContributionStreakTests(unittest.TestCase):
    def test_empty_calendar_has_no_streaks(self) -> None:
        self.assertEqual(calculate_streaks([], date(2026, 11, 27)), (0, 0))

    def test_current_streak_includes_today(self) -> None:
        items = [
            contribution("2026-11-24"),
            contribution("2026-11-25"),
            contribution("2026-11-26"),
            contribution("2026-11-27"),
        ]
        self.assertEqual(calculate_streaks(items, date(2026, 11, 27)), (4, 4))

    def test_current_streak_accepts_yesterday_as_anchor(self) -> None:
        items = [contribution("2026-11-25"), contribution("2026-11-26")]
        self.assertEqual(calculate_streaks(items, date(2026, 11, 27)), (2, 2))

    def test_old_streak_is_not_reported_as_current(self) -> None:
        items = [
            contribution("2026-11-20"),
            contribution("2026-11-21"),
            contribution("2026-11-22"),
        ]
        self.assertEqual(calculate_streaks(items, date(2026, 11, 27)), (0, 3))

    def test_longest_streak_survives_gaps_and_zero_days(self) -> None:
        items = [
            contribution("2026-11-17"),
            contribution("2026-11-18"),
            contribution("2026-11-19"),
            contribution("2026-11-20", 0),
            contribution("2026-11-21"),
            contribution("2026-11-22"),
            contribution("2026-11-23"),
            contribution("2026-11-24"),
        ]
        self.assertEqual(calculate_streaks(items, date(2026, 11, 24)), (4, 4))

    def test_current_streak_breaks_on_a_missing_day(self) -> None:
        items = [
            contribution("2026-11-20"),
            contribution("2026-11-22"),
            contribution("2026-11-23"),
            contribution("2026-11-24"),
        ]
        self.assertEqual(calculate_streaks(items, date(2026, 11, 24)), (3, 3))


    def test_malformed_calendar_entries_are_rejected(self) -> None:
        invalid_entries = [
            {},
            {"date": "not-a-date", "contributionCount": 1},
            {"date": "2026-11-27", "contributionCount": True},
            {"date": "2026-11-27", "contributionCount": -1},
            {"date": "2026-11-27", "contributionCount": 1.5},
            "not-an-object",
        ]
        for entry in invalid_entries:
            with self.subTest(entry=entry):
                with self.assertRaises(ValueError):
                    calculate_streaks([entry], date(2026, 11, 27))

    def test_calendar_date_must_use_canonical_iso_format(self) -> None:
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            calculate_streaks(
                [{"date": "20261127", "contributionCount": 1}],
                date(2026, 11, 27),
            )


if __name__ == "__main__":
    unittest.main()

def valid_profile_user() -> dict[str, object]:
    return {
        "followers": {"totalCount": 5},
        "following": {"totalCount": 7},
        "contributionsCollection": {
            "totalCommitContributions": 10,
            "totalPullRequestContributions": 2,
            "totalIssueContributions": 1,
            "totalPullRequestReviewContributions": 3,
            "contributionCalendar": {
                "totalContributions": 16,
                "weeks": [
                    {
                        "contributionDays": [
                            {"date": "2026-12-18", "contributionCount": 2},
                            {"date": "2026-12-19", "contributionCount": 0},
                        ]
                    }
                ],
            },
        },
        "repositories": {
            "totalCount": 1,
            "nodes": [
                {
                    "name": "demo",
                    "stargazerCount": 4,
                    "languages": {
                        "edges": [
                            {"size": 1200, "node": {"name": "Python"}},
                        ]
                    },
                }
            ],
        },
    }


class ProfilePayloadValidationTests(unittest.TestCase):
    def test_accepts_complete_profile_payload(self) -> None:
        from scripts.profile_metrics import validate_profile_user

        payload = valid_profile_user()
        self.assertIs(validate_profile_user(payload), payload)

    def test_rejects_missing_and_malformed_connections(self) -> None:
        from scripts.profile_metrics import validate_profile_user

        for payload in ({}, {"followers": []}, {"followers": {"totalCount": -1}}):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    validate_profile_user(payload)

    def test_rejects_invalid_repository_language_data(self) -> None:
        from scripts.profile_metrics import validate_profile_user

        invalid_payloads = []
        missing_language_name = valid_profile_user()
        missing_language_name["repositories"]["nodes"][0]["languages"]["edges"][0]["node"]["name"] = ""
        invalid_payloads.append(missing_language_name)

        negative_language_size = valid_profile_user()
        negative_language_size["repositories"]["nodes"][0]["languages"]["edges"][0]["size"] = -1
        invalid_payloads.append(negative_language_size)

        missing_week_days = valid_profile_user()
        missing_week_days["contributionsCollection"]["contributionCalendar"]["weeks"][0]["contributionDays"] = None
        invalid_payloads.append(missing_week_days)

        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    validate_profile_user(payload)

