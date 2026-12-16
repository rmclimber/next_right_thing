import unittest
from unittest.mock import Mock, patch

import psycopg

from nrt_backend.content_items import repository
from nrt_backend.lambdas.content_item_writer import handler as writer
from nrt_backend.shared import database
from test_content_item_writer_handler import message
from test_content_items_repository import FakeConnection, FakeCursor


class WriterBudgetTests(unittest.TestCase):
    def context(self, *times):
        return Mock(get_remaining_time_in_millis=Mock(side_effect=times))

    def test_connection_admission_and_return_all_remaining(self):
        records = [dict(message(), messageId=str(i)) for i in range(2)]
        with patch.object(repository, "connect") as connect:
            result = writer.handler({"Records": records}, self.context(34999))
        connect.assert_not_called()
        self.assertEqual(result["batchItemFailures"], [{"itemIdentifier": "0"}, {"itemIdentifier": "1"}])

    def test_connection_exact_boundary_and_reuse_boundary(self):
        connection = FakeConnection(FakeCursor(fetchone_result=(True, True)))
        records = [dict(message(), messageId=str(i)) for i in range(2)]
        with patch.object(repository, "connect", return_value=connection) as connect:
            result = writer.handler({"Records": records}, self.context(35000, 10000, 10000))
        self.assertEqual(result["batchItemFailures"], [])
        self.assertEqual(connect.call_args.kwargs["connect_timeout"], 20)
        self.assertTrue(connection.closed)

    def test_existing_connection_insufficient_time_preserves_first_success(self):
        connection = FakeConnection(FakeCursor(fetchone_result=(True, True)))
        records = [dict(message(), messageId=str(i)) for i in range(3)]
        with patch.object(repository, "connect", return_value=connection):
            result = writer.handler({"Records": records}, self.context(35000, 10000, 9999))
        self.assertEqual(result["batchItemFailures"], [{"itemIdentifier": "1"}, {"itemIdentifier": "2"}])
        self.assertTrue(connection.closed)

    def test_malformed_context_fails_closed(self):
        with patch.object(repository, "connect") as connect:
            result = writer.handler({"Records": [message()]}, object())
        connect.assert_not_called()
        self.assertEqual(len(result["batchItemFailures"]), 1)

    def test_late_connect_success_does_not_start_statement(self):
        connection = FakeConnection(FakeCursor(fetchone_result=(True, True)))
        with patch.object(repository, "connect", return_value=connection):
            result = writer.handler({"Records": [message()]}, self.context(35000, 9999))
        self.assertEqual(len(result["batchItemFailures"]), 1)
        self.assertEqual(connection.cursor_instance.executions, [])
        self.assertTrue(connection.closed)

    def test_value_error_during_persistence_is_retried(self):
        with patch.object(repository, "connect", side_effect=ValueError("private")), \
             self.assertLogs(writer.logger, level="ERROR") as logs:
            result = writer.handler({"Records": [message()]}, self.context(35000))
        self.assertEqual(len(result["batchItemFailures"]), 1)
        self.assertNotIn("private", " ".join(logs.output))

    def test_refresh_rechecks_budget_before_second_driver_call(self):
        driver = Mock()
        driver.connect.side_effect = psycopg.errors.InvalidPassword("private")
        check = Mock(side_effect=[None, None, repository.WriterBudgetExceeded()])
        with patch.object(database, "database_config", return_value={"host": "h", "port": 1, "dbname": "d", "secret_arn": "s"}), \
             patch.object(database, "database_credentials", return_value={"user": "u", "password": "p"}), \
             patch.object(database, "invalidate_credentials"), \
             patch.object(database, "import_module", return_value=driver):
            with self.assertRaises(repository.WriterBudgetExceeded):
                database.connect(connect_timeout=20, before_connect=check)
        self.assertEqual(driver.connect.call_count, 1)

    def test_failure_diagnostics_do_not_leak_exception(self):
        private = "password sql host url content private"
        with patch.object(repository, "connect", side_effect=psycopg.OperationalError(private)), \
             self.assertLogs(writer.logger, level="ERROR") as logs:
            result = writer.handler({"Records": [message()]}, self.context(35000))
        self.assertEqual(len(result["batchItemFailures"]), 1)
        self.assertIn("stage=connect category=connection", " ".join(logs.output))
        self.assertNotIn(private, " ".join(logs.output))

    def test_unknown_failure_does_not_claim_resume(self):
        with patch.object(repository, "connect", side_effect=RuntimeError("private secret")), \
             self.assertLogs(writer.logger, level="ERROR") as logs:
            result = writer.handler({"Records": [message()]}, self.context(35000))
        output = " ".join(logs.output)
        self.assertEqual(len(result["batchItemFailures"]), 1)
        self.assertIn("category=unknown sqlstate=none", output)
        self.assertNotIn("private secret", output)
        self.assertNotIn("resume", output)


if __name__ == "__main__":
    unittest.main()
