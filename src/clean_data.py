"""
clean_data.py

Reshapes raw IndicatorFetchResult objects (see load_data.py) into a tidy
long-format pandas DataFrame, and flags gaps explicitly rather than
dropping or interpolating them. Silent gaps are the hardest bugs to
catch downstream, so they're surfaced here instead.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from load_data import IndicatorFetchResult

COLUMNS = [
    "country_iso3",
    "country_name",
    "indicator_code",
    "year",
    "value",
    "retrieved_at",
    "is_missing",
]


def to_tidy_frame(fetch_results: list[IndicatorFetchResult]) -> pd.DataFrame:
    """
    Converts a list of IndicatorFetchResult into one tidy DataFrame,
    one row per (country, indicator, year).
    """
    now = datetime.now(timezone.utc).isoformat()
    rows = []

    for result in fetch_results:
        if not result.records:
            # Explicit missing-data row rather than silent omission (FR-05).
            rows.append(
                {
                    "country_iso3": result.country_iso3,
                    "country_name": None,
                    "indicator_code": result.indicator_code,
                    "year": None,
                    "value": None,
                    "retrieved_at": now,
                    "is_missing": True,
                }
            )
            continue

        for record in result.records:
            value = record.get("value")
            rows.append(
                {
                    "country_iso3": result.country_iso3,
                    "country_name": record.get("country", {}).get("value"),
                    "indicator_code": result.indicator_code,
                    "year": _safe_int(record.get("date")),
                    "value": value,
                    "retrieved_at": now,
                    "is_missing": value is None,
                }
            )

    frame = pd.DataFrame(rows, columns=COLUMNS)
    return frame


def _safe_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def latest_non_missing(frame: pd.DataFrame) -> pd.DataFrame:
    """
    Returns one row per (country, indicator): the most recent year with
    a non-null value. Countries/indicators with no non-null value at all
    are still included, so a missing data point remains visible rather
    than disappearing from the report.
    """
    valid = frame[~frame["is_missing"]]
    if valid.empty:
        return frame.copy()

    idx = valid.groupby(["country_iso3", "indicator_code"])["year"].idxmax()
    latest = valid.loc[idx].reset_index(drop=True)

    # Re-attach any country/indicator combos that had zero valid rows.
    all_pairs = frame[["country_iso3", "indicator_code"]].drop_duplicates()
    have_data = latest[["country_iso3", "indicator_code"]]
    missing_pairs = all_pairs.merge(
        have_data, on=["country_iso3", "indicator_code"], how="left", indicator=True
    )
    missing_pairs = missing_pairs[missing_pairs["_merge"] == "left_only"].drop(
        columns="_merge"
    )
    if not missing_pairs.empty:
        missing_pairs["year"] = None
        missing_pairs["value"] = None
        missing_pairs["is_missing"] = True
        missing_pairs["country_name"] = None
        missing_pairs["retrieved_at"] = latest["retrieved_at"].iloc[0] if not latest.empty else None
        latest = pd.concat([latest, missing_pairs[COLUMNS]], ignore_index=True)

    return latest
