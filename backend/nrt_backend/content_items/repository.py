from dataclasses import dataclass
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import UUID, uuid4
import logging

from psycopg import InterfaceError, OperationalError

from nrt_backend.shared.database import connect


CONTENT_TYPES = frozenset({"article", "podcast_episode", "video", "research_article", "book"})


INSERT_CONTENT_ITEM_SQL = """
WITH owned_source AS (
    SELECT id
    FROM content_sources
    WHERE id = %s
    AND user_id = %s
), inserted AS (
    INSERT INTO content_items (
        id,
        user_id,
        content_source_id,
        external_id,
        title,
        url,
        summary,
        published_at,
        discovered_at,
        created_at,
        updated_at,
        content_type,
        duration_minutes
    )
    SELECT
        %s,
        %s,
        owned_source.id,
        %s,
        %s,
        %s,
        %s,
        %s,
        %s,
        %s,
        %s,
        %s,
        %s
    FROM owned_source
    ON CONFLICT (content_source_id, external_id) DO NOTHING
    RETURNING id
)
SELECT
    EXISTS (SELECT 1 FROM owned_source) AS source_owned,
    EXISTS (SELECT 1 FROM inserted) AS inserted;
"""


LIST_CONTENT_ITEMS_SQL = """
SELECT
    content_items.id,
    content_items.content_source_id,
    content_items.external_id,
    content_items.title,
    content_items.url,
    content_items.summary,
    content_items.published_at,
    content_items.discovered_at,
    content_items.created_at,
    content_items.updated_at,
    content_sources.id,
    content_sources.name,
    content_sources.url,
    COALESCE(content_item_user_state.status, 'active'),
    content_item_user_state.snoozed_until,
    content_item_user_state.completed_at,
    content_items.content_type,
    content_items.duration_minutes
FROM content_items
JOIN content_sources
  ON content_sources.id = content_items.content_source_id
 AND content_sources.user_id = content_items.user_id
LEFT JOIN content_item_user_state
  ON content_item_user_state.content_item_id = content_items.id
 AND content_item_user_state.user_id = %s
WHERE content_items.user_id = %s
{conditions}
ORDER BY content_items.discovered_at DESC, content_items.created_at DESC, content_items.id DESC
LIMIT %s;
"""


class ContentSourceOwnershipError(ValueError):
    """Raised when a Content Source is not owned by the message user."""


class WriterBudgetExceeded(RuntimeError):
    """A Writer operation cannot be admitted within its remaining budget."""


@dataclass(frozen=True)
class NewContentItem:
    user_id: str
    content_source_id: UUID
    external_id: str
    title: str
    url: str
    summary: str | None
    published_at: datetime | None
    discovered_at: datetime
    content_type: str = "article"
    duration_minutes: int | None = None


