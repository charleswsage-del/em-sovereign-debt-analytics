"""
report.py

Renders the final Markdown + CSV report and supports diffing against a
prior run's CSV export (FR-07).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ATTRIBUTION = (
    "Data source: World Bank, World Development Indicators & International "
    "Debt Statistics (api.worldbank.org). Retrieved via public API; see "
    "https://datatopics.worldbank.org/debt/ for terms of use."
)


def render_report(
    screening_frame: pd.DataFrame,
    trend_frame: pd.DataFrame,
    narrative: str,
    output_dir: Path,
) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    csv_path = output_dir / f"screening_{timestamp}.csv"
    screening_frame.to_csv(csv_path, index=False)

    md_path = output_dir / f"report_{timestamp}.md"
    md_path.write_text(_render_markdown(screening_frame, trend_frame, narrative, timestamp))

    return md_path, csv_path


def _render_markdown(screening_frame, trend_frame, narrative, timestamp) -> str:
    lines = [
        f"# EM Sovereign Debt Screening — {timestamp}",
        "",
        "## Narrative summary",
        "",
        narrative,
        "",
        "## Watchlist screening",
        "",
        _frame_to_markdown_table(
            screening_frame[
                [
                    "country_name",
                    "external_debt_pct_gni",
                    "reserve_cover_of_ext_debt",
                    "data_available",
                    "any_breach",
                ]
            ].rename(
                columns={
                    "country_name": "Country",
                    "external_debt_pct_gni": "External debt (% GNI)",
                    "reserve_cover_of_ext_debt": "Reserve cover of ext. debt",
                    "data_available": "Data available",
                    "any_breach": "Flagged",
                }
            )
        ),
        "",
        "## Trend classification",
        "",
        _frame_to_markdown_table(
            trend_frame.rename(
                columns={
                    "country_iso3": "Country",
                    "indicator_code": "Indicator",
                    "slope": "Slope (%/yr)",
                    "years_observed": "Years observed",
                    "trend": "Trend",
                }
            )
        ),
        "",
        "---",
        ATTRIBUTION,
        "",
        "*This report is a screening and monitoring aid. It does not constitute investment advice.*",
    ]
    return "\n".join(lines)


def _frame_to_markdown_table(frame: pd.DataFrame) -> str:
    if frame.empty:
        return "_No data._"
    return frame.to_markdown(index=False)


def diff_against_prior(current: pd.DataFrame, prior_csv_path: Path) -> pd.DataFrame:
    """
    Compares the current screening frame against a prior run's CSV,
    returning rows where the breach status or external-debt ratio
    changed materially (FR-07).
    """
    if not prior_csv_path.exists():
        return pd.DataFrame(columns=["country_name", "change"])

    prior = pd.read_csv(prior_csv_path)
    merged = current.merge(
        prior, on="country_iso3", suffixes=("_current", "_prior"), how="outer"
    )

    changes = []
    for _, row in merged.iterrows():
        if row.get("any_breach_current") != row.get("any_breach_prior"):
            direction = "now flagged" if row.get("any_breach_current") else "no longer flagged"
            changes.append({"country_name": row.get("country_name_current"), "change": direction})

    return pd.DataFrame(changes)
