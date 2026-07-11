# Test Cases & Traceability

## Traceability matrix

| Test ID | User story | Acceptance criterion covered | Automated? |
|---|---|---|---|
| TC-01 | US-01 | Pipeline correctly parses the real World Bank API `[metadata, records]` response shape | Yes — `test_split_by_country_parses_real_response_shape` |
| TC-02 | US-01, US-04 | Missing data is represented explicitly, never silently dropped | Yes — `test_missing_country_produces_explicit_missing_row`, `test_null_value_record_flagged_as_missing` |
| TC-03 | US-01 | "Most recent value" correctly skips a null most-recent year rather than reporting null | Yes — `test_latest_non_missing_skips_null_most_recent_year` |
| TC-04 | US-01 | Threshold breach flagging fires above the configured threshold and stays clear below it | Yes — `test_screen_watchlist_flags_breach_over_threshold`, `test_screen_watchlist_does_not_flag_under_threshold` |
| TC-05 | US-02 | Trend classification requires a minimum history length and correctly detects a deteriorating slope | Yes — `test_trend_insufficient_history_below_minimum_years`, `test_trend_deteriorating_on_rising_series` |
| TC-06 | US-02 | Compounding-risk detection requires 2+ simultaneously-deteriorating indicators, not just one | Yes — `test_compounding_risk_requires_multiple_deteriorating_indicators` |
| TC-07 | US-03, FR-06 | Narrative generation fails gracefully (no exception, no report failure) when no API key is configured | Yes — `test_build_narrative_falls_back_without_api_key` |
| TC-08 | US-04 | A country with no usable data for any indicator still appears in the screening output, marked unavailable | Yes — `test_screen_watchlist_keeps_all_missing_country_visible` |
| TC-09 | US-01, NFR-01 | A full run against the default ~10-country watchlist completes without manual intervention | Manual — run `python main.py --no-ai` and confirm exit code 0 and both output files exist |
| TC-10 | US-03 | Narrative word count stays within the ~200-word cap when the Claude API is live | Manual — requires a configured `ANTHROPIC_API_KEY`; not run in CI |

Run the automated suite with:

```bash
pytest tests/ -v
```

## A worked example: a bug this test suite actually caught

While building this pipeline, an early version of `analyze.screen_watchlist` used pandas' `pivot_table` with `dropna=False` on a two-column (`country_iso3`, `country_name`) index to try to keep countries with no data visible in the report. That produced a cartesian product of every ISO-3 code against every country name observed anywhere in the batch — Nigeria's row, for example, showed up paired with Brazil's country name as well as its own.

TC-08 was written first, against the intended behaviour ("an all-missing country should appear exactly once, marked unavailable"), and it initially failed in a way that didn't reveal the cartesian-product issue on its own — the real shape of the bug only became visible when the full pipeline was smoke-tested end-to-end with a mixed BRA/NGA input and the rendered Markdown table was inspected by eye. The fix was to pivot on `country_iso3` alone and re-attach `country_name` via a separate lookup afterwards. TC-08 now guards against a regression of the original (correct) intent, and the smoke-test script below is what actually caught the cartesian-product shape of the bug.

This is the same category of failure documented in the Esstisch build (a DB constraint mismatch that failed silently because nobody checked the `.error` response) — different mechanism, same underlying lesson: reshaping/joining operations that are supposed to preserve every input row are exactly where silent duplication or silent dropping hides, and they deserve a test that inspects actual output, not just row counts.

## Manual smoke test script

Not part of the pytest suite (it exercises multi-module orchestration with fabricated data rather than a single unit), but included here for reference — this is the actual script used to catch the bug above:

```python
import sys
sys.path.insert(0, "src")
import load_data, clean_data, analyze, report
from pathlib import Path

def fake_records(country, base, years=range(2017, 2025)):
    return [{"country": {"value": country}, "date": str(y), "value": base + (y - 2017) * 2} for y in years]

results = [
    load_data.IndicatorFetchResult("NGA", "DT.DOD.DECT.GN.ZS", [], error="no data"),
    load_data.IndicatorFetchResult("NGA", "FI.RES.TOTL.CD", [], error="no data"),
    load_data.IndicatorFetchResult("NGA", "DT.DOD.DECT.CD", [], error="no data"),
    load_data.IndicatorFetchResult("NGA", "NY.GDP.MKTP.CD", [], error="no data"),
    load_data.IndicatorFetchResult("BRA", "DT.DOD.DECT.GN.ZS", fake_records("Brazil", 70)),
    load_data.IndicatorFetchResult("BRA", "FI.RES.TOTL.CD", fake_records("Brazil", 300e9)),
    load_data.IndicatorFetchResult("BRA", "DT.DOD.DECT.CD", fake_records("Brazil", 600e9)),
    load_data.IndicatorFetchResult("BRA", "NY.GDP.MKTP.CD", fake_records("Brazil", 2e12)),
]

tidy = clean_data.to_tidy_frame(results)
latest = clean_data.latest_non_missing(tidy)
screening = analyze.screen_watchlist(latest, external_debt_gni_threshold=60.0)
print(screening[["country_iso3", "country_name", "data_available", "any_breach"]])
```
