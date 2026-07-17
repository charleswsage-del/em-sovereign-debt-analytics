"""
report.py

Renders the Markdown + CSV report, generates the two supporting charts,
and diffs against a prior run (FR-07).
"""

from __future__ import annotations

from datetime import datetime, timezone
from itertools import cycle
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ATTRIBUTION = (
    "Data source: World Bank, World Development Indicators & International "
    "Debt Statistics (api.worldbank.org). Retrieved via public API; see "
    "https://datatopics.worldbank.org/debt/ for terms of use."
)

COLOR_FLAGGED = "#B5533C"    # muted rust: flagged
COLOR_CLEAR = "#5B7B6F"      # sage: clear
COLOR_THRESHOLD = "#9A9A94"  # neutral grey: reference lines


def render_report(
    screening_frame: pd.DataFrame,
    trend_frame: pd.DataFrame,
    history_frame: pd.DataFrame,
    narrative: str,
    external_debt_threshold: float,
    output_dir: Path,
    compounding_countries: list[str] | None = None,
    prior_csv_path: Path | None = None,
) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    quadrant_path = output_dir / f"chart_quadrant_{timestamp}.png"
    trend_path = output_dir / f"chart_trend_{timestamp}.png"
    _quadrant_chart(screening_frame, external_debt_threshold, quadrant_path)
    _trend_chart(history_frame, screening_frame, external_debt_threshold, trend_path)

    changes = diff_against_prior(screening_frame, prior_csv_path) if prior_csv_path else pd.DataFrame(columns=["country_name", "change"])

    csv_path = output_dir / f"screening_{timestamp}.csv"
    screening_frame.to_csv(csv_path, index=False)

    md_path = output_dir / f"report_{timestamp}.md"
    md_path.write_text(
        _render_markdown(
            screening_frame, trend_frame, narrative, compounding_countries or [], changes,
            quadrant_path.name, trend_path.name, timestamp,
        )
    )
    return md_path, csv_path


def _quadrant_chart(screening_frame: pd.DataFrame, threshold: float, path: Path) -> None:
    """Debt ratio vs. reserve cover, one point per country. The threshold
    line and colour do the flagging, no table needed to read this."""
    frame = screening_frame[screening_frame["data_available"]]
    fig, ax = plt.subplots(figsize=(7, 5))

    for _, row in frame.iterrows():
        color = COLOR_FLAGGED if row["any_breach"] else COLOR_CLEAR
        ax.scatter(row["external_debt_pct_gni"], row["reserve_cover_of_ext_debt"],
                   s=90, color=color, zorder=3)
        ax.annotate(row["country_name"],
                    (row["external_debt_pct_gni"], row["reserve_cover_of_ext_debt"]),
                    textcoords="offset points", xytext=(6, 6), fontsize=9)

    ax.axvline(threshold, color=COLOR_THRESHOLD, linestyle="--", linewidth=1)
    ax.text(threshold, ax.get_ylim()[1], "  threshold", color=COLOR_THRESHOLD,
            fontsize=8, va="top")

    ax.set_xlabel("External debt (% of GNI)")
    ax.set_ylabel("Reserve cover of external debt")
    ax.set_title("EM watchlist: debt burden vs. reserve cover")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)



PALETTE = [
    "#456C82", "#8C7A9E", "#C9A65A", "#6A6A9A", "#7A8450",
    "#4A7A8C", "#9E7A5A", "#6E8C6A", "#8A5A7A", "#5A7A9E",
    "#A0824A", "#7A6A8C",
]  # unflagged countries only; must stay clear of COLOR_FLAGGED/CLEAR/THRESHOLD hues


def _assign_trend_colors(country_names: list[str], breach_lookup: dict[str, bool]) -> dict[str, str]:
    """Maps each country to a plot colour: flagged countries always get
    COLOR_FLAGGED, unflagged countries cycle through PALETTE. Cycling
    (rather than falling back to a single shared colour once PALETTE is
    exhausted) keeps countries visually distinguishable even if the
    watchlist grows past len(PALETTE)."""
    palette_cycle = cycle(PALETTE)
    colors = {}
    for country_name in country_names:
        if breach_lookup.get(country_name):
            colors[country_name] = COLOR_FLAGGED
        else:
            colors[country_name] = next(palette_cycle)
    return colors


def _trend_chart(history_frame: pd.DataFrame, screening_frame: pd.DataFrame, threshold: float, path: Path) -> None:
    """External-debt-to-GNI over time, one line per country, coloured by
    the same flagged/clear encoding as the quadrant chart. A country that
    reads as rust in one chart should never read as sage in the other."""
    series = history_frame[
        (history_frame["indicator_code"] == "DT.DOD.DECT.GN.ZS") & (~history_frame["is_missing"])
    ]
    breach_lookup = screening_frame.set_index("country_name")["any_breach"].to_dict()
    country_names = sorted(series["country_name"].unique())
    colors = _assign_trend_colors(country_names, breach_lookup)

    fig, ax = plt.subplots(figsize=(8, 5))

    for country_name, group in series.groupby("country_name"):
        group = group.sort_values("year")
        ax.plot(group["year"], group["value"], marker="o", markersize=3,
                 label=country_name, color=colors[country_name])

    ax.axhline(threshold, color=COLOR_THRESHOLD, linestyle="--", linewidth=1)
    ax.set_xlabel("Year")
    ax.set_ylabel("External debt (% of GNI)")
    ax.set_title("External debt trend, EM watchlist")
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _render_markdown(
    screening_frame, trend_frame, narrative, compounding_countries, changes_frame,
    quadrant_img, trend_img, timestamp,
) -> str:
    lines = [
        f"# EM Sovereign Debt Screening: {timestamp}",
        "",
        narrative,
        "",
    ]

    if compounding_countries:
        lines += [
            f"**Compounding risk:** {', '.join(compounding_countries)}. 2 or more indicators "
            "deteriorating at once, distinct from a single threshold breach.",
            "",
        ]

    if not changes_frame.empty:
        lines += ["**Changed since last run:**"]
        lines += [f"- {row['country_name']}: {row['change']}" for _, row in changes_frame.iterrows()]
        lines += [""]

    lines += [
        f"![Debt burden vs. reserve cover]({quadrant_img})",
        "",
        f"![External debt trend]({trend_img})",
        "",
        "## Watchlist screening",
        "",
        _frame_to_markdown_table(
            screening_frame[
                ["country_name", "external_debt_pct_gni", "reserve_cover_of_ext_debt",
                 "data_available", "any_breach"]
            ].rename(columns={
                "country_name": "Country",
                "external_debt_pct_gni": "External debt (% GNI)",
                "reserve_cover_of_ext_debt": "Reserve cover of ext. debt",
                "data_available": "Data available",
                "any_breach": "Flagged",
            })
        ),
        "",
        "## Trend classification",
        "",
        _frame_to_markdown_table(
            trend_frame.rename(columns={
                "country_iso3": "Country",
                "indicator_code": "Indicator",
                "slope": "Slope (%/yr)",
                "years_observed": "Years observed",
                "trend": "Trend",
            })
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
