import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from nrt_backend.lambdas.source_dispatch import handler as dispatch_handler
from nrt_backend.lambdas.source_dispatch import repository as source_repository


class SourceDispatchHandlerTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {"FETCH_JOBS_QUEUE_URL": "https://sqs.example/jobs"})
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def test_active_rss_source_is_dispatched_with_the_fetch_job_contract(self):
        repository = Mock()
        repository.list_active_rss_sources.return_value = [
            {"id": "source-id", "user_id": "user-id", "url": "https://example.com/feed.xml"}
        ]
        sqs = Mock()
        with (
            patch.object(dispatch_handler, "DataApiContentSourceRepository", return_value=repository),
            patch.object(dispatch_handler, "_sqs_client", return_value=sqs),
        ):
            dispatch_handler.handler({}, None)

        self.assertEqual(
            json.loads(sqs.send_message.call_args.kwargs["MessageBody"]),
            {"user_id": "user-id", "content_source_id": "source-id", "url": "https://example.com/feed.xml"},
        )

    def test_no_paused_archived_or_unsupported_sources_are_dispatched_when_query_returns_none(self):
        repository = Mock()
        repository.list_active_rss_sources.return_value = []
        sqs = Mock()
        with (
            patch.object(dispatch_handler, "DataApiContentSourceRepository", return_value=repository),
            patch.object(dispatch_handler, "_sqs_client", return_value=sqs),
        ):
            dispatch_handler.handler({}, None)
        sqs.send_message.assert_not_called()

    def test_database_failure_surfaces(self):
        repository = Mock()
        repository.list_active_rss_sources.side_effect = RuntimeError("database unavailable")
        with patch.object(dispatch_handler, "DataApiContentSourceRepository", return_value=repository):
            with self.assertRaisesRegex(RuntimeError, "database unavailable"):
                dispatch_handler.handler({}, None)

    def test_uses_the_data_api_repository_instead_of_the_shared_postgresql_path(self):
        repository = Mock()
        repository.list_active_rss_sources.return_value = []
        sqs = Mock()

        with (
            patch.object(dispatch_handler, "DataApiContentSourceRepository", return_value=repository),
            patch.object(dispatch_handler, "_sqs_client", return_value=sqs),
        ):
            dispatch_handler.handler({}, None)

        repository.list_active_rss_sources.assert_called_once_with()

    def test_sqs_failure_surfaces(self):
        repository = Mock()
        repository.list_active_rss_sources.return_value = [{"id": "source-id", "user_id": "user-id", "url": "https://example.com/feed.xml"}]
        sqs = Mock()
        sqs.send_message.side_effect = RuntimeError("SQS unavailable")
        with (
            patch.object(dispatch_handler, "DataApiContentSourceRepository", return_value=repository),
            patch.object(dispatch_handler, "_sqs_client", return_value=sqs),
            self.assertRaisesRegex(RuntimeError, "SQS unavailable"),
        ):
            dispatch_handler.handler({}, None)


class AwsFailure(RuntimeError):
    def __init__(self, code):
        super().__init__("Provider error body")
        self.response = {"Error": {"Code": code}}


