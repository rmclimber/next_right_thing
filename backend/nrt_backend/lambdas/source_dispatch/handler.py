import json
import logging
import os
from importlib import import_module

from nrt_backend.lambdas.source_dispatch.repository import DataApiContentSourceRepository


logger = logging.getLogger(__name__)


def handler(event, context):
    queue_url = _required_env("FETCH_JOBS_QUEUE_URL")
    remaining_time_ms = getattr(context, "get_remaining_time_in_millis", None)
    sources = DataApiContentSourceRepository(
        remaining_time_ms=remaining_time_ms if callable(remaining_time_ms) else None,
    ).list_active_rss_sources()

    logger.warning("Initializing SQS client for dispatching RSS fetch jobs")
    client = _sqs_client()

    logger.warning("Dispatching %s RSS fetch jobs to SQS queue: %s", len(sources), queue_url)
    sent_count = 0
    for source in sources:
        job = {
            "user_id": source["user_id"],
            "content_source_id": source["id"],
            "url": source["url"],
        }
        try:
            client.send_message(QueueUrl=queue_url, MessageBody=json.dumps(job))
            sent_count += 1
        except Exception:
            logger.exception(
                "RSS fetch job dispatch failed for content_source_id=%s",
                source["id"],
            )
            raise
    logger.warning("Successfully dispatched %s RSS fetch jobs to SQS queue: %s", sent_count, queue_url)

    logger.info("RSS source dispatch completed: dispatched=%s", len(sources))


def _required_env(name):
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _sqs_client():
    return import_module("boto3").client("sqs")
