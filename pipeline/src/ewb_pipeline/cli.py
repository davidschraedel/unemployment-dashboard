"""Command-line entrypoint for the Economic Well-Being Dashboard pipeline."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone

from .bls_client import fetch_bls_series, parse_bls_response
from .config import DB_PATH, PHASE1_SERIES
from .db import (
    connect_db,
    init_schema,
    upsert_observations,
    upsert_series_metadata,
)
from .export import export_dashboard_json
from .validate import assert_valid_database


def run_pipeline(start_year: int | None = None, end_year: int | None = None) -> None:
    """Execute full Phase 1 pipeline: ingest -> store -> validate -> export."""
    current_year = datetime.now(timezone.utc).year
    end_yr = end_year or current_year
    # Default 8-year window fits within BLS v2 unauthenticated 10-year limit
    start_yr = start_year or (end_yr - 7)

    raw_data, archive_path = fetch_bls_series(
        PHASE1_SERIES,
        start_year=start_yr,
        end_year=end_yr,
    )
    records = parse_bls_response(raw_data, PHASE1_SERIES, archive_path)

    conn = connect_db(DB_PATH)
    try:
        init_schema(conn)
        upsert_series_metadata(conn, PHASE1_SERIES)
        stats = upsert_observations(conn, records)
        assert_valid_database(conn)
        bundle = export_dashboard_json(conn)
    finally:
        conn.close()

    print(
        f"Pipeline succeeded: {len(records)} observations parsed "
        f"(inserted={stats['inserted']}, revised={stats['revised']}, "
        f"unchanged={stats['unchanged']}); exported {len(bundle['series'])} series."
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the Economic Well-Being Dashboard data pipeline."
    )
    parser.add_argument("--start-year", type=int, default=None)
    parser.add_argument("--end-year", type=int, default=None)
    args = parser.parse_args()
    run_pipeline(start_year=args.start_year, end_year=args.end_year)


if __name__ == "__main__":
    main()
