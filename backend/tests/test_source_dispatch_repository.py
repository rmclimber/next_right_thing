import os
import unittest
from unittest.mock import Mock, patch

from nrt_backend.lambdas.source_dispatch.repository import (
    LIST_ACTIVE_RSS_SOURCES_SQL,
    DataApiContentSourceRepository,
    _rds_data_client,
)


class AwsFailure(RuntimeError):
    def __init__(self, code):
        super().__init__("Provider error body")
        self.response = {"Error": {"Code": code}}


class FakeTime:
    def __init__(self):
        self.seconds = 0
        self.delays = []

    def clock(self):
        return self.seconds

    def sleep(self, seconds):
        self.delays.append(seconds)
        self.seconds += seconds


class DataApiContentSourceRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(
            os.environ,
            {
                "DATABASE_CLUSTER_ARN": "cluster-arn",
                "DB_SECRET_ARN": "secret-arn",
                "DB_NAME": "nrt",
            },
            clear=True,
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def test_lists_active_rss_sources_with_the_existing_query_semantics(self):
        client = Mock()
        client.execute_statement.return_value = {
            "records": [
                [
                    {"stringValue": "source-id"},
                    {"stringValue": "user-id"},
                    {"stringValue": "https://example.com/feed.xml"},
                ]
            ]
        }

        sources = DataApiContentSourceRepository(client).list_active_rss_sources()

        self.assertEqual(
            sources,
            [{"id": "source-id", "user_id": "user-id", "url": "https://example.com/feed.xml"}],
        )
        client.execute_statement.assert_called_once_with(
            resourceArn="cluster-arn",
            secretArn="secret-arn",
            database="nrt",
            sql=LIST_ACTIVE_RSS_SOURCES_SQL,
        )
        self.assertIn("status = 'active'", LIST_ACTIVE_RSS_SOURCES_SQL)
        self.assertIn("source_type = 'rss'", LIST_ACTIVE_RSS_SOURCES_SQL)

    def test_zero_rows_returns_an_empty_source_list(self):
        client = Mock()
        client.execute_statement.return_value = {"records": []}

        self.assertEqual(DataApiContentSourceRepository(client).list_active_rss_sources(), [])

    def test_malformed_responses_fail_without_retry(self):
        for response in (None, [], {}, {"records": None}, {"records": "bad"}):
            with self.subTest(response=response):
                client, sleep = Mock(), Mock()
                client.execute_statement.return_value = response
                with self.assertRaisesRegex(RuntimeError, "Malformed RDS Data API response"):
                    DataApiContentSourceRepository(client, sleep=sleep).list_active_rss_sources()
                client.execute_statement.assert_called_once()
                sleep.assert_not_called()

    def test_malformed_record_fails_visibly(self):
        client = Mock()
        client.execute_statement.return_value = {"records": [[{"stringValue": "source-id"}]]}

        with self.assertRaisesRegex(RuntimeError, "expected three source columns"):
            DataApiContentSourceRepository(client).list_active_rss_sources()

    def test_non_string_data_api_field_fails_visibly(self):
        client = Mock()
        client.execute_statement.return_value = {
            "records": [[{"stringValue": "source-id"}, {"isNull": True}, {"stringValue": "https://example.com/feed.xml"}]]
        }

        with self.assertRaisesRegex(RuntimeError, "user_id must be a stringValue"):
            DataApiContentSourceRepository(client).list_active_rss_sources()

    def test_data_api_failure_surfaces(self):
        client = Mock()
        client.execute_statement.side_effect = RuntimeError("RDS Data API unavailable")

        with self.assertRaisesRegex(RuntimeError, "RDS Data API unavailable"):
            DataApiContentSourceRepository(client).list_active_rss_sources()
        client.execute_statement.assert_called_once()

    def test_resume_then_success_uses_the_same_read_and_bounded_delays(self):
        client, fake_time = Mock(), FakeTime()
        client.execute_statement.side_effect = [
            AwsFailure("DatabaseResumingException"),
            AwsFailure("DatabaseResumingException"),
            {"records": []},
        ]
        repository = DataApiContentSourceRepository(client, clock=fake_time.clock, sleep=fake_time.sleep)

        self.assertEqual(repository.list_active_rss_sources(), [])
        self.assertEqual(fake_time.delays, [5, 10])
        self.assertEqual(client.execute_statement.call_count, 3)
        self.assertEqual(client.execute_statement.call_args_list, [client.execute_statement.call_args] * 3)

    def test_repeated_resume_exhausts_three_attempts_and_preserves_last_error(self):
        client, fake_time = Mock(), FakeTime()
        errors = [AwsFailure("DatabaseResumingException") for _ in range(3)]
        client.execute_statement.side_effect = errors
        repository = DataApiContentSourceRepository(client, clock=fake_time.clock, sleep=fake_time.sleep)

        with self.assertRaises(AwsFailure) as raised:
            repository.list_active_rss_sources()
        self.assertIs(raised.exception, errors[-1])
        self.assertEqual(client.execute_statement.call_count, 3)
        self.assertEqual(fake_time.delays, [5, 10])

    def test_only_database_resuming_is_retried(self):
        errors = [AwsFailure(code) for code in (
            "AccessDeniedException", "DatabaseErrorException", "DatabaseUnavailableException",
            "ThrottlingException", "StatementTimeoutException",
        )] + [TimeoutError("socket timeout"), ConnectionError("connection failed")]
        for error in errors:
            with self.subTest(error=type(error).__name__, response=getattr(error, "response", None)):
                client, sleep = Mock(), Mock()
                client.execute_statement.side_effect = error
                with self.assertRaises(type(error)) as raised:
                    DataApiContentSourceRepository(client, sleep=sleep).list_active_rss_sources()
                self.assertIs(raised.exception, error)
                client.execute_statement.assert_called_once()
                sleep.assert_not_called()

    def test_unrecognized_error_shapes_preserve_original_failure(self):
        for response in (None, [], {"Error": None}, {"Error": "bad"}):
            with self.subTest(response=response):
                client, sleep = Mock(), Mock()
                error = RuntimeError("original failure")
                error.response = response
                client.execute_statement.side_effect = error
                with self.assertRaises(RuntimeError) as raised:
                    DataApiContentSourceRepository(client, sleep=sleep).list_active_rss_sources()
                self.assertIs(raised.exception, error)
                sleep.assert_not_called()

    def test_missing_configuration_fails_before_read_or_sleep(self):
        for name in ("DATABASE_CLUSTER_ARN", "DB_SECRET_ARN", "DB_NAME"):
            with self.subTest(name=name), patch.dict(os.environ):
                del os.environ[name]
                client, sleep = Mock(), Mock()
                with self.assertRaisesRegex(RuntimeError, name):
                    DataApiContentSourceRepository(client, sleep=sleep).list_active_rss_sources()
                client.execute_statement.assert_not_called()
                sleep.assert_not_called()

    def test_insufficient_lambda_budget_before_first_read(self):
        client, sleep = Mock(), Mock()
        repository = DataApiContentSourceRepository(client, remaining_time_ms=lambda: 91999, sleep=sleep)
        with self.assertRaisesRegex(RuntimeError, "Insufficient time"):
            repository.list_active_rss_sources()
        client.execute_statement.assert_not_called()
        sleep.assert_not_called()

    def test_exact_call_budget_is_allowed(self):
        client = Mock()
        client.execute_statement.return_value = {"records": []}
        repository = DataApiContentSourceRepository(client, remaining_time_ms=lambda: 92000)
        self.assertEqual(repository.list_active_rss_sources(), [])
        client.execute_statement.assert_called_once()

    def test_insufficient_budget_before_retry_does_not_sleep(self):
        client, sleep = Mock(), Mock()
        client.execute_statement.side_effect = AwsFailure("DatabaseResumingException")
        remaining = Mock(side_effect=[240000, 96999])
        repository = DataApiContentSourceRepository(client, remaining_time_ms=remaining, sleep=sleep)
        with self.assertRaisesRegex(RuntimeError, "Insufficient time"):
            repository.list_active_rss_sources()
        client.execute_statement.assert_called_once()
        sleep.assert_not_called()

    def test_lambda_budget_is_rechecked_after_sleep(self):
        client, sleep = Mock(), Mock()
        client.execute_statement.side_effect = AwsFailure("DatabaseResumingException")
        remaining = Mock(side_effect=[240000, 100000, 91999])
        repository = DataApiContentSourceRepository(client, remaining_time_ms=remaining, sleep=sleep)
        with self.assertRaisesRegex(RuntimeError, "Insufficient time"):
            repository.list_active_rss_sources()
        client.execute_statement.assert_called_once()
        sleep.assert_called_once_with(5)

    def test_local_monotonic_deadline_stops_retry_without_lambda_context(self):
        client, fake_time = Mock(), FakeTime()

        def slow_resume(**kwargs):
            fake_time.seconds += 150
            raise AwsFailure("DatabaseResumingException")

        client.execute_statement.side_effect = slow_resume
        repository = DataApiContentSourceRepository(client, clock=fake_time.clock, sleep=fake_time.sleep)
        with self.assertRaisesRegex(RuntimeError, "Insufficient time"):
            repository.list_active_rss_sources()
        client.execute_statement.assert_called_once()
        self.assertEqual(fake_time.delays, [])

    def test_deadline_exhaustion_after_sleep_stops_before_another_read(self):
        client, sleep = Mock(), Mock()
        client.execute_statement.side_effect = AwsFailure("DatabaseResumingException")
        clock = Mock(side_effect=[0, 0, 0, 149])
        repository = DataApiContentSourceRepository(client, clock=clock, sleep=sleep)
        with self.assertRaisesRegex(RuntimeError, "Insufficient time"):
            repository.list_active_rss_sources()
        client.execute_statement.assert_called_once()
        sleep.assert_called_once_with(5)

    def test_success_without_dispatch_reserve_fails_visibly(self):
        client = Mock()
        client.execute_statement.return_value = {"records": []}
        remaining = Mock(side_effect=[240000, 29999])
        repository = DataApiContentSourceRepository(client, remaining_time_ms=remaining)
        with self.assertRaisesRegex(RuntimeError, "Insufficient time"):
            repository.list_active_rss_sources()
        client.execute_statement.assert_called_once()

    def test_empty_or_invalid_string_fields_fail_visibly(self):
        for index in range(3):
            for value in ("", None, 123):
                with self.subTest(column=index, value=value):
                    row = [{"stringValue": "source"}, {"stringValue": "user"}, {"stringValue": "url"}]
                    row[index] = {"stringValue": value}
                    client = Mock()
                    client.execute_statement.return_value = {"records": [row]}
                    with self.assertRaisesRegex(RuntimeError, "must be a nonempty string"):
                        DataApiContentSourceRepository(client).list_active_rss_sources()

    def test_creates_an_rds_data_boto3_client(self):
        boto3, botocore = Mock(), Mock()

        with patch("nrt_backend.lambdas.source_dispatch.repository.import_module",
                   side_effect=lambda name: {"boto3": boto3, "botocore.config": botocore}[name]):
            _rds_data_client()

        botocore.Config.assert_called_once_with(
            connect_timeout=2, read_timeout=60,
            retries={"mode": "standard", "total_max_attempts": 1},
        )
        boto3.client.assert_called_once_with("rds-data", config=botocore.Config.return_value)


if __name__ == "__main__":
    unittest.main()
