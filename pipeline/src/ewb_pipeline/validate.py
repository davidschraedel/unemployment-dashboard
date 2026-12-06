"""Data quality and honesty validation checks for DuckDB clean_series."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

import duckdb


@dataclass(frozen=True)
class ValidationErrorDetail:
    """Represents a single validation failure."""

    check: str
    series_id: str
    message: str


def _next_expected_date(current: date, frequency: str) -> date | None:
    """Return the next expected observation_date for a given native frequency."""
    if frequency == "monthly":
        if current.month == 12:
            return date(current.year + 1, 1, 1)
        return date(current.year, current.month + 1, 1)
    if frequency == "quarterly":
        month = current.month + 3
        if month > 12:
            return date(current.year + 1, month - 12, 1)
        return date(current.year, month, 1)
    if frequency == "annual":
        return date(current.year + 1, current.month, 1)
    return None


def validate_database(conn: duckdb.DuckDBPyConnection) -> list[ValidationErrorDetail]:
    """Run all baseline validation checks against DuckDB tables.

    Returns a list of ValidationErrorDetail; an empty list means all checks passed.
    """
    errors: list[ValidationErrorDetail] = []

    metadata_rows = conn.execute(
        """
        SELECT series_id, frequency, unit, seasonal_adjustment
        FROM series_metadata
        ORDER BY series_id
        """
    ).fetchall()

    if not metadata_rows:
        errors.append(
            ValidationErrorDetail(
                check="metadata_present",
                series_id="*",
                message="series_metadata table is empty.",
            )
        )
        return errors

    # 1. Duplicate latest observation_date check
    dup_rows = conn.execute(
        """
        SELECT series_id, observation_date, COUNT(*) AS cnt
        FROM clean_series
        WHERE is_latest = TRUE
        GROUP BY series_id, observation_date
        HAVING COUNT(*) > 1
        """
    ).fetchall()
    for series_id, obs_date, cnt in dup_rows:
        errors.append(
            ValidationErrorDetail(
                check="duplicate_dates",
                series_id=series_id,
                message=f"Duplicate latest observation for {obs_date} (count={cnt}).",
            )
        )

    # 2. observation_date vs. release_date check
    bad_dates = conn.execute(
        """
        SELECT series_id, observation_date, release_date
        FROM clean_series
        WHERE release_date < observation_date
        """
    ).fetchall()
    for series_id, obs_date, rel_date in bad_dates:
        errors.append(
            ValidationErrorDetail(
                check="observation_vs_release_date",
                series_id=series_id,
                message=(
                    f"release_date ({rel_date}) is earlier than "
                    f"observation_date ({obs_date})."
                ),
            )
        )

    # 3. Unit and seasonal adjustment consistency against series_metadata
    mismatches = conn.execute(
        """
        SELECT c.series_id, c.unit, m.unit, c.seasonal_adjustment, m.seasonal_adjustment
        FROM clean_series c
        JOIN series_metadata m ON c.series_id = m.series_id
        WHERE c.unit <> m.unit OR c.seasonal_adjustment <> m.seasonal_adjustment
        """
    ).fetchall()
    for series_id, c_unit, m_unit, c_sa, m_sa in mismatches:
        errors.append(
            ValidationErrorDetail(
                check="unit_sa_consistency",
                series_id=series_id,
                message=(
                    f"Inconsistent metadata: clean_series has ({c_unit}, {c_sa}), "
                    f"expected ({m_unit}, {m_sa})."
                ),
            )
        )

    # 4. Per-series checks: non-empty, value sanity, and missing periods
    for series_id, frequency, unit, _sa in metadata_rows:
        obs_rows = conn.execute(
            """
            SELECT observation_date, value, revision_status
            FROM clean_series
            WHERE series_id = ? AND is_latest = TRUE
            ORDER BY observation_date ASC
            """,
            [series_id],
        ).fetchall()

        if not obs_rows:
            errors.append(
                ValidationErrorDetail(
                    check="non_empty_series",
                    series_id=series_id,
                    message="Series has no latest observations in clean_series.",
                )
            )
            continue

        prev_date: date | None = None
        for obs_date, val, rev_status in obs_rows:
            if val is None:
                if rev_status != "unavailable":
                    errors.append(
                        ValidationErrorDetail(
                            check="value_finite",
                            series_id=series_id,
                            message=f"NULL value with status '{rev_status}' on {obs_date}.",
                        )
                    )
            elif not math.isfinite(float(val)):
                errors.append(
                    ValidationErrorDetail(
                        check="value_finite",
                        series_id=series_id,
                        message=f"Non-finite value ({val}) on {obs_date}.",
                    )
                )
            elif unit == "percent" and not (0.0 <= float(val) <= 100.0):
                errors.append(
                    ValidationErrorDetail(
                        check="percent_bounds",
                        series_id=series_id,
                        message=f"Percent value {val} out of [0, 100] bounds on {obs_date}.",
                    )
                )

            if prev_date is not None:
                expected = _next_expected_date(prev_date, frequency)
                if expected is not None and obs_date != expected:
                    errors.append(
                        ValidationErrorDetail(
                            check="missing_periods",
                            series_id=series_id,
                            message=(
                                f"Gap detected after {prev_date}: expected {expected}, "
                                f"got {obs_date}."
                            ),
                        )
                    )
            prev_date = obs_date

    return errors


def assert_valid_database(conn: duckdb.DuckDBPyConnection) -> None:
    """Raise ValueError if any database validation check fails."""
    errors = validate_database(conn)
    if errors:
        formatted = "\n".join(
            f"- [{e.check}] {e.series_id}: {e.message}" for e in errors
        )
        raise ValueError(f"Database validation failed with {len(errors)} error(s):\n{formatted}")
