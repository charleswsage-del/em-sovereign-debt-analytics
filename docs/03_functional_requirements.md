# Functional Requirements Document

## 1. Purpose and scope

This document translates the stakeholder brief and user stories into concrete, testable requirements for the EM sovereign debt screening pipeline. In scope: data acquisition, cleaning, risk-metric calculation, trend classification, threshold-based flagging, visualisation, narrative headline generation, and reporting. Out of scope: trade execution, portfolio optimisation, or any automated buy/sell decisioning.

## 2. Data requirements

| ID | Requirement |
|----|-------------|
| DR-01 | Data is sourced from the World Bank Indicators API (`api.worldbank.org/v2`), World Development Indicators and International Debt Statistics collections. No paid or proprietary data source is used, so every figure is independently verifiable by the reader. |
| DR-02 | Core indicators pulled per country: external debt stocks, % of GNI (`DT.DOD.DECT.GN.ZS`); total reserves, current US$ (`FI.RES.TOTL.CD`); GDP, current US$ (`NY.GDP.MKTP.CD`); external debt stocks, total, current US$ (`DT.DOD.DECT.CD`). |
| DR-03 | Watchlist is a configurable list of ISO-3 country codes, not hardcoded. The PM can adjust it without a code change. |
| DR-04 | A minimum of 8 years of non-empty history is requested per indicator, to support trend classification (US-02). |
| DR-05 | Every stored data point retains its source indicator code and retrieval timestamp (supports US-04, the audit trail). |

## 3. Functional requirements

| ID | Requirement | Source story |
|----|-------------|--------------|
| FR-01 | The system shall retrieve the four core indicators for every country on the configured watchlist. | US-01 |
| FR-02 | The system shall compute, per country, external-debt-to-GNI ratio and reserve-cover-of-external-debt ratio, and shall flag a country when a computed ratio crosses a configurable threshold. | US-01 |
| FR-03 | The system shall classify each country/indicator's multi-year trend as improving, stable, deteriorating, or insufficient-history, using a linear slope over the trailing window against a configurable slope threshold, and shall map slope direction to a risk label per indicator (a rising value is not always the bad outcome). Indicators without a defined direction get a plain direction label, not a risk judgement. | US-02 |
| FR-04 | The system shall generate a one-line narrative headline (via the Claude API) covering only countries with a threshold breach or a trend-status change, capped at a small, fixed word count. | US-03 |
| FR-05 | The system shall record, for every output figure, its source indicator code and retrieval timestamp, and shall represent missing or unreachable data explicitly rather than omitting it silently, including a country with no usable data for any indicator. | US-01, US-02, US-04 |
| FR-06 | The system shall produce a complete numeric report and both charts even when headline generation is disabled or unavailable (`--no-ai` flag). | US-03 |
| FR-07 | The system shall support diffing the current run's screening output against the prior run's, to show which countries changed flag status. | US-04 |
| FR-08 | The system shall attribute the World Bank as data source in every generated report, per the World Bank's terms of use. | DR-01 |
| FR-09 | The system shall render two charts as part of every report: a debt-burden-versus-reserve-cover scatter, and an external-debt trend line chart, both colour-coded consistently with the flagged/clear status shown in the numeric table. | US-05 |

## 4. Non-functional requirements

| ID | Requirement |
|----|-------------|
| NFR-01 | A full run against a ~10-country watchlist should complete in under 2 minutes excluding headline generation, and under 3 minutes including it. Stated as an estimate, not yet measured against live data; see `docs/07_known_limitations.md`. |
| NFR-02 | The pipeline must run without a paid API key beyond the Claude API (used only for the optional headline step). |
| NFR-03 | Missing, null, or malformed API responses for one country must not halt the run for other countries (partial failure isolation). |
| NFR-04 | Threshold values, the watchlist, and the trend window are configurable via a single config file, not scattered across code. Ownership and change control for that file is a governance question, not just a technical one; see `docs/05_governance.md`. |
| NFR-05 | The codebase must be runnable by someone other than the original author, from a clean checkout, following the README alone. |

## 5. Assumptions and constraints

- "Most recent value" may differ by country and indicator, since not all countries report every indicator on the same cadence. The pipeline surfaces the actual year alongside each value rather than assuming alignment.
- Thresholds (e.g. the external-debt-to-GNI flag level) are illustrative starting points, loosely informed by IMF debt sustainability framework conventions, not LGT's actual internal risk limits. Those would be supplied and owned by the risk team in a real engagement; see `docs/05_governance.md`.
- This is a screening and monitoring aid. It does not constitute investment advice and makes no automated allocation decisions.
- The reserve-cover ratio in FR-02 is a coverage signal based on total external debt, not the short-term-debt-based Greenspan-Guidotti rule. See `docs/07_known_limitations.md`.
