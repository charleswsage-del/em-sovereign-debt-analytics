# Solution Design

## 1. Architecture overview

```mermaid
flowchart LR
    A[World Bank Indicators API] -->|raw JSON per indicator/country| B[load_data.py]
    B -->|tidy long-format DataFrame| C[clean_data.py]
    C -->|validated, gap-flagged data| D[analyze.py]
    D -->|ratios, thresholds, trend classification| E[insights.py]
    E -->|optional: Claude API headline| F[report.py]
    D --> F
    F -->|charts, Markdown + CSV report| G[data/processed/]
```

Five modules, orchestrated by `main.py`. Same load, clean, analyze, insights, report shape as the SBB punctuality pipeline, so the structure stays familiar across projects instead of being reinvented each time.

## 2. Module responsibilities

| Module | Responsibility | Depends on |
|---|---|---|
| `load_data.py` | Calls the World Bank API per indicator/country; parses the `[metadata, records]` shape the API returns; isolates per-country failures (NFR-03). | requests |
| `clean_data.py` | Reshapes raw records into a tidy long table (`country, indicator, year, value, retrieved_at`); flags nulls explicitly instead of dropping or interpolating them. | pandas |
| `analyze.py` | Computes debt and reserve-cover ratios; applies configurable thresholds; classifies multi-year trend direction per indicator (not just magnitude, see below). | pandas, numpy |
| `insights.py` | Optional Claude API call (skippable via `--no-ai`) that turns the aggregated screening output into a one-line headline. Never sees raw per-country payloads. | anthropic SDK |
| `report.py` | Builds the two charts (matplotlib), renders the Markdown report and CSV export, diffs against the prior run. | pandas, matplotlib |
| `main.py` | CLI entry point. Wires the above in sequence. | argparse |

## 3. Data model

Tidy long format, one row per (country, indicator, year):

| column | type | notes |
|---|---|---|
| `country_iso3` | str | ISO-3 code, e.g. `BRA` |
| `country_name` | str | |
| `indicator_code` | str | e.g. `DT.DOD.DECT.GN.ZS` |
| `year` | int | |
| `value` | float, nullable | null is preserved, not imputed |
| `retrieved_at` | datetime | supports the audit trail (FR-05) |

`analyze.py` produces a second, wider table (one row per country, with computed ratios, flags, and trend labels) that `report.py` and `insights.py` actually consume.

## 4. Configuration

One `config.yaml` (NFR-04) holds the watchlist, indicator codes, thresholds, trend window, slope cutoff, and narrative model. Nothing risk-relevant is hardcoded in the module logic.

## 5. Trend direction is indicator-aware, not just magnitude-based

A rising number isn't always bad news. Rising reserves are good. Rising debt is bad. `analyze.py` keeps a small map (`INDICATOR_RISK_DIRECTION`) of which direction counts as deteriorating for each indicator, and any indicator not in that map gets a plain rising/falling/stable label rather than a risk judgement it can't back up. This exists because an earlier version of the classifier didn't do this, and would have called rising reserves a deteriorating trend. See `docs/06_test_cases.md` for how that surfaced.

## 6. Visualisation over prose

The report leads with two charts, a debt-vs-reserve-cover scatter and a debt-trend line chart, both colour-coded consistently by flagged status. The narrative from `insights.py` is capped at a one-line headline. The reasoning: a PM scanning an IC pack should get the shape of the risk from the chart in a few seconds, and should be able to verify any specific number in the table below it. A paragraph of AI-written prose sitting between those two things adds a layer that has to be independently checked for accuracy, without adding information the chart and table don't already carry.

## 7. Why this shape, and what I left out

- **No database.** A quarterly, ~10-country pipeline doesn't need one. CSV and Markdown in `data/processed/` are enough, and they keep the barrier to running this low. Worth revisiting only if the watchlist grows into the hundreds or the cadence moves to daily.
- **No dashboard in v1.** The brief asks for something a PM can drop into an IC pack, not a live dashboard. A static report matches the actual ask (FR-04, FR-06). A Streamlit view is a natural v2 if the PM wants to explore the data directly instead of receiving a static pack.
- **Narrative is additive, not load-bearing.** FR-06 and the no-paid-feed constraint (NFR-02) both push toward keeping the Claude-generated headline genuinely optional. A `--no-ai` run has to produce a complete, defensible report on its own.
- **Partial failure isolation, not an all-or-nothing pull.** One country's bad API response shouldn't block reporting on the other nine. This is the kind of thing worth designing for up front rather than finding out about in production, the same lesson as the Esstisch favourites bug: a join or reshape that's supposed to preserve every row is exactly where silent loss hides.
