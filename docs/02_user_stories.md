# User Stories & Acceptance Criteria

Traceability: each story maps to functional requirements in `03_functional_requirements.md` (see FR-ID column) and to test cases in `06_test_cases.md`.

---

## US-01 — Screen the EM watchlist against risk thresholds

**As a** portfolio manager
**I want** a single view of external debt, reserve cover, debt service, and growth for each country on our EM watchlist
**So that** I can screen candidates and flag deteriorating positions without rebuilding a spreadsheet each quarter

**Acceptance criteria**

- Given a configured list of watchlist countries, when the pipeline runs, then it returns the most recent available value for each of the four core indicators per country.
- Given a country's external-debt-to-GNI ratio exceeds the configured threshold, when the screening step runs, then that country is flagged in the output.
- Given a data point is missing for a country/indicator/year, when the report is generated, then the gap is shown explicitly rather than silently dropped or interpolated.
- Given the same inputs, when the pipeline is run twice, then it produces identical output (no non-determinism in the scoring logic).

*FR-ID: FR-01, FR-02, FR-05*

---

## US-02 — See how risk is trending, not just where it stands today

**As a** portfolio manager
**I want** to see multi-year trends in the sustainability indicators, not only the latest value
**So that** I can catch deterioration before it's fully priced in, rather than reacting to a single bad print

**Acceptance criteria**

- Given at least 5 years of history for a country/indicator, when the trend step runs, then it classifies the trend as improving, stable, or deteriorating based on a defined slope threshold.
- Given a country's trend is classified as deteriorating on 2 or more of the 4 core indicators simultaneously, when the screening step runs, then that country is surfaced as a compounding-risk case, distinct from a single-metric breach.
- Given fewer than 3 years of usable history exist for a country, when the trend step runs, then it reports "insufficient history" rather than guessing a trend.

*FR-ID: FR-03, FR-05*

---

## US-03 — Get an automated narrative summary for the IC pack

**As a** portfolio manager
**I want** a short, plain-English summary of which countries changed status and why
**So that** I can drop it into a committee pack without writing it from scratch every quarter

**Acceptance criteria**

- Given the screening output, when the narrative step runs, then it produces a summary of no more than ~200 words per run, referencing only countries with a flag or trend change.
- Given no countries have changed status since the last run, when the narrative step runs, then it says so explicitly rather than fabricating a story.
- Given the narrative generation step fails or is disabled (e.g. `--no-ai`), when the report is generated, then the numeric screening output is still produced in full — the narrative is additive, not a dependency.
- Given a narrative is generated, when it is included in the report, then every factual claim in it can be traced back to a number in the same report.

*FR-ID: FR-04, FR-06*

---

## US-04 — Trust the data lineage and audit trail

**As a** risk analyst
**I want** to know exactly which source, indicator code, and pull date each number came from, and to see what changed between runs
**So that** I can defend the figures to compliance and the investment committee without re-deriving them by hand

**Acceptance criteria**

- Given any output report, when I inspect it, then each figure is traceable to a specific World Bank indicator code and retrieval timestamp.
- Given two consecutive runs, when I compare them, then the pipeline can show which country/indicator values changed and by how much.
- Given a run where the source API is unreachable or returns malformed data for a country, when the pipeline completes, then that country is reported as "data unavailable" for this run rather than silently omitted or backfilled with stale data presented as current.

*FR-ID: FR-05, FR-07*
