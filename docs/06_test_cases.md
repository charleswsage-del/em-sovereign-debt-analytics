# Test Cases and Traceability

## Traceability matrix

| Test ID | User story | What it checks | Automated? |
|---|---|---|---|
| TC-01 | US-01 | Parses the real World Bank `[metadata, records]` response shape | Yes |
| TC-02 | US-01, US-04 | Missing data is explicit, never silently dropped | Yes |
| TC-03 | US-01 | "Most recent value" skips a null most-recent year instead of reporting null | Yes |
| TC-04 | US-01 | Threshold breach flags fire above the threshold and stay clear below it | Yes |
| TC-05 | US-02 | Trend classification needs a minimum history length and detects a rising slope | Yes |
| TC-06 | US-02 | Compounding-risk detection needs 2+ simultaneously-deteriorating indicators, not just one | Yes |
| TC-07 | US-03, FR-06 | Narrative generation fails gracefully with no API key configured | Yes |
| TC-08 | US-04 | A country with no usable data for any indicator still shows up, marked unavailable | Yes |
| TC-09 | US-01, NFR-01 | A full run against the default watchlist completes without manual intervention | Manual |
| TC-10 | US-03 | Narrative headline stays within its word cap when the Claude API is live | Manual, needs `ANTHROPIC_API_KEY` |
| TC-11 | US-02, US-03 | A rising indicator gets the right label (improving or deteriorating) depending on what it is, not just its direction | Yes |
| TC-12 | US-02 | Trend chart colours stay distinct for every unflagged country in the watchlist, not just the first five | Yes |

Run the automated suite with:

```bash
pytest tests/ -v
```

17 tests, all passing at time of writing.

## Three bugs this project actually caught

Most portfolios show a clean spec and a passing test suite and imply nothing ever went wrong along the way. That's not how building anything actually goes, and it's worth showing the parts that broke, since finding and fixing your own bugs is closer to what the BA/QA job actually is than writing a spec that happens to match the code you already wrote.

### Bug 1: a pivot table that duplicated rows

An early version of `analyze.screen_watchlist` used `pivot_table` with `dropna=False` on a two-column index (`country_iso3`, `country_name`) to try to keep no-data countries visible in the report. Pandas doesn't do what that looks like it should do: with `dropna=False` on a multi-level index, it returns every combination of both levels, not just the pairs that were actually observed. Nigeria's row showed up paired with Brazil's country name as well as its own.

This didn't fail loudly. It only surfaced when I ran the full pipeline end to end with a mixed input (one country with data, one with none) and read the rendered table by eye. TC-08 was written first, against the intended behaviour, and it initially passed anyway, because a single-country test doesn't have another country's name lying around to get cross-joined with. The fix: pivot on `country_iso3` alone, then attach `country_name` afterwards from a separate lookup.

### Bug 2: rising wasn't always bad

The original trend classifier labelled any indicator with a rising slope as "deteriorating." That's true for external debt. It's backwards for reserves, where rising is the good outcome, and for GDP. Left as it was, the narrative step would have told a portfolio manager that a country's growing reserves were a warning sign.

The docstring on the original function actually admitted the gap: it said the caller would reinterpret direction per indicator. Nothing ever did. TC-05 passed the whole time, because it only tested a debt-style indicator, where rising genuinely is bad. The fix was `INDICATOR_RISK_DIRECTION` in `analyze.py`: a small map of which direction counts as deteriorating for each indicator, with anything not in the map getting a plain rising/falling/stable label instead of a risk judgement it can't back up. TC-11 now tests both a reserves-style indicator and an unmapped one.

Both bugs have the same shape: the code had a comment or a docstring promising correct behaviour that the implementation didn't actually deliver, and the existing tests happened to only exercise the path where the promise and the behaviour lined up. The lesson isn't "write more tests." It's that a test suite only covers what someone thought to point it at, and running the whole thing end to end with deliberately awkward input is what actually catches the gap between what a function claims to do and what it does.

