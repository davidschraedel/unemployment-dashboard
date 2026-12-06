"""BLS Public Data API v2 client with raw response archiving."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Sequence

import httpx

from .config import BLS_API_KEY, BLS_API_URL, RAW_DIR, REPO_ROOT, SeriesDefinition
from .db import ObservationRecord


def fetch_bls_series(
    series_defs: Sequence[SeriesDefinition],
    start_year: int,
    end_year: int,
    api_key: str | None = BLS_API_KEY,
    raw_dir: Path = RAW_DIR,
    timeout: float = 30.0,
) -> tuple[dict, Path]:
    """Fetch series from BLS API v2 and archive the raw JSON response."""
    payload: dict[str, object] = {
        "seriesid": [s.series_id for s in series_defs],
        "startyear": str(start_year),
        "endyear": str(end_year),
    }
    if api_key:
        payload["registrationkey"] = api_key

    with httpx.Client(timeout=timeout) as client:
        response = client.post(BLS_API_URL, json=payload)
        response.raise_for_status()
        data = response.json()

    if data.get("status") != "REQUEST_SUCCEEDED":
        messages = data.get("message", [])
        raise RuntimeError(f"BLS API request failed: {data.get('status')} — {messages}")

    retrieved_at = datetime.now(timezone.utc)
    bls_raw_dir = raw_dir / "bls"
    bls_raw_dir.mkdir(parents=True, exist_ok=True)
    archive_name = f"bls_{retrieved_at.strftime('%Y%m%dT%H%M%SZ')}.json"
    archive_path = bls_raw_dir / archive_name
    archive_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    return data, archive_path


def parse_bls_response(
    raw_data: dict,
    series_defs: Sequence[SeriesDefinition],
    archive_path: Path,
    retrieved_at: datetime | None = None,
) -> list[ObservationRecord]:
    """Parse a raw BLS API v2 JSON response into normalized ObservationRecords."""
    if retrieved_at is None:
        retrieved_at = datetime.now(timezone.utc)

    defs_by_id = {s.series_id: s for s in series_defs}
    try:
        rel_archive = str(archive_path.relative_to(REPO_ROOT))
    except ValueError:
        rel_archive = str(archive_path)

    records: list[ObservationRecord] = []
    series_list = raw_data.get("Results", {}).get("series", [])

    for series_obj in series_list:
        series_id = series_obj.get("seriesID")
        if series_id not in defs_by_id:
            continue
        meta = defs_by_id[series_id]

        for obs in series_obj.get("data", []):
            period = str(obs.get("period", ""))
            # Only ingest monthly observations M01..M12 (skip M13 annual averages)
            if not (period.startswith("M") and len(period) == 3 and period != "M13"):
                continue

            month = int(period[1:])
            year = int(obs["year"])
            obs_date = date(year, month, 1)
            raw_val = str(obs.get("value", "")).strip()

            footnote_codes = {
                fn.get("code", "")
                for fn in obs.get("footnotes", [])
                if isinstance(fn, dict)
            }

            if raw_val in ("", "-", "N/A", "NA"):
                value: float | None = None
                revision_status = "unavailable"
            else:
                value = float(raw_val)
                revision_status = "preliminary" if "P" in footnote_codes else "final"

            records.append(
                ObservationRecord(
                    series_id=series_id,
                    source=meta.source,
                    frequency=meta.frequency,
                    observation_date=obs_date,
                    release_date=retrieved_at.date(),
                    value=value,
                    unit=meta.unit,
                    seasonal_adjustment=meta.seasonal_adjustment,
                    retrieved_at=retrieved_at,
                    revision_status=revision_status,
                    raw_payload_path=rel_archive,
                )
            )

    return records
