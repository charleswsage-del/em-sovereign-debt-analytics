# Governance

This tool produces figures that could influence an investment committee's view of a country. That's enough to warrant a governance conversation before it ever gets scheduled to run automatically, even though it makes no trades and no automated allocation decisions. This document sets out what that conversation should cover.

## 1. What kind of "model" is this

It's a screening tool, not a pricing or valuation model, but it does synthesise public data into a flag and a trend label that a PM could act on. Most firms' model risk frameworks would classify something like this as low-to-moderate tier: it doesn't touch client money directly, but its output feeds a human decision. That's usually enough to require:

- a named owner (not just "the BA who built it")
- a documented validation of the calculation logic against a known-good example (this repo's test suite is a start, not a substitute for a second person checking it)
- periodic re-review, not a one-time sign-off

## 2. Who owns the thresholds, and how they change

The external-debt-to-GNI threshold in `config.yaml` is a number that decides whether a country gets flagged to an investment committee. That number should not be something a BA or a developer can change unilaterally between runs.

Minimum change control: threshold changes go through the risk team, get a written rationale, and get logged, ideally in the config file's own commit history with a clear commit message, not just a Slack message that gets lost. Config-as-code (this repo's approach) makes that traceable for free, as long as the discipline of writing a real commit message is kept up.

## 3. Using an LLM against real firm data

The narrative step in `insights.py` sends aggregated screening output to the Claude API. Two things worth flagging even though the current design is conservative:

- **Vendor risk.** Any call to an external API is data leaving the firm's perimeter, even if what's sent is already-aggregated, already-public figures. That still needs a vendor risk assessment and a data classification sign-off before it touches anything beyond a portfolio manager's own watchlist of public countries. It's a much smaller conversation than sending client positions to an LLM, but it's not a zero conversation.
- **Content risk in committee materials.** An LLM-generated line landing in an IC pack is a different risk category from an LLM-generated line landing in a chat window. Even at one sentence, capped, and instructed not to speculate, it should go through whatever review an analyst's own written commentary would go through, not skip that step because a machine wrote it faster.

This is why the pipeline treats the narrative as strictly additive: `--no-ai` produces a complete report on its own, and nothing about the numeric screening depends on the LLM step succeeding.

## 4. Data lineage and audit trail

Every value in the report traces back to a World Bank indicator code and a retrieval timestamp (`clean_data.py`). Every run's CSV is retained as the baseline for the next run's diff (`main.py`, `report.diff_against_prior`), so "what changed and when" is answerable without re-deriving anything by hand. This is the FR-05/FR-07 requirement from the functional requirements doc, and it exists specifically so a risk analyst or compliance reviewer can defend a number without asking the BA to remember how it was calculated six months later.

## 5. Segregation of duties

The person who builds the pipeline (BA/developer) should not also be the person who sets the risk thresholds (risk team) or the person who approves what goes into a committee pack (PM, or whoever owns that pack). This repo keeps that separation structural, not just procedural: thresholds live in a config file the risk team can review independently of the code, and the narrative step is disabled by default in the sense that a complete report exists without it.

## 6. What a real sign-off checklist would include

Not implemented here, since there's no actual risk team or compliance function to sign off, but worth stating what one would look like:

- Risk team sign-off on thresholds and the watchlist, on a fixed cadence (e.g. annually, or on any material market event)
- Compliance sign-off on the narrative step going into any client-facing or committee-facing document
- A named model owner and a review date, not an indefinite "it just runs"
- A record of every run's output retained for as long as the firm's document retention policy requires, not just the latest run

None of this is exotic. It's the same discipline any spreadsheet-based process should already have, made slightly more visible because this one runs as code instead of Excel.
