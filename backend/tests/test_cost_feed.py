import json
import os
import unittest
from io import BytesIO
from unittest.mock import Mock, patch

from nrt_backend.lambdas.rss_fetch import handler as fetch
from nrt_backend.lambdas.rss_fetch import source_health as data_api
from test_rss_fetch_handler import JOB, record


class IdentityClient:
    """Data API boundary with persisted source/user identities, never a sent marker."""
    def __init__(self):
        self.persisted = set()
        self.calls = []

    def execute_statement(self, **request):
        self.calls.append(request)
        params = {entry["name"]: entry["value"]["stringValue"] for entry in request["parameters"]}
        ids = json.loads(params["external_ids"])
        indices = [index for index, identity in enumerate(ids, 1)
                   if (params["user_id"], params["content_source_id"], identity) in self.persisted]
        return {"records": [[{"booleanValue": True}, {"stringValue": json.dumps(indices)}]]}


class FeedCostTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "DATABASE_CLUSTER_ARN": "cluster", "DB_SECRET_ARN": "secret", "DB_NAME": "nrt",
            "NORMALIZED_CONTENT_ITEMS_QUEUE_URL": "https://sqs.example/items",
        }))
        self.client = IdentityClient()
        self.enterContext(patch.object(data_api, "_rds_data_client", return_value=self.client))
        self.enterContext(patch.object(fetch, "_record_health"))
        self.sqs = Mock()
        self.enterContext(patch.object(fetch, "_sqs_client", return_value=self.sqs))

    def poll(self, ids, job=JOB):
        entries = [{"id": identity, "title": f"Title {identity}", "link": "https://example.com/item"} for identity in ids]
        with patch.object(fetch, "_feed_entries", return_value=entries):
            return fetch.handler({"Records": [record(job)]}, None)

    def persist_sent(self):
        for call in self.sqs.send_message.call_args_list:
            item = json.loads(call.kwargs["MessageBody"])
            self.client.persisted.add((item["user_id"], item["content_source_id"], item["external_id"]))
        self.sqs.reset_mock()

    def test_two_identical_polls_then_mixed_poll_have_3_0_2_queue_sends(self):
        self.assertEqual(self.poll(["a", "b", "c"]), {"batchItemFailures": []})
        self.assertEqual(self.sqs.send_message.call_count, 3)
        self.persist_sent()
        with self.assertLogs(fetch.logger, level="INFO") as logs:
            self.assertEqual(self.poll(["a", "b", "c"]), {"batchItemFailures": []})
        self.assertEqual(self.sqs.send_message.call_count, 0)
        self.assertIn("duplicate_suppressed=3 published=0", " ".join(logs.output))
        self.assertEqual(self.poll(["late-new", "c", "a", "undated-new", "b"]), {"batchItemFailures": []})
        self.assertEqual(self.sqs.send_message.call_count, 2)
        self.assertEqual(len(self.client.calls), 3)

    def test_body_changes_without_http_validators_do_not_requeue_old_identity(self):
        bodies = [f'<rss version="2.0"><channel><title>Feed</title><link>https://example.com</link><description>Feed</description><item><guid>a</guid><title>{title}</title><link>https://example.com/a</link></item></channel></rss>'.encode()
                  for title in ("First title", "Changed title")]
        with patch.object(fetch, "urlopen", side_effect=[BytesIO(body) for body in bodies]) as http:
            self.assertEqual(fetch.handler({"Records": [record(JOB)]}, None), {"batchItemFailures": []})
            self.persist_sent()
            self.assertEqual(fetch.handler({"Records": [record(JOB)]}, None), {"batchItemFailures": []})
        self.assertEqual(self.sqs.send_message.call_count, 0)
        self.assertEqual(http.call_count, 2)

    def test_in_feed_duplicates_keep_first_metadata_and_other_owners_are_independent(self):
        entries = [{"id": "same", "title": title, "link": "https://example.com/a"} for title in ("First", "Second")]
        with patch.object(fetch, "_feed_entries", return_value=entries):
            fetch.handler({"Records": [record(JOB)]}, None)
        self.assertEqual(self.sqs.send_message.call_count, 1)
        self.assertEqual(json.loads(self.sqs.send_message.call_args.kwargs["MessageBody"])["title"], "First")
        self.persist_sent()
        self.poll(["same"], dict(JOB, content_source_id="another-source"))
        self.poll(["same"], dict(JOB, user_id="another-user"))
        self.assertEqual(self.sqs.send_message.call_count, 2)

    def test_partial_send_has_no_durable_marker_and_retry_keeps_unsent_items(self):
        self.sqs.send_message.side_effect = [None, RuntimeError("SQS unavailable")]
        self.assertEqual(self.poll(["a", "b", "c"]), {"batchItemFailures": [{"itemIdentifier": "message-1"}]})
        self.assertEqual(self.client.persisted, set())
        # Model Writer committing the first successful send, before the source retry.
        self.client.persisted.add((JOB["user_id"], JOB["content_source_id"], "a"))
        self.sqs.reset_mock()
        self.sqs.send_message.side_effect = None
        self.assertEqual(self.poll(["a", "b", "c"]), {"batchItemFailures": []})
        self.assertEqual([json.loads(call.kwargs["MessageBody"])["external_id"]
                          for call in self.sqs.send_message.call_args_list], ["b", "c"])

    def test_worker_lag_leaves_delivery_at_least_once_without_losing_new_content(self):
        self.poll(["a", "b"])
        self.poll(["a", "b"])
        self.assertEqual(self.sqs.send_message.call_count, 4)

    def test_lookup_failure_retries_source_before_any_sends_and_logs_no_diagnostics(self):
        self.client.execute_statement = Mock(side_effect=RuntimeError("private SQL parameters"))
        with self.assertLogs(fetch.logger, level="INFO") as logs:
            self.assertEqual(self.poll(["a"]), {"batchItemFailures": [{"itemIdentifier": "message-1"}]})
        self.sqs.send_message.assert_not_called()
        self.assertNotIn("private SQL", " ".join(logs.output))

    def test_unowned_source_is_acknowledged_without_publication(self):
        self.client.execute_statement = Mock(return_value={"records": [[{"booleanValue": False}, {"stringValue": "[]"}]]})
        self.assertEqual(self.poll(["a"]), {"batchItemFailures": []})
        self.sqs.send_message.assert_not_called()

    def test_all_oversized_ids_still_check_source_ownership(self):
        self.client.execute_statement = Mock(return_value={"records": [[{"booleanValue": False}, {"stringValue": "[]"}]]})
        self.assertEqual(self.poll(["x" * 20_000]), {"batchItemFailures": []})
        self.client.execute_statement.assert_called_once()
        self.sqs.send_message.assert_not_called()

    def test_large_feed_uses_11_bounded_queries_for_1046_identities(self):
        self.poll([str(i) for i in range(1046)])
        self.assertEqual((len(self.client.calls), self.sqs.send_message.call_count), (11, 1046))
        for request in self.client.calls:
            ids = request["parameters"][2]["value"]["stringValue"]
            self.assertLessEqual(len(json.loads(ids)), 100)
            self.assertLessEqual(len(ids.encode()), data_api.KNOWN_ID_BATCH_BYTES)
            self.assertEqual(request["sql"], data_api.KNOWN_EXTERNAL_IDS_SQL)

    def test_byte_bounds_include_escaped_unicode_and_oversized_ids_reach_writer(self):
        ids = ["\u2603" * 1000 + str(i) for i in range(5)] + ["x" * 20_000]
        self.poll(ids)
        self.assertEqual(self.sqs.send_message.call_count, len(ids))
        self.assertEqual(len(self.client.calls), 3)
        self.assertTrue(all(len(call["parameters"][2]["value"]["stringValue"].encode()) <= data_api.KNOWN_ID_BATCH_BYTES
                            for call in self.client.calls))

    def test_malformed_lookup_response_never_suppresses_content(self):
        repo = data_api.DataApiContentSourceHealthRepository(self.client)
        for response in ({}, None, {"records": []}, {"records": [[{"booleanValue": True}, {"stringValue": '[0]'}]]},
                         {"records": [[{"booleanValue": True}, {"stringValue": '[true]'}]]},
                         {"records": [[{"booleanValue": True}, {"stringValue": '[2]'}]]}):
            with self.subTest(response=response):
                self.client.execute_statement = Mock(return_value=response)
                with self.assertRaises(RuntimeError):
                    repo.known_external_ids(user_id="u", content_source_id="s", external_ids=["a"])
