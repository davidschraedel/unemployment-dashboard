"""Baseline validation tests for missing periods, duplicates, unit/SA, and dates."""

from __future__ import annotations

from datetime import date, datetime, timezone

import duckdb
import pytest

from ewb_pipeline.config import PHASE1_SERIES
from ewb_pipeline.db import (
    ObservationRecord,
    init_schema,
    upsert_observations,
    upsert_series_metadata,
)
from ewb_pipeline.validate import assert_valid_database, validate_database


def _obs(
    series_id: str,
    obs_date: date,
    value: float = 4.1,
    release_date: date | None = None,
    unit: str = "percent",
    sa: str = "SA",
) -> ObservationRecord:
    return ObservationRecord(
        series_id=series_id,
        source="BLS",
        frequency="monthly",
        observation_date=obs_date,
        release_date=release_date or date(obs_date.year, obs_date.month, 28),
        value=value,
        unit=unit,
        seasonal_adjustment=sa,
        retrieved_at=datetime(2026, 12, 6, 0, 0, tzinfo=timezone.utc),
        revision_status="final",
        raw_payload_path="data/raw/bls/test.json",
    )


def _seeded_conn() -> duckdb.DuckDBPyConnection:
    conn = duckdb.connect(":memory:")
    init_schema(conn)
    upsert_series_metadata(conn, PHASE1_SERIES)
    upsert_observations(
        conn,
        [
            _obs("LNS14000000", date(2026, 9, 1), 4.1),
            _obs("LNS14000000", date(2026, 10, 1), 4.2),
            _obs("LNS13327709", date(2026, 9, 1), 7.7),
            _obs("LNS13327709", date(2026, 10, 1), 7.8),
        ],
    )
    return conn


def test_valid_database_passes() -> None:
    conn = _seeded_conn()
    assert validate_database(conn) == []
    assert_valid_database(conn)
    conn.close()


def test_missing_period_fails() -> None:
    conn = _seeded_conn()
    # Skip November and insert December
    upsert_observations(conn, [_obs("LNS14000000", date(2026, 12, 1), 4.3)])
    errors = validate_database(conn)
    assert any(e.check == "missing_periods" and e.series_id == "LNS14000000" for e in errors)
    with pytest.raises(ValueError, match="missing_periods"):
        assert_valid_database(conn)
    conn.close()


def test_duplicate_latest_dates_fail() -> None:
    conn = _seeded_conn()
    conn.execute(
        """
        INSERT INTO clean_series VALUES (
            'LNS14000000', 'BLS', 'monthly', DATE '2026-10-01', DATE '2026-11-06',
            4.5, 'percent', 'SA', TIMESTAMP '2026-12-06 00:00:00', 'revised', 2, TRUE
        )
        """
    )
    errors = validate_database(conn)
    assert any(e.check == "duplicate_dates" and e.series_id == "LNS14000000" for e in errors)
    conn.close()


def test_unit_and_sa_consistency_fails() -> None:
    conn = _seeded_conn()
    upsert_observations(
        conn,
        [_obs("LNS14000000", date(2026, 11, 1), 4.3, unit="people", sa="NSA")],
    )
    errors = validate_database(conn)
    assert any(e.check == "unit_sa_consistency" and e.series_id == "LNS14000000" for e in errors)
    conn.close()


def test_release_before_observation_date_fails() -> None:
    conn = _seeded_conn()
    upsert_observations(
        conn,
        [
            _obs(
                "LNS14000000",
                date(2026, 11, 1),
                4.3,
                release_date=date(2026, 10, 15),
            )
        ],
    )
    errors = validate_database(conn)
    assert any(
        e.check == "observation_vs_release_date" and e.series_id == "LNS14000000"
        for e in errors
    )
    conn.close()