class SourceDispatchReadAndDispatchTests(unittest.TestCase):
    """Exercise the real read/retry/validation boundary before mocked SQS sends."""

    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "FETCH_JOBS_QUEUE_URL": "https://sqs.example/jobs",
            "DATABASE_CLUSTER_ARN": "cluster-arn", "DB_SECRET_ARN": "secret-arn", "DB_NAME": "nrt",
        }, clear=True))
        self.rds, self.sqs = Mock(), Mock()
        self.enterContext(patch.object(source_repository, "_rds_data_client", return_value=self.rds))
        self.sqs_factory = self.enterContext(patch.object(dispatch_handler, "_sqs_client", return_value=self.sqs))
        self.sleep = self.enterContext(patch.object(source_repository.time, "sleep"))
        self.enterContext(patch.object(source_repository.time, "monotonic", return_value=0))
        self.response = {"records": [
            [{"stringValue": "source-1"}, {"stringValue": "user-1"}, {"stringValue": "https://example.com/1"}],
            [{"stringValue": "source-2"}, {"stringValue": "user-2"}, {"stringValue": "https://example.com/2"}],
        ]}

    def test_recovery_dispatches_once_per_source_only_after_complete_read(self):
        def read(**kwargs):
            self.sqs_factory.assert_not_called()
            self.sqs.send_message.assert_not_called()
            if self.rds.execute_statement.call_count == 1:
                raise AwsFailure("DatabaseResumingException")
            return self.response

        self.rds.execute_statement.side_effect = read
        dispatch_handler.handler({}, SimpleNamespace(get_remaining_time_in_millis=lambda: 240000))

        self.assertEqual(self.rds.execute_statement.call_count, 2)
        self.sleep.assert_called_once_with(5)
        self.assertEqual(self.sqs.send_message.call_count, 2)
        self.assertEqual([json.loads(entry.kwargs["MessageBody"]) for entry in self.sqs.send_message.call_args_list], [
            {"content_source_id": "source-1", "user_id": "user-1", "url": "https://example.com/1"},
            {"content_source_id": "source-2", "user_id": "user-2", "url": "https://example.com/2"},
        ])
        self.assertTrue(all(entry.kwargs["QueueUrl"] == "https://sqs.example/jobs"
                            for entry in self.sqs.send_message.call_args_list))

    def test_warm_read_and_context_without_lambda_method(self):
        for context in (None, object(), SimpleNamespace(get_remaining_time_in_millis=None)):
            with self.subTest(context=context):
                self.rds.reset_mock()
                self.sqs.reset_mock()
                self.rds.execute_statement.return_value = self.response
                dispatch_handler.handler({}, context)
                self.rds.execute_statement.assert_called_once()
                self.assertEqual(self.sqs.send_message.call_count, 2)
                self.sleep.assert_not_called()

    def test_read_failure_never_initializes_sqs_or_sends_jobs(self):
        for code, attempts in (("DatabaseResumingException", 3), ("AccessDeniedException", 1)):
            with self.subTest(code=code):
                self.rds.reset_mock()
                self.sleep.reset_mock()
                error = AwsFailure(code)
                self.rds.execute_statement.side_effect = error
                with self.assertRaises(AwsFailure) as raised:
                    dispatch_handler.handler({}, None)
                self.assertIs(raised.exception, error)
                self.assertEqual(self.rds.execute_statement.call_count, attempts)
                self.assertEqual([entry.args[0] for entry in self.sleep.call_args_list],
                                 [5, 10] if attempts == 3 else [])
                self.sqs_factory.assert_not_called()
                self.sqs.send_message.assert_not_called()

    def test_malformed_later_source_sends_no_earlier_jobs(self):
        self.response["records"].append([{"stringValue": "broken"}])
        self.rds.execute_statement.return_value = self.response
        with self.assertRaisesRegex(RuntimeError, "expected three source columns"):
            dispatch_handler.handler({}, None)
        self.rds.execute_statement.assert_called_once()
        self.sleep.assert_not_called()
        self.sqs_factory.assert_not_called()
        self.sqs.send_message.assert_not_called()

    def test_empty_sources_send_no_jobs(self):
        self.rds.execute_statement.return_value = {"records": []}
        dispatch_handler.handler({}, None)
        self.rds.execute_statement.assert_called_once()
        self.sleep.assert_not_called()
        self.sqs.send_message.assert_not_called()

    def test_missing_records_is_a_visible_failure_with_no_jobs(self):
        self.rds.execute_statement.return_value = {}
        with self.assertRaisesRegex(RuntimeError, "records must be a list"):
            dispatch_handler.handler({}, None)
        self.rds.execute_statement.assert_called_once()
        self.sleep.assert_not_called()
        self.sqs_factory.assert_not_called()

    def test_insufficient_lambda_time_before_read_or_retry_sends_no_jobs(self):
        for remaining, attempts in (([91999], 0), ([240000, 96999], 1), ([240000, 97000, 91999], 1)):
            with self.subTest(remaining=remaining):
                self.rds.reset_mock()
                self.sleep.reset_mock()
                self.rds.execute_statement.side_effect = AwsFailure("DatabaseResumingException")
                context = SimpleNamespace(get_remaining_time_in_millis=Mock(side_effect=remaining))
                with self.assertRaisesRegex(RuntimeError, "Insufficient time"):
                    dispatch_handler.handler({}, context)
                self.assertEqual(self.rds.execute_statement.call_count, attempts)
                self.assertEqual(self.sleep.call_count, 1 if len(remaining) == 3 else 0)
                self.sqs_factory.assert_not_called()
                self.sqs.send_message.assert_not_called()

    def test_missing_configuration_fails_visibly_with_no_jobs(self):
        for name in ("FETCH_JOBS_QUEUE_URL", "DATABASE_CLUSTER_ARN", "DB_SECRET_ARN", "DB_NAME"):
            with self.subTest(name=name), patch.dict(os.environ):
                del os.environ[name]
                with self.assertRaisesRegex(RuntimeError, name):
                    dispatch_handler.handler({}, None)
                self.rds.execute_statement.assert_not_called()
                self.sleep.assert_not_called()
                self.sqs_factory.assert_not_called()

    def test_sqs_failure_after_recovery_does_not_restart_read_or_resend_success(self):
        self.rds.execute_statement.side_effect = [AwsFailure("DatabaseResumingException"), self.response]
        error = RuntimeError("SQS unavailable")
        self.sqs.send_message.side_effect = [None, error]
        with self.assertRaises(RuntimeError) as raised:
            dispatch_handler.handler({}, None)
        self.assertIs(raised.exception, error)
        self.assertEqual(self.rds.execute_statement.call_count, 2)
        self.assertEqual(self.sqs.send_message.call_count, 2)
        self.sleep.assert_called_once_with(5)
        self.assertEqual([json.loads(entry.kwargs["MessageBody"])["content_source_id"]
                          for entry in self.sqs.send_message.call_args_list], ["source-1", "source-2"])
