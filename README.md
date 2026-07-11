# EM Sovereign Debt Screening — a BA + technical delivery portfolio piece

This repo is a mock consulting engagement, built to demonstrate business analysis methodology applied to an alternative-investment analytics problem, end to end: from a stakeholder brief through to working, tested code.

**The scenario:** a fictional portfolio manager at LGT Capital Partners (Pfäffikon, Switzerland) asks for a repeatable way to screen and monitor sovereign risk across an emerging-market fixed income watchlist, using public data he can defend to an investment committee.

**What's real:** the World Bank Indicators API calls, the data structure they return, the pandas pipeline, and the test suite. What's fictional: the stakeholder, the specific watchlist (a representative EM basket, not LGT's actual holdings), and the risk thresholds (illustrative, informed by IMF debt sustainability conventions — see assumptions in `docs/03`).

## Why this exists

I'm building a portfolio piece for a Business Analyst — Data & Analytics role. Most BA portfolios show either the documentation side (requirements, user stories, process docs) or the technical side (a script, a notebook), rarely both, and rarely showing the connective tissue between them — how a stakeholder ask becomes a testable requirement becomes a design decision becomes code that either does or doesn't do what was promised. That connective tissue, and being honest about where the pipeline broke during development and how the tests caught it, is really the point of this repo.

## Repo structure

```
docs/
  01_stakeholder_brief.md          fictional PM request that kicks off the engagement
  02_user_stories.md               4 user stories, Given/When/Then acceptance criteria
  03_functional_requirements.md    data & functional requirements, traced back to the stories
  04_solution_design.md            architecture, module responsibilities, data model, trade-offs
  06_test_cases.md                 traceability matrix + a worked example of a bug the tests caught
src/
  main.py          CLI orchestrator
  load_data.py      World Bank API client
  clean_data.py     tidy reshaping, explicit gap-flagging
  analyze.py        ratios, threshold flags, trend classification
  insights.py        optional Claude API narrative
  report.py          Markdown + CSV report rendering, run-to-run diff
tests/
  fixtures/worldbank_sample_response.json   a real captured API response, used as a test fixture
  test_pipeline.py                          12 tests, IDs cross-referenced in docs/06
config.yaml       watchlist, indicator codes, thresholds — nothing risk-relevant is hardcoded
```

Read the docs in order (01 → 04) for the BA narrative; jump straight to `src/` and `tests/` for the code.

## Running it

```bash
python -m venv venv && source venv/bin/activate   # or your preferred env manager
pip install -r requirements.txt

cd src
python main.py --no-ai                 # numeric report only, no Claude API needed
python main.py                         # full run including narrative (needs ANTHROPIC_API_KEY)
python main.py --watchlist BRA,MEX,ZAF # override the watchlist for a single run
```

Reports land in `data/processed/` as a Markdown file and a CSV export.

To run the test suite:

```bash
pip install -r requirements.txt
pytest tests/ -v
```

## Data source & attribution

All figures come from the World Bank's public Indicators API (`api.worldbank.org/v2`), covering the World Development Indicators and International Debt Statistics collections. No paid data source is used. See the [World Bank's terms of use](https://datatopics.worldbank.org/debt/) for reuse conditions — attribution is included automatically in every generated report.

## What I'd do differently in a real engagement

- The risk thresholds in `config.yaml` are illustrative. In a real engagement these come from the risk team, not from the BA or the data.
- The watchlist would be pulled from the actual portfolio system rather than a static config list.
- I'd want a conversation with compliance before the narrative step goes anywhere near a live IC pack, even with the "additive, not load-bearing" design — an LLM-generated summary in a committee document is a policy question, not just a technical one.
