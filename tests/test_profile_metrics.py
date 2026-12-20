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
                            {"date": "2026-12-18", "contributionCount": 16},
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

    def test_rejects_non_object_user_and_invalid_connection_counts(self) -> None:
        from scripts.profile_metrics import validate_profile_user

        for value in (None, [], "user"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "GitHub user"):
                    validate_profile_user(value)

        for connection in (None, [], {"totalCount": True}, {"totalCount": -1}):
            payload = valid_profile_user()
            payload["followers"] = connection
            with self.subTest(connection=connection):
                with self.assertRaises(ValueError):
                    validate_profile_user(payload)

    def test_rejects_malformed_contribution_connections_and_weeks(self) -> None:
        from scripts.profile_metrics import validate_profile_user

        cases = []
        missing_following = valid_profile_user()
        missing_following["following"] = None
        cases.append(missing_following)

        invalid_contributions = valid_profile_user()
        invalid_contributions["contributionsCollection"] = []
        cases.append(invalid_contributions)

        invalid_calendar = valid_profile_user()
        invalid_calendar["contributionsCollection"]["contributionCalendar"] = None
        cases.append(invalid_calendar)

        invalid_total = valid_profile_user()
        invalid_total["contributionsCollection"]["contributionCalendar"]["totalContributions"] = True
        cases.append(invalid_total)

        invalid_weeks = valid_profile_user()
        invalid_weeks["contributionsCollection"]["contributionCalendar"]["weeks"] = {}
        cases.append(invalid_weeks)

        invalid_week = valid_profile_user()
        invalid_week["contributionsCollection"]["contributionCalendar"]["weeks"] = [None]
        cases.append(invalid_week)

        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    validate_profile_user(payload)

    def test_rejects_malformed_repository_and_language_connections(self) -> None:
        from scripts.profile_metrics import validate_profile_user

        cases = []
        invalid_repositories = valid_profile_user()
        invalid_repositories["repositories"] = None
        cases.append(invalid_repositories)

        invalid_repository_count = valid_profile_user()
        invalid_repository_count["repositories"]["totalCount"] = "one"
        cases.append(invalid_repository_count)

        invalid_nodes = valid_profile_user()
        invalid_nodes["repositories"]["nodes"] = None
        cases.append(invalid_nodes)

        invalid_name = valid_profile_user()
        invalid_name["repositories"]["nodes"][0]["name"] = " "
        cases.append(invalid_name)

        invalid_stars = valid_profile_user()
        invalid_stars["repositories"]["nodes"][0]["stargazerCount"] = -1
        cases.append(invalid_stars)

        invalid_languages = valid_profile_user()
        invalid_languages["repositories"]["nodes"][0]["languages"] = None
        cases.append(invalid_languages)

        invalid_edges = valid_profile_user()
        invalid_edges["repositories"]["nodes"][0]["languages"]["edges"] = None
        cases.append(invalid_edges)

        invalid_edge = valid_profile_user()
        invalid_edge["repositories"]["nodes"][0]["languages"]["edges"] = [None]
        cases.append(invalid_edge)

        invalid_language_node = valid_profile_user()
        invalid_language_node["repositories"]["nodes"][0]["languages"]["edges"][0]["node"] = None
        cases.append(invalid_language_node)

        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    validate_profile_user(payload)

    def test_rejects_duplicate_dates_and_inconsistent_calendar_totals(self) -> None:
        from scripts.profile_metrics import validate_profile_user

        duplicate_date = valid_profile_user()
        days = duplicate_date["contributionsCollection"]["contributionCalendar"]["weeks"][0]["contributionDays"]
        days.append({"date": "2026-12-18", "contributionCount": 0})

        mismatched_total = valid_profile_user()
        mismatched_total["contributionsCollection"]["contributionCalendar"]["totalContributions"] = 17

        for payload in (duplicate_date, mismatched_total):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    validate_profile_user(payload)

    def test_rejects_repository_nodes_exceeding_total_count(self) -> None:
        from scripts.profile_metrics import validate_profile_user

        payload = valid_profile_user()
        payload["repositories"]["totalCount"] = 0
        with self.assertRaisesRegex(ValueError, "cannot exceed"):
            validate_profile_user(payload)

    def test_stargazer_count_is_optional_for_repository_payloads(self) -> None:
        from scripts.profile_metrics import validate_profile_user

        payload = valid_profile_user()
        del payload["repositories"]["nodes"][0]["stargazerCount"]
        self.assertIs(validate_profile_user(payload), payload)


if __name__ == "__main__":
    unittest.main()
