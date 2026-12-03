import unittest
from unittest.mock import Mock, patch

import psycopg

from nrt_backend.shared import database


class CredentialCostTests(unittest.TestCase):
    def setUp(self):
        database._credential_cache.clear()
        self.addCleanup(database._credential_cache.clear)
        self.clock = self.enterContext(patch.object(database, "monotonic", return_value=0))
        self.fetch_original = database._fetch_credentials
        self.fetch = self.enterContext(patch.object(database, "_fetch_credentials", return_value={"user": "user", "password": "old"}))

    def test_cold_warm_expiry_and_distinct_secret_counts(self):
        first = database.database_credentials("a")
        first["password"] = "mutated"
        for _ in range(20):
            self.assertEqual(database.database_credentials("a")["password"], "old")
        self.assertEqual(self.fetch.call_count, 1)
        database.database_credentials("b")
        self.assertEqual(self.fetch.call_count, 2)
        self.clock.return_value = database.CREDENTIAL_TTL_SECONDS
        database.database_credentials("a")
        self.assertEqual(self.fetch.call_count, 3)
        self.assertNotIn("b", database._credential_cache)

    def test_entry_bound_evicts_least_recently_used_secret(self):
        for i in range(database.CREDENTIAL_CACHE_MAX_ENTRIES):
            database.database_credentials(str(i))
        database.database_credentials("0")
        database.database_credentials("extra")
        self.assertEqual(len(database._credential_cache), database.CREDENTIAL_CACHE_MAX_ENTRIES)
        self.assertIn("0", database._credential_cache)
        self.assertNotIn("1", database._credential_cache)

    def test_failed_retrieval_is_never_cached_including_after_expiry(self):
        database.database_credentials("a")
        self.clock.return_value = database.CREDENTIAL_TTL_SECONDS
        self.fetch.side_effect = RuntimeError("secret service unavailable")
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                database.database_credentials("a")
        self.assertNotIn("a", database._credential_cache)
        self.assertEqual(self.fetch.call_count, 3)

    def _driver(self):
        self.enterContext(patch.object(database, "database_config", return_value={
            "host": "db", "port": 5432, "dbname": "nrt", "secret_arn": "a",
        }))
        driver = Mock()
        self.enterContext(patch.object(database, "import_module", return_value=driver))
        return driver

    def test_authentication_failure_refreshes_once_then_recovers(self):
        database.database_credentials("a")
        self.fetch.return_value = {"user": "user", "password": "rotated"}
        driver = self._driver()
        driver.connect.side_effect = [psycopg.errors.InvalidPassword(), "connected"]
        with self.assertLogs(database.logger, level="WARNING") as logs:
            self.assertEqual(database.connect(), "connected")
        self.assertEqual(self.fetch.call_count, 2)
        self.assertEqual(driver.connect.call_count, 2)
        self.assertEqual([call.kwargs["password"] for call in driver.connect.call_args_list], ["old", "rotated"])
        self.assertNotIn("rotated", " ".join(logs.output))
        driver.connect.side_effect = None
        database.connect()
        self.assertEqual(self.fetch.call_count, 2)

    def test_second_auth_failure_evicts_rejected_refresh(self):
        driver = self._driver()
        driver.connect.side_effect = psycopg.OperationalError('FATAL: password authentication failed for user "user"')
        with self.assertRaises(psycopg.OperationalError):
            database.connect()
        self.assertEqual((self.fetch.call_count, driver.connect.call_count), (2, 2))
        self.assertNotIn("a", database._credential_cache)

    def test_rotation_secret_failure_does_not_restore_old_credentials(self):
        driver = self._driver()
        driver.connect.side_effect = psycopg.errors.InvalidPassword()
        self.fetch.side_effect = [{"user": "user", "password": "old"}, RuntimeError("unavailable")]
        with self.assertRaises(RuntimeError):
            database.connect()
        self.assertEqual((self.fetch.call_count, driver.connect.call_count), (2, 1))
        self.assertNotIn("a", database._credential_cache)

    def test_network_and_statement_errors_do_not_refresh_credentials(self):
        driver = self._driver()
        for error in (psycopg.OperationalError("timeout"), psycopg.errors.QueryCanceled(), RuntimeError("unexpected")):
            driver.connect.side_effect = error
            with self.assertRaises(type(error)):
                database.connect()
        self.assertEqual((self.fetch.call_count, driver.connect.call_count), (1, 3))

    def test_malformed_secret_is_not_cached_or_logged(self):
        # Exercise the real decoder; mock only the Secrets Manager boundary.
        client = Mock()
        client.get_secret_value.return_value = {"SecretString": '{"username":"user","password":""}'}
        boto = Mock()
        boto.client.return_value = client
        config = Mock()
        with patch.object(database, "import_module", side_effect=lambda name: boto if name == "boto3" else config), \
                patch.object(database, "_fetch_credentials", side_effect=self.fetch_original):
            for _ in range(2):
                with self.assertRaises(database.DatabaseConfigurationError):
                    database.database_credentials("a")
        self.assertEqual(client.get_secret_value.call_count, 2)
        self.assertNotIn("a", database._credential_cache)
