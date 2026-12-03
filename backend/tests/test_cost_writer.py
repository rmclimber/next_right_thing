import unittest
from unittest.mock import Mock, patch

import psycopg

from nrt_backend.content_items import repository
from nrt_backend.lambdas.content_item_writer import handler as writer
from nrt_backend.shared import database
from test_content_item_writer_handler import message
from test_content_items_repository import FakeConnection, FakeCursor, new_item


class WriterCostTests(unittest.TestCase):
    def test_cold_warm_expired_batches_close_connections_and_bound_secret_reads(self):
        database._credential_cache.clear()
        self.addCleanup(database._credential_cache.clear)
        driver = Mock()
        connections = [FakeConnection(FakeCursor(fetchone_result=(True, True))) for _ in range(3)]
        driver.connect.side_effect = connections
        records = [dict(message(), messageId=str(i)) for i in range(5)]
        with patch.object(database, "database_config", return_value={"host": "db", "port": 5432, "dbname": "nrt", "secret_arn": "a"}), \
                patch.object(database, "import_module", return_value=driver), \
                patch.object(database, "_fetch_credentials", return_value={"user": "user", "password": "private"}) as secrets, \
                patch.object(database, "monotonic", return_value=0) as clock:
            for index in range(3):
                if index == 2:
                    clock.return_value = database.CREDENTIAL_TTL_SECONDS
                self.assertEqual(writer.handler({"Records": records}, None), {"batchItemFailures": []})
                self.assertEqual(driver.connect.call_count, index + 1)
                self.assertEqual(secrets.call_count, 1 if index < 2 else 2)
                self.assertTrue(connections[index].closed)

    def test_valid_and_duplicate_batch_use_one_closed_connection(self):
        cursor = FakeCursor()
        cursor.fetchone = Mock(side_effect=[(True, True), (True, False), (False, False), (True, True)])
        connection = FakeConnection(cursor)
        records = [message(external_id=str(i)) for i in range(4)]
        records.insert(2, {"messageId": "malformed", "body": "{"})
        with patch.object(repository, "connect", return_value=connection) as connect, \
                self.assertLogs(writer.logger, level="INFO") as logs:
            self.assertEqual(writer.handler({"Records": records}, None), {"batchItemFailures": []})
        self.assertEqual(connect.call_count, 1)
        self.assertEqual(len(cursor.executions), 4)
        self.assertTrue(connection.closed)
        self.assertIn("inserted=2 already_existing=1 rejected=2 failed=0", " ".join(logs.output))

    def test_statement_error_rolls_back_and_valid_sibling_uses_same_connection(self):
        cursor = FakeCursor(fetchone_result=(True, True))
        cursor.execute = Mock(side_effect=[psycopg.errors.CheckViolation("private content body"), None])
        connection = FakeConnection(cursor)
        connection.rollback = Mock()
        bad, good = message(), message()
        bad["messageId"], good["messageId"] = "bad", "good"
        with patch.object(repository, "connect", return_value=connection) as connect, \
                self.assertLogs(writer.logger, level="INFO") as logs:
            result = writer.handler({"Records": [bad, good]}, None)
        self.assertEqual(result, {"batchItemFailures": [{"itemIdentifier": "bad"}]})
        connection.rollback.assert_called_once()
        self.assertEqual(connect.call_count, 1)
        self.assertTrue(connection.committed)
        self.assertTrue(connection.closed)
        self.assertNotIn("private content", " ".join(logs.output))

    def test_broken_connection_is_replaced_once_without_replaying_failed_item(self):
        broken = FakeConnection(FakeCursor())
        broken.cursor_instance.execute = Mock(side_effect=psycopg.OperationalError("connection lost"))
        broken.rollback = Mock(side_effect=psycopg.OperationalError("closed"))
        healthy = FakeConnection(FakeCursor(fetchone_result=(True, True)))
        records = [dict(message(), messageId=str(i)) for i in range(3)]
        with patch.object(repository, "connect", side_effect=[broken, healthy]) as connect:
            result = writer.handler({"Records": records}, None)
        self.assertEqual(result, {"batchItemFailures": [{"itemIdentifier": "0"}]})
        self.assertEqual(connect.call_count, 2)
        self.assertTrue(broken.closed and healthy.closed)

    def test_two_failed_opens_exhaust_batch_budget_without_per_record_storm(self):
        records = [dict(message(), messageId=str(i)) for i in range(5)]
        with patch.object(repository, "connect", side_effect=psycopg.OperationalError("offline")) as connect:
            result = writer.handler({"Records": records}, None)
        self.assertEqual(connect.call_count, 2)
        self.assertEqual(result, {"batchItemFailures": [{"itemIdentifier": str(i)} for i in range(5)]})

    def test_failed_commit_retries_record_and_leaves_sibling_transaction_usable(self):
        connection = FakeConnection(FakeCursor(fetchone_result=(True, True)))
        connection.commit = Mock(side_effect=[psycopg.errors.SerializationFailure(), None])
        with patch.object(repository, "connect", return_value=connection) as connect:
            result = writer.handler({"Records": [dict(message(), messageId="0"), dict(message(), messageId="1")]}, None)
        self.assertEqual(result, {"batchItemFailures": [{"itemIdentifier": "0"}]})
        self.assertEqual(connect.call_count, 1)
        self.assertTrue(connection.rolled_back and connection.closed)

    def test_invalid_only_batch_does_not_open_database(self):
        with patch.object(repository, "connect") as connect:
            self.assertEqual(writer.handler({"Records": [{"messageId": "bad", "body": "{"}]}, None), {"batchItemFailures": []})
        connect.assert_not_called()

    def test_standalone_create_contract_and_batch_cleanup_on_exception(self):
        connection = FakeConnection(FakeCursor(fetchone_result=(True, True)))
        with patch.object(repository, "connect", return_value=connection):
            repo = repository.ContentItemRepository()
            with self.assertRaises(RuntimeError):
                with repo.batch():
                    self.assertTrue(repo.create(new_item()))
                    raise RuntimeError("abort")
        self.assertTrue(connection.closed)
