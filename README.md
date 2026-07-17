# EM Sovereign Debt Screening: a BA + technical delivery portfolio piece

This is a mock consulting engagement. The goal: show business analysis methodology applied to an alternative-investment analytics problem, end to end, from a stakeholder brief through to working, tested code.

**The scenario:** a fictional portfolio manager at LGT Capital Partners (Pfäffikon, Switzerland) wants a repeatable way to screen and monitor sovereign risk across an emerging-market fixed income watchlist, using public data he can defend to an investment committee.

**What's real:** the World Bank API calls, the data structure they return, the pandas pipeline, the charts, the test suite, and a bug I found and fixed while smoke-testing it. **What's fictional:** the stakeholder, the watchlist (a representative EM basket, not LGT's actual holdings), and the risk thresholds (illustrative starting points, not LGT's internal limits).

## Why this exists

Most BA portfolios show one side of the job: either the documents (requirements, user stories, process maps) or the code. Rarely both, and rarely the connective tissue between them, how a stakeholder ask becomes a testable requirement becomes a design decision becomes code that either does or doesn't do what was promised. That connective tissue is the actual point of this repo. So is being honest about where the pipeline broke during the build and how the tests caught it.

## Repo structure

```
docs/
  01_stakeholder_brief.md          fictional PM request that kicks off the engagement
  02_user_stories.md               4 user stories, Given/When/Then acceptance criteria
  03_functional_requirements.md    data & functional requirements, traced to the stories
  04_solution_design.md            architecture, module design, trade-offs
  05_governance.md                 model risk, change control, LLM use, sign-off
  06_test_cases.md                 traceability matrix + three bugs found while building this
  07_known_limitations.md          what's illustrative, what's a proxy, what I'd fix next
src/
  main.py          CLI orchestrator
  load_data.py      World Bank API client
  clean_data.py     tidy reshaping, explicit gap-flagging
  analyze.py        ratios, threshold flags, trend classification
  insights.py        optional Claude API headline
  report.py          charts, Markdown + CSV report, run-to-run diff
tests/
  fixtures/worldbank_sample_response.json   a real captured API response, used as a fixture
  test_pipeline.py                          15 tests, IDs cross-referenced in docs/06
config.yaml       watchlist, indicator codes, thresholds. Nothing risk-relevant is hardcoded.
```

Read the docs in order (01 to 07) for the full BA narrative. Or go straight to `src/` and `tests/` for the code.

## Running it

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cd src
python main.py --no-ai                 # numeric report + charts, no Claude API needed
python main.py                         # full run including narrative headline (needs ANTHROPIC_API_KEY)
python main.py --watchlist BRA,MEX,ZAF # override the watchlist for a single run
```

Reports land in `data/processed/`: a Markdown file with two embedded charts, a CSV export, and a `latest_screening.csv` baseline the next run diffs against.

## Example output

Both charts below are a real run against the current watchlist, not mock-ups. Nigeria is the only country flagged over the external debt threshold in this run, coloured consistently across both charts.

![Debt burden vs. reserve cover, one point per country in the watchlist](docs/images/chart_quadrant_example.png)

![External debt trend over time, one line per country](docs/images/chart_trend_example.png)

Run the tests with:

```bash
pytest tests/ -v
```

## Data source and attribution

All figures come from the World Bank's public Indicators API (`api.worldbank.org/v2`), covering World Development Indicators and International Debt Statistics. No paid data source. See the [World Bank's terms of use](https://datatopics.worldbank.org/debt/). Attribution is written into every generated report automatically.

## What I'd want you to notice

`docs/06_test_cases.md` walks through three bugs I found while building this, not just the tests that would in theory catch them, but the actual moment I caught each one and what the fix was. One was a pandas pivot quietly producing duplicate rows. Another was a trend classifier that would have told a portfolio manager rising reserves were a bad sign. The third was a chart colour palette that ran out and silently gave four different countries the same line colour, found while generating a real chart for this README rather than by any test, since the charts had no test coverage at all until then. All three would have shipped clean if I'd stopped at "the unit tests pass" or "it runs without an error." None should have shipped at all, and the reason they didn't is the part of this I'd want a reviewer to look at closely.

## What I'd do differently in a real engagement

- The thresholds in `config.yaml` are a starting point. In a real engagement they come from the risk team, not from the BA or the data.
- The watchlist would be pulled from the actual portfolio or an index (EMBI-style constituents), not chosen by hand.
- I'd want a conversation with compliance before the narrative headline goes anywhere near a live IC pack, even with the "additive, not load-bearing" design. An LLM-generated line in a committee document is a policy question, not just a technical one. See `docs/05_governance.md`.
- The reserve cover metric here is a coverage signal, not the standard rollover-risk metric (Greenspan-Guidotti uses short-term debt, not total debt). See `docs/07_known_limitations.md` for what I'd add.
