import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

from nrt_backend.recommendations.service import RecommendationService


NOW = datetime(2026, 10, 4, 12, 0, tzinfo=timezone.utc)


def content_item(item_id="item-a"):
    return {"id": item_id, "title": "Bayesian methods", "url": "https://example.com/article", "summary": "Bayesian statistics overview",
            "content_type": "article", "duration_minutes": None,
            "published_at": NOW, "discovered_at": NOW, "created_at": NOW,
            "content_source": {"id": "source-a", "name": "Example feed", "url": "https://example.com/feed.xml"}}


class RecommendationServiceTests(unittest.TestCase):
    def assert_time_explanation(self, result, repository, duration, available, *, fits, goal=None):
        self.assertEqual(result["estimated_duration_minutes"], duration)
        self.assertIn(f"Estimated duration: {duration} minutes; available: {available} minutes.", result["reason"])
        if fits:
            self.assertIn(f"fits your {available}-minute window", result["reason"])
            self.assertNotIn("exceeds", result["reason"])
        else:
            self.assertIn(f"exceeds your {available}-minute window", result["reason"])
            self.assertNotIn("fits", result["reason"])
        if goal:
            self.assertIn(f'matches your goal "{goal}"', result["reason"])
        else:
            self.assertNotIn("your goal", result["reason"])
        repository.create_event.assert_called_once()
        args = repository.create_event.call_args.args
        self.assertEqual(args[1].estimated_duration_minutes, duration)
        self.assertEqual(args[2], available)
        self.assertEqual(args[4], result["reason"])

    def test_known_podcast_time_boundaries_preserve_winner_score_and_goal_attribution(self):
        for duration, expected_score in ((5, 0.5875), (10, 0.65), (11, 0.4625), (40, 0.40)):
            for matching_goal in (False, True):
                with self.subTest(duration=duration, matching_goal=matching_goal):
                    repository = Mock()
                    goal_title = "Bayesian statistics" if matching_goal else None
                    repository.list_active_goals.return_value = [
                        {"title": goal_title or "Clinical licensing", "description": None},
                    ]
                    episode = {**content_item(), "content_type": "podcast_episode", "duration_minutes": duration}
                    older = {**episode, "id": "older", "published_at": NOW - timedelta(days=40)}
                    repository.list_recent_content_items.return_value = [older, episode]
                    repository.list_recent_recommended_content_item_ids.return_value = []
                    repository.create_event.return_value = "event-id"

                    result = RecommendationService(repository, clock=lambda: NOW, ranking_mode="baseline").recommend_next("user-a", 10)

                    self.assertEqual(result["content_item"]["id"], "item-a")
                    self.assertEqual(result["content_item"]["content_type"], "podcast_episode")
                    self.assertEqual(result["action_type"], "consume_content_item")
                    self.assertTrue(result["reason"].startswith("Recent item"))
                    self.assert_time_explanation(result, repository, duration, 10, fits=duration <= 10, goal=goal_title)
                    self.assertAlmostEqual(repository.create_event.call_args.args[3], expected_score + (0.35 if matching_goal else 0))
                    self.assertEqual(episode["duration_minutes"], duration)

    def test_unknown_duration_reports_existing_heuristic_even_for_one_minute(self):
        for content_type in ("article", "podcast_episode"):
            for summary, available, duration, score in ((None, 1, 5, 0.40), ("Brief excerpt", 5, 5, 0.65),
                                                        ("word " * 1126, 10, 6, 0.60)):
                with self.subTest(content_type=content_type, available=available):
                    repository = Mock()
                    unknown = {**content_item(), "content_type": content_type, "summary": summary}
                    repository.list_active_goals.return_value = []
                    repository.list_recent_content_items.return_value = [unknown]
                    repository.list_recent_recommended_content_item_ids.return_value = []
                    repository.create_event.return_value = "event-id"

                    result = RecommendationService(repository, clock=lambda: NOW, ranking_mode="baseline").recommend_next("user-a", available)

                    self.assertEqual(result["content_item"]["id"], "item-a")
                    self.assert_time_explanation(result, repository, duration, available, fits=duration <= available)
                    self.assertAlmostEqual(repository.create_event.call_args.args[3], score)
                    self.assertIsNone(unknown["duration_minutes"])

    def test_older_item_retains_recency_prefix_and_goal_when_exceeding_window(self):
        repository = Mock()
        repository.list_active_goals.return_value = [{"title": "Bayesian statistics", "description": None}]
        repository.list_recent_content_items.return_value = [{**content_item(), "published_at": NOW - timedelta(days=40)}]
        repository.list_recent_recommended_content_item_ids.return_value = []

        result = RecommendationService(repository, clock=lambda: NOW, ranking_mode="baseline").recommend_next("user-a", 1)

        self.assertTrue(result["reason"].startswith("Content item"))
        self.assert_time_explanation(result, repository, 5, 1, fits=False, goal="Bayesian statistics")
        self.assertAlmostEqual(repository.create_event.call_args.args[3], 0.39)

    def test_winner_persists_one_event_for_authenticated_user(self):
        repository = Mock()
        repository.list_active_goals.return_value = [{"title": "Learn Bayesian statistics", "description": None}]
        repository.list_recent_content_items.return_value = [content_item()]
        repository.list_recent_recommended_content_item_ids.return_value = []
        repository.create_event.return_value = "event-id"

        result = RecommendationService(repository, clock=lambda: NOW).recommend_next("user-a", 20)

        self.assertEqual(result["recommendation_event_id"], "event-id")
        self.assertEqual(result["action_type"], "consume_content_item")
        self.assertEqual(result["content_item"]["content_type"], "article")
        self.assertEqual(result["estimated_duration_minutes"], 5)
        self.assertNotIn("user_id", result)
        self.assertEqual(result["content_item"]["content_source"]["name"], "Example feed")
        self.assertIn("Learn Bayesian statistics", result["reason"])
        repository.create_event.assert_called_once()
        args = repository.create_event.call_args.args
        self.assertEqual(args[0], "user-a")
        self.assertEqual(args[1].content_item_id, "item-a")

    def test_no_candidates_does_not_create_event(self):
        repository = Mock()
        repository.list_active_goals.return_value = []
        repository.list_recent_content_items.return_value = []

        self.assertIsNone(RecommendationService(repository, clock=lambda: NOW).recommend_next("user-a", 20))
        repository.create_event.assert_not_called()
        repository.list_recent_recommended_content_item_ids.assert_not_called()

    def test_most_recent_recommendation_is_skipped_when_another_candidate_exists(self):
        repository = Mock()
        repository.list_active_goals.return_value = []
        repository.list_recent_content_items.return_value = [content_item("item-a"), content_item("item-b")]
        repository.list_recent_recommended_content_item_ids.return_value = ["item-a"]
        repository.create_event.return_value = "event-id"

        result = RecommendationService(repository, clock=lambda: NOW).recommend_next("user-a", 20)

        self.assertEqual(result["content_item"]["id"], "item-b")
        self.assertEqual(repository.create_event.call_args.args[1].content_item_id, "item-b")

    def test_multiple_recent_recommendations_are_suppressed_but_window_does_not_exclude_older_items(self):
        repository = Mock()
        repository.list_active_goals.return_value = []
        repository.list_recent_content_items.return_value = [
            content_item("item-a"), content_item("item-b"), content_item("item-c"), content_item("item-d"),
        ]
        repository.list_recent_recommended_content_item_ids.return_value = ["item-a", "item-b", "item-c"]
        repository.create_event.return_value = "event-id"

        result = RecommendationService(repository, clock=lambda: NOW).recommend_next("user-a", 20)

        self.assertEqual(result["content_item"]["id"], "item-d")

    def test_fallback_selects_recent_item_when_every_eligible_candidate_is_suppressed(self):
        repository = Mock()
        repository.list_active_goals.return_value = []
        repository.list_recent_content_items.return_value = [content_item("item-a")]
        repository.list_recent_recommended_content_item_ids.return_value = ["item-a"]
        repository.create_event.return_value = "event-id"

        result = RecommendationService(repository, clock=lambda: NOW).recommend_next("user-a", 20)

        self.assertEqual(result["content_item"]["id"], "item-a")
        repository.create_event.assert_called_once()

    def test_history_for_the_authenticated_user_only_is_used(self):
        repository = Mock()
        repository.list_active_goals.return_value = []
        repository.list_recent_content_items.return_value = [content_item("item-a"), content_item("item-b")]
        repository.list_recent_recommended_content_item_ids.return_value = ["item-a"]
        repository.create_event.return_value = "event-id"

        RecommendationService(repository, clock=lambda: NOW).recommend_next("user-b", 20)

        repository.list_recent_recommended_content_item_ids.assert_called_once_with("user-b")

    def test_existing_scoring_orders_unsuppressed_candidates_deterministically(self):
        repository = Mock()
        repository.list_active_goals.return_value = []
        repository.list_recent_content_items.return_value = [content_item("item-b"), content_item("item-a")]
        repository.list_recent_recommended_content_item_ids.return_value = ["unrelated-item"]
        repository.create_event.return_value = "event-id"

        result = RecommendationService(repository, clock=lambda: NOW).recommend_next("user-a", 20)

        self.assertEqual(result["content_item"]["id"], "item-a")


if __name__ == "__main__":
    unittest.main()
