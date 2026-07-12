# Known Limitations

Things I know are incomplete or simplified, written down instead of quietly left for someone else to find.

## Reserve cover uses total external debt, not short-term debt

`reserve_cover_of_ext_debt` in `analyze.py` divides total reserves by total external debt stock. The standard early-warning metric for a rollover crisis, the Greenspan-Guidotti rule, compares reserves to short-term external debt only (debt due within a year). Total-debt coverage will always look more comfortable than short-term coverage, since the denominator is much bigger. A country could pass this check while genuinely failing the metric that actually predicts a rollover crisis.

The fix is straightforward: pull `DT.DOD.DSTC.CD` (short-term external debt) alongside the existing indicators and recompute the ratio against that instead. I haven't done it here, both to keep the pipeline's scope matched to the four indicators in the functional requirements doc, and because it's a good example of the kind of gap a real risk team would catch in review, which is part of the point of `docs/05_governance.md`.

## The watchlist has no stated construction method

The ten countries in `config.yaml` (Brazil, Mexico, Turkey, South Africa, Indonesia, India, Nigeria, Egypt, Argentina, Vietnam) are a representative EM basket I picked by hand. In a real engagement this would come from the actual portfolio's holdings, or from an index like JPMorgan's EMBI Global Diversified, not from a BA's sense of "well-known emerging markets." Worth asking about if this comes up in an interview: I'd rather say "I picked these for the demo, here's how I'd source them for real" than pretend there's a methodology behind it.

## Non-functional requirement timings are stated, not measured

`docs/03_functional_requirements.md` claims a full run against a 10-country watchlist completes in under 2 minutes without the narrative step. That's a reasonable estimate given the API calls and data volume involved, not a benchmark I've actually run against live data, since this development environment can't reach the World Bank's API directly. Anyone reviewing this should treat NFR-01 as an assumption to verify on first live run, not a tested fact.

## Trend classification is a straight linear slope

`classify_trend` fits a simple linear regression over the trailing window and classifies based on normalised slope. That's a reasonable first pass, but it treats every year equally and won't catch a sharp one-year deterioration that's still early in a longer stable series, or distinguish a steady decline from a volatile series that happens to have a similar average slope. A more careful version might weight recent years more heavily or flag high year-to-year volatility separately from the trend direction.

## The narrative headline hasn't been reviewed by anyone who'd actually sign off on it

The design keeps the Claude-generated line short, capped, and instructed not to speculate, but "the code enforces caution" isn't the same as "a compliance function has approved this going into a real committee document." See `docs/05_governance.md` section 3.
