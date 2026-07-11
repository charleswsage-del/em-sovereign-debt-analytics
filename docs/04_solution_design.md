# Solution Design

## 1. Architecture overview

```mermaid
flowchart LR
    A[World Bank Indicators API] -->|raw JSON per indicator/country| B[load_data.py]
    B -->|tidy long-format DataFrame| C[clean_data.py]
    C -->|validated, gap-flagged data| D[analyze.py]
    D -->|ratios, thresholds, trend classification| E[insights.py]
    E -->|optional: Claude API narrative| F[report.py]
    D --> F
    F -->|Markdown + CSV report| G[data/processed/]
```

Five modules, orchestrated by `main.py`, mirroring the load → clean → analyze → insights → report pattern used elsewhere (the SBB punctuality pipeline follows the same shape) so the structure stays familiar across projects rather than reinventing it per pipeline.

## 2. Module responsibilities

| Module | Responsibility | Depends on |
|---|---|---|
| `load_data.py` | Calls the World Bank API for each configured indicator/country combination; parses the two-element `[metadata, records]` JSON structure the API returns; handles pagination, timeouts, and per-country failure isolation (NFR-03). | requests |
| `clean_data.py` | Reshapes raw records into a tidy long-format table (`country, indicator, year, value, retrieved_at`); flags nulls and non-numeric values explicitly rather than dropping or interpolating them. | pandas |
| `analyze.py` | Computes external-debt-to-GNI and reserve-cover ratios; applies configurable thresholds; runs linear-slope trend classification over the trailing window. | pandas, numpy |
| `insights.py` | Calls the Claude API (optional, skippable via `--no-ai`) with only the aggregated screening output — never raw per-country API payloads — to produce a narrative summary capped at ~200 words. | anthropic SDK |
| `report.py` | Renders the final Markdown report (numeric tables + narrative) and a CSV export; writes both to `data/processed/`; can diff against a prior run's CSV for FR-07. | pandas |
| `main.py` | CLI entry point; wires the above in sequence; owns argument parsing and the run configuration. | argparse |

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

Downstream, `analyze.py` produces a second, wider table — one row per country with computed ratios, flag booleans, and trend labels — which is what `report.py` and `insights.py` actually consume.

## 4. Configuration

A single `config.yaml` (NFR-04) holds: the watchlist (ISO-3 codes), indicator codes, threshold values, trend window length and slope cutoff, and the model name for the narrative step. Nothing risk-relevant is hardcoded in the module logic.

## 5. Why this shape, and what was deliberately left out

- **No database.** A quarterly-cadence, ~10-country pipeline doesn't need one; CSV/Markdown outputs in `data/processed/` are sufficient and keep the barrier to running this low. Worth revisiting only if the watchlist grows into the hundreds or the cadence moves to daily.
- **No dashboard/BI layer in v1.** The stakeholder brief asks for something the PM can drop into an IC pack, not a live dashboard — a static Markdown/CSV report matches the actual requirement (FR-04, FR-06) without over-building. A Streamlit view is a natural v2 if the PM wants to interact with the data directly rather than receive a static pack.
- **Narrative is additive, not load-bearing.** FR-06 and the NFR-02 constraint (no dependency on a paid data feed) both push toward keeping the Claude-generated narrative genuinely optional — `--no-ai` must produce a complete, defensible numeric report on its own.
- **Partial failure isolation over an all-or-nothing pull.** Given DR-01/NFR-03, one country's bad API response shouldn't block reporting on the other nine; this is precisely the class of "silent failure" risk worth designing against up front rather than discovering in production.
