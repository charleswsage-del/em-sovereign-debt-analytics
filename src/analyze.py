"""
analyze.py

Computes sovereign risk ratios, applies configurable thresholds, and
classifies multi-year trends (FR-02, FR-03).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

TREND_IMPROVING = "improving"
TREND_STABLE = "stable"
TREND_DETERIORATING = "deteriorating"
TREND_INSUFFICIENT = "insufficient_history"

MIN_YEARS_FOR_TREND = 3


def screen_watchlist(
    tidy_frame: pd.DataFrame,
    external_debt_gni_threshold: float,
    reserve_cover_min_months: float | None = None,
) -> pd.DataFrame:
    """
    Produces one row per country with the latest available ratios and a
    threshold breach flag. `tidy_frame` should already be reduced to the
    latest non-missing value per (country, indicator) — see
    clean_data.latest_non_missing.
    """
    # Fill missing country_name (happens when every indicator for a
    # country came back empty) so the country still surfaces in the
    # report instead of being dropped by pivot_table's NaN handling.
    working = tidy_frame.copy()
    working["country_name"] = working["country_name"].fillna(working["country_iso3"])

    # Pivot on country_iso3 alone. Pivoting on a (iso3, name) MultiIndex
    # with dropna=False produces every combination of the two levels
    # (a cartesian product), not just the observed pairs — pivoting on
    # iso3 alone and re-attaching country_name afterwards avoids that.
    pivot = working.pivot_table(
        index="country_iso3",
        columns="indicator_code",
        values="value",
        aggfunc="first",
        dropna=False,
    ).reset_index()

    name_lookup = working.groupby("country_iso3")["country_name"].first()
    pivot["country_name"] = pivot["country_iso3"].map(name_lookup)

    pivot["external_debt_pct_gni"] = pivot.get("DT.DOD.DECT.GN.ZS")
    pivot["reserves_usd"] = pivot.get("FI.RES.TOTL.CD")
    pivot["external_debt_usd"] = pivot.get("DT.DOD.DECT.CD")
    pivot["gdp_usd"] = pivot.get("NY.GDP.MKTP.CD")

    pivot["reserve_cover_of_ext_debt"] = np.where(
        (pivot["external_debt_usd"].notna()) & (pivot["external_debt_usd"] != 0),
        pivot["reserves_usd"] / pivot["external_debt_usd"],
        np.nan,
    )

    pivot["data_available"] = pivot["external_debt_pct_gni"].notna()

    pivot["debt_gni_breach"] = pivot["external_debt_pct_gni"] > external_debt_gni_threshold

    if reserve_cover_min_months is not None:
        pivot["reserve_cover_breach"] = (
            pivot["reserve_cover_of_ext_debt"].notna()
            & (pivot["reserve_cover_of_ext_debt"] < reserve_cover_min_months)
        )
    else:
        pivot["reserve_cover_breach"] = False

    pivot["any_breach"] = pivot["debt_gni_breach"].fillna(False) | pivot[
        "reserve_cover_breach"
    ].fillna(False)

    return pivot


def classify_trend(
    history_frame: pd.DataFrame,
    slope_threshold: float = 0.5,
) -> pd.DataFrame:
    """
    For each (country, indicator) with a full year-series, fits a simple
    linear slope over the trailing window and classifies it. Slope sign
    convention: for external-debt-style indicators, a *positive* slope
    (debt ratio rising) is deteriorating. This function returns the raw
    slope and a neutral improving/stable/deteriorating label based on
    magnitude; the caller decides which direction counts as "bad" for a
    given indicator (deferred to insights.py, which knows the semantics
    of each indicator, e.g. rising reserves is good, rising debt is bad).
    """
    results = []
    grouped = history_frame[~history_frame["is_missing"]].groupby(
        ["country_iso3", "indicator_code"]
    )

    for (country, indicator), group in grouped:
        group = group.sort_values("year")
        years = group["year"].to_numpy(dtype=float)
        values = group["value"].to_numpy(dtype=float)

        if len(years) < MIN_YEARS_FOR_TREND:
            results.append(
                {
                    "country_iso3": country,
                    "indicator_code": indicator,
                    "slope": None,
                    "years_observed": len(years),
                    "trend": TREND_INSUFFICIENT,
                }
            )
            continue

        slope, _intercept = np.polyfit(years, values, 1)
        normalised_slope = slope / (np.mean(np.abs(values)) + 1e-9) * 100  # % change per year

        if abs(normalised_slope) < slope_threshold:
            trend = TREND_STABLE
        elif normalised_slope > 0:
            trend = TREND_DETERIORATING  # caller reinterprets sign per indicator if needed
        else:
            trend = TREND_IMPROVING

        results.append(
            {
                "country_iso3": country,
                "indicator_code": indicator,
                "slope": round(float(normalised_slope), 3),
                "years_observed": len(years),
                "trend": trend,
            }
        )

    return pd.DataFrame(results)


def compounding_risk_countries(trend_frame: pd.DataFrame, min_deteriorating: int = 2) -> list[str]:
    """
    Returns countries where 2+ indicators are simultaneously classified
    as deteriorating — surfaced separately from a single-metric breach
    per US-02's acceptance criteria.
    """
    deteriorating = trend_frame[trend_frame["trend"] == TREND_DETERIORATING]
    counts = deteriorating.groupby("country_iso3").size()
    return counts[counts >= min_deteriorating].index.tolist()
