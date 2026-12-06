"""DuckDB schema management, idempotent upserts, and revision tracking."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterable

import duckdb

from .config import SeriesDefinition


@dataclass(frozen=True)
class ObservationRecord:
    """Normalized observation ready for storage in DuckDB."""

    series_id: str
    source: str
    frequency: str
    observation_date: date
    release_date: date
    value: float | None
    unit: str
    seasonal_adjustment: str
    retrieved_at: datetime
    revision_status: str = "preliminary"
    raw_payload_path: str = ""


def connect_db(db_path: Path) -> duckdb.DuckDBPyConnection:
    """Open a DuckDB connection, creating parent directories if needed."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(db_path))


def init_schema(conn: duckdb.DuckDBPyConnection) -> None:
    """Create core tables if they do not already exist."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS series_metadata (
            series_id VARCHAR PRIMARY KEY,
            title VARCHAR NOT NULL,
            source VARCHAR NOT NULL,
            frequency VARCHAR NOT NULL,
            unit VARCHAR NOT NULL,
            seasonal_adjustment VARCHAR NOT NULL,
            human_question VARCHAR NOT NULL,
            plain_description VARCHAR NOT NULL,
            known_limitations VARCHAR NOT NULL,
            source_url VARCHAR NOT NULL,
            updated_at TIMESTAMP NOT NULL
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS raw_observations (
            series_id VARCHAR NOT NULL,
            source VARCHAR NOT NULL,
            frequency VARCHAR NOT NULL,
            observation_date DATE NOT NULL,
            release_date DATE NOT NULL,
            value DOUBLE,
            unit VARCHAR NOT NULL,
            seasonal_adjustment VARCHAR NOT NULL,
            retrieved_at TIMESTAMP NOT NULL,
            revision_status VARCHAR NOT NULL,
            raw_payload_path VARCHAR NOT NULL,
            PRIMARY KEY (series_id, observation_date, release_date, revision_status)
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS clean_series (
            series_id VARCHAR NOT NULL,
            source VARCHAR NOT NULL,
            frequency VARCHAR NOT NULL,
            observation_date DATE NOT NULL,
            release_date DATE NOT NULL,
            value DOUBLE,
            unit VARCHAR NOT NULL,
            seasonal_adjustment VARCHAR NOT NULL,
            retrieved_at TIMESTAMP NOT NULL,
            revision_status VARCHAR NOT NULL,
            revision_number INTEGER NOT NULL,
            is_latest BOOLEAN NOT NULL,
            PRIMARY KEY (series_id, observation_date, revision_number)
        )
        """
    )


