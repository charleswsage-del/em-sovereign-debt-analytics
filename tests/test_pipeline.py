"""
tests/test_pipeline.py

Test IDs referenced here (TC-xx) are documented in docs/06_test_cases.md
alongside the user story / acceptance criterion each one verifies.
"""

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import analyze  # noqa: E402
import clean_data  # noqa: E402
import report  # noqa: E402
from load_data import IndicatorFetchResult, _split_by_country  # noqa: E402

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "worldbank_sample_response.json"


@pytest.fixture
def real_api_response():
    with open(FIXTURE_PATH) as f:
        return json.load(f)


# --- TC-01: parsing the real API response shape (US-01, FR-01) ---

def test_split_by_country_parses_real_response_shape(real_api_response):
    results = _split_by_country(real_api_response, ["BRA"], "SP.POP.TOTL")
    assert len(results) == 1
    assert results[0].country_iso3 == "BRA"
    assert results[0].error is None
    # 4 records in the fixture, one of which has a null value (2025)
    assert len(results[0].records) == 4


def test_split_by_country_handles_requested_country_with_no_data(real_api_response):
    # ARG was requested but never appears in the fixture's records.
    results = _split_by_country(real_api_response, ["BRA", "ARG"], "SP.POP.TOTL")
    arg_result = next(r for r in results if r.country_iso3 == "ARG")
    assert arg_result.error is not None
    assert arg_result.records == []


# --- TC-02: missing data is explicit, not silently dropped (US-01, US-04, FR-05) ---

def test_missing_country_produces_explicit_missing_row():
    results = [
        IndicatorFetchResult(country_iso3="XYZ", indicator_code="DT.DOD.DECT.GN.ZS", records=[], error="no data")
    ]
    frame = clean_data.to_tidy_frame(results)
    assert len(frame) == 1
    assert bool(frame.iloc[0]["is_missing"]) is True
    assert pd.isna(frame.iloc[0]["value"])


def test_null_value_record_flagged_as_missing(real_api_response):
    results = _split_by_country(real_api_response, ["BRA"], "SP.POP.TOTL")
    frame = clean_data.to_tidy_frame(results)
    row_2025 = frame[frame["year"] == 2025]
    assert bool(row_2025.iloc[0]["is_missing"]) is True


# --- TC-03: latest_non_missing selects the most recent usable year (US-01) ---

def test_latest_non_missing_skips_null_most_recent_year(real_api_response):
    results = _split_by_country(real_api_response, ["BRA"], "SP.POP.TOTL")
    frame = clean_data.to_tidy_frame(results)
    latest = clean_data.latest_non_missing(frame)
    assert latest.iloc[0]["year"] == 2024  # not 2025, which is null in the fixture
    assert latest.iloc[0]["value"] == 211998573


# --- TC-04: threshold flagging (US-01, FR-02) ---

def test_screen_watchlist_flags_breach_over_threshold():
    frame = pd.DataFrame(
        [
            {
                "country_iso3": "AAA",
                "country_name": "Testland",
                "indicator_code": "DT.DOD.DECT.GN.ZS",
                "year": 2024,
                "value": 75.0,
                "is_missing": False,
            },
        ]
    )
    result = analyze.screen_watchlist(frame, external_debt_gni_threshold=60.0)
    assert bool(result.iloc[0]["any_breach"]) is True


def test_screen_watchlist_does_not_flag_under_threshold():
    frame = pd.DataFrame(
        [
            {
                "country_iso3": "BBB",
                "country_name": "Steadyland",
                "indicator_code": "DT.DOD.DECT.GN.ZS",
                "year": 2024,
                "value": 30.0,
                "is_missing": False,
            },
        ]
    )
    result = analyze.screen_watchlist(frame, external_debt_gni_threshold=60.0)
    assert bool(result.iloc[0]["any_breach"]) is False


# --- TC-05: trend classification requires minimum history (US-02) ---

def test_trend_insufficient_history_below_minimum_years():
    frame = pd.DataFrame(
        [
            {"country_iso3": "CCC", "indicator_code": "DT.DOD.DECT.GN.ZS", "year": 2023, "value": 40.0, "is_missing": False},
            {"country_iso3": "CCC", "indicator_code": "DT.DOD.DECT.GN.ZS", "year": 2024, "value": 42.0, "is_missing": False},
        ]
    )
    result = analyze.classify_trend(frame)
    assert result.iloc[0]["trend"] == analyze.TREND_INSUFFICIENT


def test_trend_deteriorating_on_rising_series():
    years = list(range(2017, 2025))
    values = [30 + i * 4 for i in range(len(years))]  # clearly rising
    frame = pd.DataFrame(
        {
            "country_iso3": ["DDD"] * len(years),
            "indicator_code": ["DT.DOD.DECT.GN.ZS"] * len(years),
            "year": years,
            "value": values,
            "is_missing": [False] * len(years),
        }
    )
    result = analyze.classify_trend(frame, slope_threshold=0.5)
    assert result.iloc[0]["trend"] == analyze.TREND_DETERIORATING


