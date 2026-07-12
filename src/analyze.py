"""
analyze.py

Ratios, threshold flags, and trend classification (FR-02, FR-03).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

TREND_IMPROVING = "improving"
TREND_STABLE = "stable"
TREND_DETERIORATING = "deteriorating"
TREND_INSUFFICIENT = "insufficient_history"
TREND_UNCLASSIFIED = "direction_unclassified"

MIN_YEARS_FOR_TREND = 3

# Whether a rising value is good or bad news, per indicator. Anything not
# listed here gets a direction/magnitude label only (rising/falling/stable),
# never "improving"/"deteriorating". Guessing wrong here is worse than
# saying nothing.
INDICATOR_RISK_DIRECTION = {
    "DT.DOD.DECT.GN.ZS": "higher_is_worse",  # external debt, % of GNI
    "DT.DOD.DECT.CD": "higher_is_worse",      # external debt stock, USD
    "FI.RES.TOTL.CD": "higher_is_better",     # reserves, USD
    "NY.GDP.MKTP.CD": "higher_is_better",     # GDP, USD
}


def screen_watchlist(
    tidy_frame: pd.DataFrame,
    external_debt_gni_threshold: float,
    reserve_cover_min_ratio: float | None = None,
) -> pd.DataFrame:
    """
    One row per country: latest ratios + threshold breach flag.
    `tidy_frame` should already be reduced to the latest non-missing
    value per (country, indicator); see clean_data.latest_non_missing.
    """
    working = tidy_frame.copy()
    # Country came back with no data at all -> country_name is null.
    # Fall back to the ISO3 code so the row still shows up in the report.
    working["country_name"] = working["country_name"].fillna(working["country_iso3"])

    # Pivot on iso3 alone, not (iso3, name): pivoting a 2-level index with
    # dropna=False returns every combination of both levels, not just the
    # observed pairs. Re-attach the name afterwards instead.
    pivot = working.pivot_table(
        index="country_iso3", columns="indicator_code", values="value",
        aggfunc="first", dropna=False,
    ).reset_index()
    pivot["country_name"] = pivot["country_iso3"].map(
        working.groupby("country_iso3")["country_name"].first()
    )

    pivot["external_debt_pct_gni"] = pivot.get("DT.DOD.DECT.GN.ZS")
    pivot["reserves_usd"] = pivot.get("FI.RES.TOTL.CD")
    pivot["external_debt_usd"] = pivot.get("DT.DOD.DECT.CD")
    pivot["gdp_usd"] = pivot.get("NY.GDP.MKTP.CD")

    # NOTE: reserves / total external debt stock, not reserves / short-term
    # external debt. Not the Greenspan-Guidotti ratio, see
    # docs/07_known_limitations.md. A coverage signal, not a rollover-risk one.
    pivot["reserve_cover_of_ext_debt"] = np.where(
        (pivot["external_debt_usd"].notna()) & (pivot["external_debt_usd"] != 0),
        pivot["reserves_usd"] / pivot["external_debt_usd"],
        np.nan,
    )

    pivot["data_available"] = pivot["external_debt_pct_gni"].notna()
    pivot["debt_gni_breach"] = pivot["external_debt_pct_gni"] > external_debt_gni_threshold

    if reserve_cover_min_ratio is not None:
        pivot["reserve_cover_breach"] = (
            pivot["reserve_cover_of_ext_debt"].notna()
            & (pivot["reserve_cover_of_ext_debt"] < reserve_cover_min_ratio)
        )
    else:
        pivot["reserve_cover_breach"] = False

    pivot["any_breach"] = (
        pivot["debt_gni_breach"].fillna(False) | pivot["reserve_cover_breach"].fillna(False)
    )
    return pivot


def classify_trend(history_frame: pd.DataFrame, slope_threshold: float = 0.5) -> pd.DataFrame:
    """
    Per (country, indicator): linear slope over the trailing window,
    normalised to %/year. Direction is mapped to a risk label via
    INDICATOR_RISK_DIRECTION. An indicator not in that map gets a
    plain rising/falling/stable label, never a risk judgement.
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
            results.append(_row(country, indicator, None, len(years), TREND_INSUFFICIENT))
            continue

        slope, _ = np.polyfit(years, values, 1)
        normalised_slope = slope / (np.mean(np.abs(values)) + 1e-9) * 100  # %/year

        trend = _label_trend(normalised_slope, slope_threshold, indicator)
        results.append(_row(country, indicator, round(float(normalised_slope), 3), len(years), trend))

    return pd.DataFrame(results)


def _label_trend(normalised_slope: float, slope_threshold: float, indicator: str) -> str:
    if abs(normalised_slope) < slope_threshold:
        return TREND_STABLE

    direction = INDICATOR_RISK_DIRECTION.get(indicator)
    rising = normalised_slope > 0

    if direction is None:
        return TREND_UNCLASSIFIED
    if direction == "higher_is_worse":
        return TREND_DETERIORATING if rising else TREND_IMPROVING
    return TREND_IMPROVING if rising else TREND_DETERIORATING  # higher_is_better


def _row(country, indicator, slope, years_observed, trend) -> dict:
    return {
        "country_iso3": country,
        "indicator_code": indicator,
        "slope": slope,
        "years_observed": years_observed,
        "trend": trend,
    }


def compounding_risk_countries(trend_frame: pd.DataFrame, min_deteriorating: int = 2) -> list[str]:
    """Countries with 2+ indicators simultaneously deteriorating (US-02)."""
    deteriorating = trend_frame[trend_frame["trend"] == TREND_DETERIORATING]
    counts = deteriorating.groupby("country_iso3").size()
    return counts[counts >= min_deteriorating].index.tolist()
