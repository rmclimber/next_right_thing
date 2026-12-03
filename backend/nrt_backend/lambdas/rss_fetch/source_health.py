"""Targeted RDS Data API operations for the non-VPC RSS Fetch Lambda."""

import json
import os
from importlib import import_module


UPDATE_SOURCE_HEALTH_SQL = """
UPDATE content_sources
SET
    last_fetch_status = :status,
    last_fetch_attempt_at = CURRENT_TIMESTAMP,
    last_fetch_success_at = CASE
        WHEN :status = 'healthy' THEN CURRENT_TIMESTAMP
        ELSE last_fetch_success_at
    END,
    last_fetch_error = :error
WHERE id = CAST(:content_source_id AS uuid)
  AND user_id = :user_id;
"""

# Return small ordinal values rather than potentially large external IDs.
KNOWN_EXTERNAL_IDS_SQL = """
WITH owned_source AS (
    SELECT id FROM content_sources
    WHERE id = CAST(:content_source_id AS uuid) AND user_id = :user_id
), requested AS (
    SELECT value AS external_id, ordinality
    FROM jsonb_array_elements_text(CAST(:external_ids AS jsonb)) WITH ORDINALITY
)
SELECT EXISTS (SELECT 1 FROM owned_source),
       COALESCE(jsonb_agg(requested.ordinality) FILTER (WHERE item.id IS NOT NULL), '[]'::jsonb)::text
FROM requested
LEFT JOIN content_items item
  ON item.content_source_id = (SELECT id FROM owned_source)
 AND item.user_id = :user_id
 AND item.external_id = requested.external_id;
"""
KNOWN_ID_BATCH_SIZE = 100
KNOWN_ID_BATCH_BYTES = 16_384


class SourceOwnershipError(ValueError):
    """A fetch job no longer references an owned source."""


class DataApiContentSourceHealthRepository:
    """Health and bounded identity checks without VPC database access."""

    def __init__(self, client=None):
        self._client = client or _rds_data_client()

    def known_external_ids(self, *, user_id, content_source_id, external_ids):
        known = set()
        for chunk in _identity_chunks(external_ids):
            response = self._client.execute_statement(
                resourceArn=_required_env("DATABASE_CLUSTER_ARN"),
                secretArn=_required_env("DB_SECRET_ARN"), database=_required_env("DB_NAME"),
                sql=KNOWN_EXTERNAL_IDS_SQL,
                parameters=[_string_parameter("user_id", user_id),
                            _string_parameter("content_source_id", content_source_id),
                            _string_parameter("external_ids", json.dumps(chunk, ensure_ascii=True))],
            )
            try:
                rows = response["records"]
                if len(rows) != 1 or len(rows[0]) != 2:
                    raise ValueError()
                owned = rows[0][0]["booleanValue"]
                indices = json.loads(rows[0][1]["stringValue"])
                if type(owned) is not bool or not isinstance(indices, list) or any(
                    type(index) is not int or not 1 <= index <= len(chunk) for index in indices
                ):
                    raise ValueError()
            except (KeyError, TypeError, ValueError, IndexError) as error:
                raise RuntimeError("Malformed known-identity Data API response") from error
            if not owned:
                raise SourceOwnershipError("Fetch source is not owned by user")
            known.update(chunk[index - 1] for index in indices)
        return known

    def record(self, *, user_id: str, content_source_id: str, status: str, error: str | None) -> bool:
        response = self._client.execute_statement(
            resourceArn=_required_env("DATABASE_CLUSTER_ARN"),
            secretArn=_required_env("DB_SECRET_ARN"),
            database=_required_env("DB_NAME"),
            sql=UPDATE_SOURCE_HEALTH_SQL,
            parameters=[
                _string_parameter("status", status),
                _string_parameter("content_source_id", content_source_id),
                _string_parameter("user_id", user_id),
                _nullable_string_parameter("error", error),
            ],
        )
        if not isinstance(response, dict):
            raise RuntimeError("Malformed RDS Data API response: expected an object")
        return response.get("numberOfRecordsUpdated", 0) == 1


def _string_parameter(name: str, value: str):
    return {"name": name, "value": {"stringValue": value}}


def _nullable_string_parameter(name: str, value: str | None):
    return {"name": name, "value": {"isNull": True}} if value is None else _string_parameter(name, value)


def _required_env(name: str):
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _rds_data_client():
    return import_module("boto3").client("rds-data")


def _identity_chunks(external_ids):
    chunk, size = [], 2
    has_ids, yielded = False, False
    for external_id in external_ids:
        has_ids = True
        encoded_size = len(json.dumps(external_id, ensure_ascii=True)) + 2
        # Exceptional oversized identities still reach Writer; never truncate/drop them.
        if encoded_size + 2 > KNOWN_ID_BATCH_BYTES:
            continue
        if chunk and (len(chunk) == KNOWN_ID_BATCH_SIZE or size + encoded_size > KNOWN_ID_BATCH_BYTES):
            yield chunk
            yielded = True
            chunk, size = [], 2
        chunk.append(external_id)
        size += encoded_size
    if chunk:
        yield chunk
    elif has_ids and not yielded:
        # Even if every identity bypasses filtering, validate source ownership.
        yield []
