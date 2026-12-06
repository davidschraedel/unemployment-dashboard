"""Export clean DuckDB series and metadata into static JSON for the Astro frontend."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from .config import EXPORTS_DIR, WEB_DATA_PATH


def export_dashboard_json(
    conn: duckdb.DuckDBPyConnection,
    output_paths: tuple[Path, ...] = (EXPORTS_DIR / "dashboard.json", WEB_DATA_PATH),
) -> dict:
    """Query DuckDB and write the static JSON bundle to all target paths."""
    meta_rows = conn.execute(
        """
        SELECT
            series_id,
            title,
            source,
            frequency,
            unit,
            seasonal_adjustment,
            human_question,
            plain_description,
            known_limitations,
            source_url
        FROM series_metadata
        ORDER BY series_id
        """
    ).fetchall()

    series_payload = []
    for (
        series_id,
        title,
        source,
        frequency,
        unit,
        seasonal_adjustment,
        human_question,
        plain_description,
        known_limitations,
        source_url,
    ) in meta_rows:
        obs_rows = conn.execute(
            """
            SELECT
                observation_date,
                release_date,
                value,
                revision_status,
                revision_number,
                retrieved_at
            FROM clean_series
            WHERE series_id = ? AND is_latest = TRUE
            ORDER BY observation_date ASC
            """,
            [series_id],
        ).fetchall()

        revision_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM clean_series
            WHERE series_id = ? AND revision_number > 1
            """,
            [series_id],
        ).fetchone()[0]

        observations = [
            {
                "observation_date": obs_date.isoformat(),
                "release_date": rel_date.isoformat(),
                "value": float(val) if val is not None else None,
                "revision_status": rev_status,
                "revision_number": int(rev_num),
                "retrieved_at": ret_at.replace(tzinfo=timezone.utc).isoformat(),
            }
            for obs_date, rel_date, val, rev_status, rev_num, ret_at in obs_rows
        ]

        non_null_obs = [o for o in observations if o["value"] is not None]
        latest = non_null_obs[-1] if non_null_obs else (observations[-1] if observations else None)
        last_retrieved_at = (
            max(ret_at for _, _, _, _, _, ret_at in obs_rows)
            .replace(tzinfo=timezone.utc)
            .isoformat()
            if obs_rows
            else None
        )

        series_payload.append(
            {
                "series_id": series_id,
                "title": title,
                "source": source,
                "frequency": frequency,
                "unit": unit,
                "seasonal_adjustment": seasonal_adjustment,
                "human_question": human_question,
                "plain_description": plain_description,
                "known_limitations": known_limitations,
                "source_url": source_url,
                "last_retrieved_at": last_retrieved_at,
                "latest": latest,
                "revision_count": int(revision_count),
                "observations": observations,
            }
        )

    bls_retrieved_row = conn.execute(
        """
        SELECT MAX(retrieved_at)
        FROM clean_series
        WHERE source = 'BLS'
        """
    ).fetchone()
    bls_retrieved_at = (
        bls_retrieved_row[0].replace(tzinfo=timezone.utc).isoformat()
        if bls_retrieved_row and bls_retrieved_row[0] is not None
        else None
    )

    bundle = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "bls_retrieved_at": bls_retrieved_at,
        "series": series_payload,
    }

    serialized = json.dumps(bundle, indent=2) + "\n"
    for path in output_paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(serialized, encoding="utf-8")

    return bundle