# --- TC-06: compounding risk requires 2+ deteriorating indicators (US-02) ---

def test_compounding_risk_requires_multiple_deteriorating_indicators():
    trend_frame = pd.DataFrame(
        [
            {"country_iso3": "EEE", "indicator_code": "IND_A", "trend": analyze.TREND_DETERIORATING},
            {"country_iso3": "EEE", "indicator_code": "IND_B", "trend": analyze.TREND_DETERIORATING},
            {"country_iso3": "FFF", "indicator_code": "IND_A", "trend": analyze.TREND_DETERIORATING},
        ]
    )
    result = analyze.compounding_risk_countries(trend_frame, min_deteriorating=2)
    assert "EEE" in result
    assert "FFF" not in result


# --- TC-08: an all-missing country must still appear in the screening output (US-04, FR-05) ---

def test_screen_watchlist_keeps_all_missing_country_visible():
    frame = pd.DataFrame(
        [
            {"country_iso3": "AAA", "country_name": "Testland", "indicator_code": "DT.DOD.DECT.GN.ZS", "year": 2024, "value": 75.0, "is_missing": False},
            {"country_iso3": "ZZZ", "country_name": None, "indicator_code": "DT.DOD.DECT.GN.ZS", "year": None, "value": None, "is_missing": True},
        ]
    )
    result = analyze.screen_watchlist(frame, external_debt_gni_threshold=60.0)
    assert "ZZZ" in result["country_iso3"].values
    zzz_row = result[result["country_iso3"] == "ZZZ"].iloc[0]
    assert bool(zzz_row["data_available"]) is False
    assert bool(zzz_row["any_breach"]) is False  # missing =/= flagged as a breach


# --- TC-11: rising is not always deteriorating — direction is indicator-aware (bug fix) ---

def test_trend_rising_reserves_is_improving_not_deteriorating():
    years = list(range(2017, 2025))
    values = [100 + i * 10 for i in range(len(years))]  # rising reserves = good
    frame = pd.DataFrame(
        {
            "country_iso3": ["GGG"] * len(years),
            "indicator_code": ["FI.RES.TOTL.CD"] * len(years),
            "year": years,
            "value": values,
            "is_missing": [False] * len(years),
        }
    )
    result = analyze.classify_trend(frame, slope_threshold=0.5)
    assert result.iloc[0]["trend"] == analyze.TREND_IMPROVING


def test_trend_unknown_indicator_gets_no_risk_judgement():
    years = list(range(2017, 2025))
    values = [10 + i for i in range(len(years))]
    frame = pd.DataFrame(
        {
            "country_iso3": ["HHH"] * len(years),
            "indicator_code": ["SOME.UNMAPPED.INDICATOR"] * len(years),
            "year": years,
            "value": values,
            "is_missing": [False] * len(years),
        }
    )
    result = analyze.classify_trend(frame, slope_threshold=0.5)
    assert result.iloc[0]["trend"] == analyze.TREND_UNCLASSIFIED


def test_compounding_risk_not_triggered_by_improving_reserves_and_debt():
    # A country improving on both fronts must not show up as compounding risk.
    trend_frame = pd.DataFrame(
        [
            {"country_iso3": "III", "indicator_code": "FI.RES.TOTL.CD", "trend": analyze.TREND_IMPROVING},
            {"country_iso3": "III", "indicator_code": "DT.DOD.DECT.GN.ZS", "trend": analyze.TREND_IMPROVING},
        ]
    )
    result = analyze.compounding_risk_countries(trend_frame, min_deteriorating=2)
    assert "III" not in result


# --- TC-07: narrative generation degrades gracefully without an API key (US-03, FR-06) ---

def test_build_narrative_falls_back_without_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from insights import build_narrative

    screening = pd.DataFrame([{"any_breach": False, "country_name": "Testland", "external_debt_pct_gni": 30.0}])
    trends = pd.DataFrame(columns=["country_iso3", "indicator_code", "trend", "slope"])
    result = build_narrative(screening, trends)
    assert "unavailable" in result.lower() or "no countries" in result.lower()


# --- TC-12: trend chart colours stay distinct beyond a 5-country watchlist (US-02) ---

def test_trend_chart_colors_stay_distinct_for_full_watchlist():
    # A watchlist with more unflagged countries than the old 5-colour
    # palette used to collapse the extras onto one shared colour.
    country_names = [
        "Argentina", "Brazil", "Egypt", "India", "Indonesia",
        "Mexico", "South Africa", "Turkiye", "Viet Nam",
    ]
    breach_lookup = {"Nigeria": True}  # not in country_names; confirms flagged path is untouched here
    colors = report._assign_trend_colors(country_names, breach_lookup)
    assert len(set(colors.values())) == len(country_names)


def test_trend_chart_flagged_country_always_gets_flag_color():
    colors = report._assign_trend_colors(["Nigeria", "Brazil"], {"Nigeria": True})
    assert colors["Nigeria"] == report.COLOR_FLAGGED
    assert colors["Brazil"] != report.COLOR_FLAGGED