### Bug 3: the trend chart's colour palette ran out

`report.py` had no test coverage at all, none of TC-01 through TC-11 touch it, because it renders a matplotlib figure rather than returning a value there was an obvious assertion for. That gap is exactly where this one hid.

The trend chart assigns each unflagged country a colour from a five-entry `PALETTE`, cycling through with `iter()`. Once the current watchlist (10 countries, 9 unflagged after Nigeria's threshold breach) ran past the fifth colour, the code fell back to a single shared colour for every country after that. Mexico, South Africa, Turkiye, and Viet Nam were all plotted in the same green. The line chart still rendered without error and the legend still listed nine distinct names, so nothing in a code review would have flagged it. It only showed up when I generated a real chart against the live watchlist and looked at it.

The fix: pull the colour assignment out into `_assign_trend_colors()`, a small function that maps country names to colours and can be tested on its own, and switch from a one-pass `iter()` to `itertools.cycle()` over a longer palette so it degrades to repeating colours only well past the watchlist size this project actually expects, instead of collapsing early. TC-12 now asserts every unflagged country in a 9-country watchlist gets a distinct colour, and a second test pins down that a flagged country always gets the flag colour regardless of position.

The lesson here is different from the first two: not every part of a pipeline produces a return value you can assert on, and "it runs without throwing" is not the same as "it's correct." A chart that renders cleanly can still be silently wrong. The fix was to isolate the part that could be tested (colour assignment) from the part that can't (the matplotlib rendering itself), rather than leaving the whole function untestable because one piece of it isn't.

## Manual smoke test script

Used to catch both bugs above. Not part of the pytest suite, since it exercises the whole pipeline rather than one unit, but kept here because it's the actual tool that found the problems:

```python
import sys
sys.path.insert(0, "src")
import load_data, clean_data, analyze, report
from pathlib import Path

def fake_records(country, base, years=range(2017, 2025), step=2):
    return [{"country": {"value": country}, "date": str(y), "value": base + (y - 2017) * step} for y in years]

results = [
    load_data.IndicatorFetchResult("NGA", "DT.DOD.DECT.GN.ZS", [], error="no data"),
    load_data.IndicatorFetchResult("NGA", "FI.RES.TOTL.CD", [], error="no data"),
    load_data.IndicatorFetchResult("NGA", "DT.DOD.DECT.CD", [], error="no data"),
    load_data.IndicatorFetchResult("NGA", "NY.GDP.MKTP.CD", [], error="no data"),
    load_data.IndicatorFetchResult("BRA", "DT.DOD.DECT.GN.ZS", fake_records("Brazil", 55, step=4)),
    load_data.IndicatorFetchResult("BRA", "FI.RES.TOTL.CD", fake_records("Brazil", 300e9, step=0)),
    load_data.IndicatorFetchResult("BRA", "DT.DOD.DECT.CD", fake_records("Brazil", 600e9, step=0)),
    load_data.IndicatorFetchResult("BRA", "NY.GDP.MKTP.CD", fake_records("Brazil", 2e12, step=0)),
    load_data.IndicatorFetchResult("MEX", "DT.DOD.DECT.GN.ZS", fake_records("Mexico", 35, step=0)),
    load_data.IndicatorFetchResult("MEX", "FI.RES.TOTL.CD", fake_records("Mexico", 200e9, step=5e9)),
    load_data.IndicatorFetchResult("MEX", "DT.DOD.DECT.CD", fake_records("Mexico", 450e9, step=0)),
    load_data.IndicatorFetchResult("MEX", "NY.GDP.MKTP.CD", fake_records("Mexico", 1.8e12, step=0)),
]

tidy = clean_data.to_tidy_frame(results)
latest = clean_data.latest_non_missing(tidy)
screening = analyze.screen_watchlist(latest, external_debt_gni_threshold=60.0)
trends = analyze.classify_trend(tidy, slope_threshold=0.5)
print(screening[["country_iso3", "country_name", "data_available", "any_breach"]])
print(trends)
```