class ContentItemRepository:
    def __init__(self):
        self._batch_active = False
        self._connection = None
        self._connection_attempts = 0
        self.remaining_time = None
        self.failure_stage = "unknown"

    def _require_time(self, milliseconds):
        if self.remaining_time is not None:
            try:
                remaining = self.remaining_time()
                if isinstance(remaining, bool) or not isinstance(remaining, (int, float)) or not remaining >= milliseconds:
                    raise WriterBudgetExceeded()
            except Exception as error:
                self.failure_stage = "budget"
                raise WriterBudgetExceeded() from error

    @contextmanager
    def batch(self):
        """Reuse one connection, with at most one replacement, and close before return."""
        if self._batch_active:
            raise RuntimeError("Nested Content Item batches are not supported")
        self._batch_active = True
        self._connection_attempts = 0
        try:
            yield self
        finally:
            self._close_batch_connection()
            self._batch_active = False

    def _close_batch_connection(self):
        connection, self._connection = self._connection, None
        if connection is not None:
            try:
                connection.close()
            except Exception:
                logging.getLogger(__name__).warning("Writer connection close failed")

    def _write_connection(self):
        if not self._batch_active:
            return connect()
        if self._connection is not None and self._connection.closed:
            self._close_batch_connection()
        if self._connection is None:
            if self._connection_attempts >= 2:
                raise RuntimeError("Writer batch connection budget exhausted")
            self._require_time(35000)
            self._connection_attempts += 1
            self.failure_stage = "connect"
            self._connection = connect(connect_timeout=20, statement_timeout_ms=5000,
                                       before_connect=lambda: self._require_time(35000))
        self._require_time(10000)
        return self._connection

    def create(self, item: NewContentItem) -> bool:
        """Persist an item and return whether this delivery created a row."""
        now = datetime.now(timezone.utc)
        connection = self._write_connection()

        try:
            self.failure_stage = "statement"
            with connection.cursor() as cursor:
                cursor.execute(
                    INSERT_CONTENT_ITEM_SQL,
                    (
                        item.content_source_id,
                        item.user_id,
                        uuid4(),
                        item.user_id,
                        item.external_id,
                        item.title,
                        item.url,
                        item.summary,
                        item.published_at,
                        item.discovered_at,
                        now,
                        now,
                        item.content_type,
                        item.duration_minutes,
                    ),
                )
                source_owned, inserted = cursor.fetchone()
            self.failure_stage = "commit"
            connection.commit()

            if not source_owned:
                raise ContentSourceOwnershipError(
                    "content_source_id does not belong to user_id"
                )

            return inserted
        except ContentSourceOwnershipError:
            raise
        except Exception as error:
            try:
                connection.rollback()
            except Exception:
                if self._batch_active:
                    self._close_batch_connection()
            sqlstate = getattr(error, "sqlstate", None)
            broken = isinstance(error, InterfaceError) or (
                isinstance(error, OperationalError) and (sqlstate is None or sqlstate.startswith("08"))
            )
            if self._batch_active and broken:
                self._close_batch_connection()
            raise
        finally:
            if not self._batch_active:
                connection.close()

    def list_for_user(self, user_id: str, *, limit=50, filter="all", position=None):
        """Return at most limit owned items and a position when a lookahead exists."""
        conditions = []
        params = [user_id, user_id]
        if filter == "snoozed":
            conditions.append("content_item_user_state.status = 'active' AND content_item_user_state.snoozed_until > NOW()")
        elif filter in {"completed", "archived"}:
            conditions.append("content_item_user_state.status = %s")
            params.append(filter)
        if position is not None:
            conditions.append("(content_items.discovered_at, content_items.created_at, content_items.id) < (%s, %s, %s)")
            params.extend(position)
        params.append(limit + 1)
        query = LIST_CONTENT_ITEMS_SQL.format(conditions="".join("AND " + clause + "\n" for clause in conditions))
        connection = connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, tuple(params))
                rows = cursor.fetchall()
            items = [_content_item_from_row(row) for row in rows[:limit]]
            next_position = None
            if len(rows) > limit:
                boundary = rows[limit - 1]
                next_position = (boundary[7], boundary[8], boundary[0])
            return items, next_position
        finally:
            connection.close()


def _content_item_from_row(row):
    (
        item_id,
        content_source_id,
        external_id,
        title,
        url,
        summary,
        published_at,
        discovered_at,
        created_at,
        updated_at,
        source_id,
        source_name,
        source_url,
        status,
        snoozed_until,
        completed_at,
        content_type,
        duration_minutes,
    ) = row

    return {
        "id": _uuid_value(item_id),
        "content_source_id": _uuid_value(content_source_id),
        "external_id": external_id,
        "content_type": content_type,
        "duration_minutes": duration_minutes,
        "title": title,
        "url": url,
        "summary": summary,
        "published_at": _datetime_value(published_at),
        "discovered_at": _datetime_value(discovered_at),
        "created_at": _datetime_value(created_at),
        "updated_at": _datetime_value(updated_at),
        "content_source": {
            "id": _uuid_value(source_id),
            "name": source_name,
            "url": source_url,
        },
        "status": status,
        "snoozed_until": _datetime_value(snoozed_until),
        "completed_at": _datetime_value(completed_at),
    }


def _uuid_value(value):
    return str(value) if isinstance(value, UUID) else value


def _datetime_value(value):
    return value.isoformat() if isinstance(value, datetime) else value
