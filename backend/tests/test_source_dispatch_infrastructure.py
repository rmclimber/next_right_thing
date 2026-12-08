"""Protect the dispatcher timeout budget and its existing network/schedule boundary."""

import unittest
from pathlib import Path

import yaml

from test_embedding_refresh_infrastructure import CloudFormationLoader

from nrt_backend.lambdas.source_dispatch.repository import (
    DISPATCH_RESERVE_SECONDS,
    READ_BUDGET_SECONDS,
    REQUEST_BUDGET_SECONDS,
    RETRY_DELAYS_SECONDS,
)


class SourceDispatchInfrastructureTests(unittest.TestCase):
    def test_resume_budget_preserves_paused_schedules_and_queue_consumers(self):
        path = Path(__file__).resolve().parents[2] / "infra/ingestion/ingestion.yaml"
        template = yaml.load(path.read_text(), Loader=CloudFormationLoader)
        resources = template["Resources"]
        self.assertEqual(resources["SourceDispatchFunction"]["Properties"]["Timeout"], 240)
        for parameter in ("EnableBackgroundProcessing", "EnableEmbeddingRefresh"):
            self.assertEqual(template["Parameters"][parameter]["Default"], "false")
        self.assertEqual(resources["SourceDispatchSchedule"]["Properties"]["State"],
                         {"If": ["BackgroundProcessingEnabled", "ENABLED", "DISABLED"]})
        self.assertEqual(resources["EmbeddingRefreshSchedule"]["Properties"]["State"],
                         {"If": ["EmbeddingRefreshEnabled", "ENABLED", "DISABLED"]})
        self.assertEqual(template["Conditions"]["EmbeddingRefreshEnabled"], {"And": [
            {"Condition": "BackgroundProcessingEnabled"},
            {"Equals": [{"Ref": "EnableEmbeddingRefresh"}, "true"]},
        ]})
        for mapping in ("RssFetchEventSourceMapping", "ContentItemWriterEventSourceMapping"):
            self.assertEqual(resources[mapping]["Properties"]["Enabled"],
                             {"If": ["BackgroundProcessingEnabled", True, False]})

    def test_existing_dispatcher_has_time_for_three_reads_backoff_and_sends(self):
        path = Path(__file__).resolve().parents[2] / "infra/ingestion/ingestion.yaml"
        # BaseLoader preserves the template shape without evaluating CFN tags.
        resources = yaml.load(path.read_text(), Loader=yaml.BaseLoader)["Resources"]
        dispatch = resources["SourceDispatchFunction"]["Properties"]
        self.assertEqual(int(dispatch["Timeout"]), 240)
        self.assertEqual(READ_BUDGET_SECONDS + DISPATCH_RESERVE_SECONDS, 240)
        self.assertEqual(3 * REQUEST_BUDGET_SECONDS + sum(RETRY_DELAYS_SECONDS) + DISPATCH_RESERVE_SECONDS, 231)
        self.assertNotIn("VpcConfig", dispatch)
        self.assertEqual(resources["SourceDispatchSchedule"]["Properties"]["ScheduleExpression"], "rate(120 minutes)")
        self.assertEqual(resources["RssFetchFunction"]["Properties"]["Timeout"], "60")
        self.assertEqual(resources["ContentItemWriterFunction"]["Properties"]["Timeout"], "60")
        self.assertEqual(resources["EmbeddingRefreshFunction"]["Properties"]["Timeout"], "300")
