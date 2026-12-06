"""Tests for DuckDB schema, idempotent upsert, and revision tracking."""

from __future__ import annotations

from datetime import date, datetime, timezone

import duckdb

from ewb_pipeline.config import PHASE1_SERIES
from ewb_pipeline.db import (
    ObservationRecord,
    init_schema,
    upsert_observations,
    upsert_series_metadata,
)
from ewb_pipeline.export import export_dashboard_json


def _make_obs(
    series_id: str = "LNS14000000",
    obs_date: date = date(2026, 10, 1),
    release_date: date = date(2026, 11, 6),
    value: float = 4.1,
    revision_status: str = "preliminary",
) -> ObservationRecord:
    return ObservationRecord(
        series_id=series_id,
        source="BLS",
        frequency="monthly",
        observation_date=obs_date,
        release_date=release_date,
        value=value,
        unit="percent",
        seasonal_adjustment="SA",
        retrieved_at=datetime(2026, 11, 6, 14, 0, tzinfo=timezone.utc),
        revision_status=revision_status,
        raw_payload_path="data/raw/bls/sample.json",
    )


def test_idempotent_upsert_and_revision_tracking() -> None:
    conn = duckdb.connect(":memory:")
    init_schema(conn)
    upsert_series_metadata(conn, PHASE1_SERIES)

    obs1 = _make_obs(value=4.1, revision_status="preliminary")
    first_stats = upsert_observations(conn, [obs1])
    assert first_stats == {"inserted": 1, "revised": 0, "unchanged": 0}

    # Re-running identical observation must be a no-op
    second_stats = upsert_observations(conn, [obs1])
    assert second_stats == {"inserted": 0, "revised": 0, "unchanged": 1}

    # Agency revision changes value from 4.1 -> 4.2
    obs2 = _make_obs(
        value=4.2,
        release_date=date(2026, 12, 4),
        revision_status="revised",
    )
    third_stats = upsert_observations(conn, [obs2])
    assert third_stats == {"inserted": 0, "revised": 1, "unchanged": 0}

    rows = conn.execute(
        """
        SELECT revision_number, value, revision_status, is_latest
        FROM clean_series
        WHERE series_id = 'LNS14000000' AND observation_date = DATE '2026-10-01'
        ORDER BY revision_number ASC
        """
    ).fetchall()
    assert rows == [
        (1, 4.1, "preliminary", False),
        (2, 4.2, "revised", True),
    ]

    raw_count = conn.execute("SELECT COUNT(*) FROM raw_observations").fetchone()[0]
    assert raw_count == 2
    conn.close()


def test_export_preserves_series_id_and_retrieval_date(tmp_path) -> None:
    conn = duckdb.connect(":memory:")
    init_schema(conn)
    upsert_series_metadata(conn, PHASE1_SERIES)
    obs = _make_obs(value=4.1, revision_status="final")
    upsert_observations(conn, [obs])

    out_path = tmp_path / "dashboard.json"
    bundle = export_dashboard_json(conn, output_paths=(out_path,))
    conn.close()

    assert bundle["bls_retrieved_at"] == "2026-11-06T14:00:00+00:00"
    u3 = next(s for s in bundle["series"] if s["series_id"] == "LNS14000000")
    assert u3["last_retrieved_at"] == "2026-11-06T14:00:00+00:00"
    assert u3["latest"]["retrieved_at"] == "2026-11-06T14:00:00+00:00"
