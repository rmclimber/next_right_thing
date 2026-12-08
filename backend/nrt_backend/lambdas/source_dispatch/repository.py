import logging
import os
import time
from importlib import import_module


logger = logging.getLogger(__name__)

CONNECT_TIMEOUT_SECONDS = 2
READ_TIMEOUT_SECONDS = 60
REQUEST_BUDGET_SECONDS = CONNECT_TIMEOUT_SECONDS + READ_TIMEOUT_SECONDS
RETRY_DELAYS_SECONDS = (5, 10)
# The 240-second Lambda allows 201 seconds of calls/backoff plus 9s overhead.
READ_BUDGET_SECONDS = 210
DISPATCH_RESERVE_SECONDS = 30


LIST_ACTIVE_RSS_SOURCES_SQL = """
SELECT id, user_id, url
FROM content_sources
WHERE status = 'active'
  AND source_type = 'rss';
"""


class DataApiContentSourceRepository:
    """Reads active RSS Content Sources for the non-VPC dispatcher only."""

    def __init__(self, client=None, *, remaining_time_ms=None, sleep=None, clock=None):
        self._client = client if client is not None else _rds_data_client()
        self._remaining_time_ms = remaining_time_ms
        self._sleep = sleep if sleep is not None else time.sleep
        self._clock = clock if clock is not None else time.monotonic

    def list_active_rss_sources(self):
        deadline = self._clock() + READ_BUDGET_SECONDS
        configuration = {
            "resourceArn": _required_env("DATABASE_CLUSTER_ARN"),
            "secretArn": _required_env("DB_SECRET_ARN"),
            "database": _required_env("DB_NAME"),
        }
        logger.warning("Executing active RSS source query through RDS Data API")
        for attempt in range(len(RETRY_DELAYS_SECONDS) + 1):
            self._check_budget(deadline, REQUEST_BUDGET_SECONDS)
            try:
                response = self._client.execute_statement(
                    **configuration, sql=LIST_ACTIVE_RSS_SOURCES_SQL,
                )
                break
            except Exception as error:
                error_response = getattr(error, "response", None)
                retryable = (
                    isinstance(error_response, dict)
                    and isinstance(error_response.get("Error"), dict)
                    and error_response["Error"].get("Code") == "DatabaseResumingException"
                )
                if not retryable or attempt == len(RETRY_DELAYS_SECONDS):
                    raise
                delay = RETRY_DELAYS_SECONDS[attempt]
                # Preserve enough time for another complete read and SQS dispatch.
                self._check_budget(deadline, delay + REQUEST_BUDGET_SECONDS)
                logger.warning(
                    "Aurora is resuming; retrying active RSS source read: attempt=%s delay_seconds=%s",
                    attempt + 2, delay,
                )
                self._sleep(delay)

        if not isinstance(response, dict):
            raise RuntimeError("Malformed RDS Data API response: expected an object")
        records = response.get("records")
        if not isinstance(records, list):
            raise RuntimeError("Malformed RDS Data API response: records must be a list")

        sources = [_decode_source_record(record) for record in records]
        self._check_budget(deadline, 0)
        logger.warning("Retrieved %s active RSS content sources", len(sources))
        return sources

    def _check_budget(self, deadline, work_seconds):
        if deadline - self._clock() < work_seconds or (
            self._remaining_time_ms is not None
            and self._remaining_time_ms() / 1000 < work_seconds + DISPATCH_RESERVE_SECONDS
        ):
            raise RuntimeError("Insufficient time remaining for active RSS source read")


def _decode_source_record(record):
    if not isinstance(record, list) or len(record) != 3:
        raise RuntimeError("Malformed RDS Data API response: expected three source columns")

    source_id, user_id, url = (_string_value(field, name) for field, name in zip(record, ("id", "user_id", "url")))
    return {"id": source_id, "user_id": user_id, "url": url}


def _string_value(field, name):
    if not isinstance(field, dict) or set(field) != {"stringValue"}:
        raise RuntimeError(f"Malformed RDS Data API response: {name} must be a stringValue")

    value = field["stringValue"]
    if not isinstance(value, str) or not value:
        raise RuntimeError(f"Malformed RDS Data API response: {name} must be a nonempty string")
    return value


def _required_env(name):
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _rds_data_client():
    config = import_module("botocore.config").Config(
        connect_timeout=CONNECT_TIMEOUT_SECONDS,
        # Data API's server statement timeout is 45 seconds; allow its response.
        read_timeout=READ_TIMEOUT_SECONDS,
        retries={"mode": "standard", "total_max_attempts": 1},
    )
    return import_module("boto3").client("rds-data", config=config)
