import itertools
import unittest
from pathlib import Path

import yaml

from test_embedding_refresh_infrastructure import CloudFormationLoader

ROOT = Path(__file__).resolve().parents[2]


class PauseInfrastructureTests(unittest.TestCase):
    def setUp(self):
        self.template = yaml.load((ROOT / "infra/ingestion/ingestion.yaml").read_text(), Loader=CloudFormationLoader)
        self.resources = self.template["Resources"]
        self.workflow = yaml.safe_load((ROOT / ".github/workflows/deploy-stack.yml").read_text())

    def evaluate(self, node, params):
        if not isinstance(node, dict):
            return node
        key, value = next(iter(node.items()))
        if key == "Ref":
            return params.get(value, self.template["Parameters"][value].get("Default"))
        if key == "Condition":
            return self.evaluate(self.template["Conditions"][value], params)
        if key == "Equals":
            return self.evaluate(value[0], params) == self.evaluate(value[1], params)
        if key == "And":
            return all(self.evaluate(entry, params) for entry in value)
        if key == "If":
            enabled = self.evaluate(self.template["Conditions"][value[0]], params)
            return self.evaluate(value[1 if enabled else 2], params)
        self.fail(f"Unknown intrinsic {key}")

    def test_default_and_explicit_controls_gate_all_four_existing_resources(self):
        controls = (None, "false", "true")
        for master, embedding in itertools.product(controls, repeat=2):
            params = {}
            if master is not None:
                params["EnableBackgroundProcessing"] = master
            if embedding is not None:
                params["EnableEmbeddingRefresh"] = embedding
            with self.subTest(params=params):
                for name in ("RssFetchEventSourceMapping", "ContentItemWriterEventSourceMapping"):
                    resource = self.resources[name]
                    self.assertNotIn("Condition", resource)
                    enabled = self.evaluate(resource["Properties"]["Enabled"], params)
                    self.assertIs(enabled, master == "true")
                for name, expected in (("SourceDispatchSchedule", master == "true"),
                                       ("EmbeddingRefreshSchedule", master == embedding == "true")):
                    self.assertNotIn("Condition", self.resources[name])
                    self.assertEqual(self.evaluate(self.resources[name]["Properties"]["State"], params),
                                     "ENABLED" if expected else "DISABLED")
        for name in ("EnableBackgroundProcessing", "EnableEmbeddingRefresh"):
            self.assertEqual(self.template["Parameters"][name]["Default"], "false")

    def test_workflow_normalizes_strings_and_always_deploys_pause_with_database(self):
        job = self.workflow["jobs"]["deploy"]
        for name in ("ENABLE_BACKGROUND_PROCESSING", "ENABLE_EMBEDDING_REFRESH"):
            self.assertEqual(job["env"][name], "${{ vars." + name + " == 'true' && 'true' || 'false' }}")
        steps = {step["name"]: step for step in job["steps"]}
        deploy = steps["Deploy Ingestion Stack"]
        self.assertEqual(deploy["if"], "${{ vars.ENABLE_DATABASE_BACKEND == 'true' }}")
        self.assertIn('EnableBackgroundProcessing="${ENABLE_BACKGROUND_PROCESSING}"', deploy["run"])
        self.assertIn('EnableEmbeddingRefresh="${ENABLE_EMBEDDING_REFRESH}"', deploy["run"])
        self.assertNotIn("BACKGROUND", steps["Deploy API Stack"]["if"])
        self.assertNotIn("BACKGROUND", steps["Deploy Database Stack"]["if"])

    def test_disabled_database_deploy_reconciles_existing_ingestion_before_shared_stack(self):
        steps = self.workflow["jobs"]["deploy"]["steps"]
        pause = next(step for step in steps if step["name"] == "Reconcile Existing Ingestion Pause Without Database Deployment")
        self.assertEqual(pause["if"], "${{ vars.ENABLE_DATABASE_BACKEND != 'true' }}")
        self.assertIn("EnableBackgroundProcessing=false EnableEmbeddingRefresh=false", pause["run"])
        self.assertIn("--template-file infra/ingestion/ingestion.yaml", pause["run"])
        self.assertIn('if [ "${INGESTION_STACK_COUNT}" = "1" ]', pause["run"])
        self.assertIn('--output json', pause["run"])
        self.assertNotIn("|| true", pause["run"])
        self.assertLess(steps.index(pause), next(i for i, step in enumerate(steps) if step["name"] == "Deploy Shared Stack"))

    def test_every_deployment_entry_point_uses_the_same_controls(self):
        entry = yaml.safe_load((ROOT / ".github/workflows/deploy.yml").read_text())
        for job in entry["jobs"].values():
            self.assertEqual(job["uses"], "./.github/workflows/deploy-stack.yml")
            self.assertEqual(set(job["with"]), {"environment"})
        for workflow in (ROOT / ".github/workflows").glob("*.yml"):
            if workflow.name != "deploy-stack.yml":
                self.assertNotIn("infra/ingestion/ingestion.yaml", workflow.read_text())

    def test_counts_are_visible_and_fetch_has_no_new_network_or_iam_resources(self):
        for name in ("RssFetchFunction", "ContentItemWriterFunction"):
            self.assertEqual(self.resources[name]["Properties"]["LoggingConfig"], {
                "LogFormat": "JSON", "ApplicationLogLevel": "INFO", "SystemLogLevel": "WARN",
            })
        self.assertNotIn("VpcConfig", self.resources["RssFetchFunction"]["Properties"])
        self.assertEqual(len([r for r in self.resources.values() if r["Type"] == "AWS::SQS::Queue"]), 2)