def upsert_series_metadata(
    conn: duckdb.DuckDBPyConnection, definitions: Iterable[SeriesDefinition]
) -> int:
    """Idempotently insert or update series metadata records."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    count = 0
    for item in definitions:
        conn.execute(
            """
            INSERT INTO series_metadata (
                series_id, title, source, frequency, unit, seasonal_adjustment,
                human_question, plain_description, known_limitations, source_url, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (series_id) DO UPDATE SET
                title = EXCLUDED.title,
                source = EXCLUDED.source,
                frequency = EXCLUDED.frequency,
                unit = EXCLUDED.unit,
                seasonal_adjustment = EXCLUDED.seasonal_adjustment,
                human_question = EXCLUDED.human_question,
                plain_description = EXCLUDED.plain_description,
                known_limitations = EXCLUDED.known_limitations,
                source_url = EXCLUDED.source_url,
                updated_at = EXCLUDED.updated_at
            """,
            [
                item.series_id,
                item.title,
                item.source,
                item.frequency,
                item.unit,
                item.seasonal_adjustment,
                item.human_question,
                item.plain_description,
                item.known_limitations,
                item.source_url,
                now,
            ],
        )
        count += 1
    return count


def upsert_observations(
    conn: duckdb.DuckDBPyConnection, records: Iterable[ObservationRecord]
) -> dict[str, int]:
    """Archive raw observations and append revision-tracked clean observations.

    Returns counts of inserted, revised, and unchanged clean observations.
    """
    stats = {"inserted": 0, "revised": 0, "unchanged": 0}

    for rec in records:
        retrieved_naive = (
            rec.retrieved_at.astimezone(timezone.utc).replace(tzinfo=None)
            if rec.retrieved_at.tzinfo is not None
            else rec.retrieved_at
        )

        # 1. Idempotently archive raw observation
        conn.execute(
            """
            INSERT INTO raw_observations (
                series_id, source, frequency, observation_date, release_date,
                value, unit, seasonal_adjustment, retrieved_at, revision_status,
                raw_payload_path
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (series_id, observation_date, release_date, revision_status) DO NOTHING
            """,
            [
                rec.series_id,
                rec.source,
                rec.frequency,
                rec.observation_date,
                rec.release_date,
                rec.value,
                rec.unit,
                rec.seasonal_adjustment,
                retrieved_naive,
                rec.revision_status,
                rec.raw_payload_path,
            ],
        )

        # 2. Check latest clean observation for revision tracking
        existing = conn.execute(
            """
            SELECT revision_number, value, release_date, revision_status
            FROM clean_series
            WHERE series_id = ? AND observation_date = ? AND is_latest = TRUE
            ORDER BY revision_number DESC
            LIMIT 1
            """,
            [rec.series_id, rec.observation_date],
        ).fetchone()

        if existing is None:
            conn.execute(
                """
                INSERT INTO clean_series (
                    series_id, source, frequency, observation_date, release_date,
                    value, unit, seasonal_adjustment, retrieved_at, revision_status,
                    revision_number, is_latest
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, TRUE)
                """,
                [
                    rec.series_id,
                    rec.source,
                    rec.frequency,
                    rec.observation_date,
                    rec.release_date,
                    rec.value,
                    rec.unit,
                    rec.seasonal_adjustment,
                    retrieved_naive,
                    rec.revision_status,
                ],
            )
            stats["inserted"] += 1
            continue

        prev_rev_num, prev_value, prev_release_date, prev_status = existing
        if prev_value is None and rec.value is None:
            value_changed = False
        elif prev_value is None or rec.value is None:
            value_changed = True
        else:
            value_changed = abs(float(prev_value) - float(rec.value)) > 1e-9

        if value_changed:
            conn.execute(
                """
                UPDATE clean_series
                SET is_latest = FALSE
                WHERE series_id = ? AND observation_date = ? AND is_latest = TRUE
                """,
                [rec.series_id, rec.observation_date],
            )
            new_status = (
                rec.revision_status
                if rec.revision_status in ("revised", "final")
                else "revised"
            )
            conn.execute(
                """
                INSERT INTO clean_series (
                    series_id, source, frequency, observation_date, release_date,
                    value, unit, seasonal_adjustment, retrieved_at, revision_status,
                    revision_number, is_latest
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, TRUE)
                """,
                [
                    rec.series_id,
                    rec.source,
                    rec.frequency,
                    rec.observation_date,
                    rec.release_date,
                    rec.value,
                    rec.unit,
                    rec.seasonal_adjustment,
                    retrieved_naive,
                    new_status,
                    int(prev_rev_num) + 1,
                ],
            )
            stats["revised"] += 1
        elif prev_status != rec.revision_status or prev_release_date != rec.release_date:
            # Value unchanged, but agency status or release date updated
            conn.execute(
                """
                UPDATE clean_series
                SET revision_status = ?, release_date = ?, retrieved_at = ?
                WHERE series_id = ? AND observation_date = ? AND revision_number = ?
                """,
                [
                    rec.revision_status,
                    rec.release_date,
                    retrieved_naive,
                    rec.series_id,
                    rec.observation_date,
                    prev_rev_num,
                ],
            )
            stats["unchanged"] += 1
        else:
            stats["unchanged"] += 1

    return stats
