"""Pipeline configuration and Phase 1 series metadata definitions."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Resolve repository root: pipeline/src/ewb_pipeline/config.py -> repo root
PACKAGE_DIR = Path(__file__).resolve().parent
PIPELINE_DIR = PACKAGE_DIR.parent.parent
REPO_ROOT = PIPELINE_DIR.parent

load_dotenv(REPO_ROOT / ".env")

DATA_DIR = REPO_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
EXPORTS_DIR = DATA_DIR / "exports"
DB_PATH = DATA_DIR / "well_being.duckdb"
WEB_DATA_PATH = REPO_ROOT / "web" / "src" / "data" / "dashboard.json"

BLS_API_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
BLS_API_KEY = os.getenv("BLS_API_KEY", "").strip() or None
FRED_API_KEY = os.getenv("FRED_API_KEY", "").strip() or None


@dataclass(frozen=True)
class SeriesDefinition:
    """Metadata and ingestion settings for a tracked economic series."""

    series_id: str
    title: str
    source: str
    frequency: str
    unit: str
    seasonal_adjustment: str
    human_question: str
    plain_description: str
    known_limitations: str
    source_url: str


PHASE1_SERIES: tuple[SeriesDefinition, ...] = (
    SeriesDefinition(
        series_id="LNS14000000",
        title="Official Unemployment Rate (U-3)",
        source="BLS",
        frequency="monthly",
        unit="percent",
        seasonal_adjustment="SA",
        human_question="Can people who want work find it?",
        plain_description=(
            "The percentage of people in the official labor force who do not have a job, "
            "are currently available to work, and actively looked for work in the past 4 weeks."
        ),
        known_limitations=(
            "Excludes people who want a job but stopped actively searching (discouraged or "
            "marginally attached workers), people stuck in part-time jobs who want full-time "
            "work, and unsheltered people not captured in household address surveys."
        ),
        source_url="https://data.bls.gov/timeseries/LNS14000000",
    ),
    SeriesDefinition(
        series_id="LNS13327709",
        title="Broad Labor Underutilization Rate (U-6)",
        source="BLS",
        frequency="monthly",
        unit="percent",
        seasonal_adjustment="SA",
        human_question="Can people who want work find it?",
        plain_description=(
            "A broader measure that includes everyone in U-3, plus people who want work and "
            "looked in the past year (marginally attached), plus people working part-time "
            "because they cannot find full-time work."
        ),
        known_limitations=(
            "Still excludes people who want a job but are not immediately available or did not "
            "search in the past 12 months, does not measure whether wages cover basic living "
            "costs, and omits unsheltered populations outside CPS household sampling."
        ),
        source_url="https://data.bls.gov/timeseries/LNS13327709",
    ),
)
