"""
main.py

CLI entry point. Orchestrates load_data -> clean_data -> analyze ->
insights -> report.

Usage:
    python main.py                      # full run, with narrative
    python main.py --no-ai              # numeric report only
    python main.py --watchlist BRA,MEX  # override the config watchlist
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import yaml

import analyze
import clean_data
import load_data
import report
from insights import build_narrative

CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "processed"
LATEST_CSV_PATH = OUTPUT_DIR / "latest_screening.csv"


def load_config(path: Path = CONFIG_PATH) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def parse_args():
    parser = argparse.ArgumentParser(description="EM sovereign debt screening pipeline")
    parser.add_argument("--no-ai", action="store_true", help="Skip narrative generation")
    parser.add_argument("--watchlist", type=str, default=None, help="Comma-separated ISO-3 codes, overrides config.yaml")
    return parser.parse_args()


def run(no_ai: bool = False, watchlist_override: str | None = None) -> Path:
    config = load_config()
    watchlist = (
        [c.strip().upper() for c in watchlist_override.split(",")]
        if watchlist_override else config["watchlist"]
    )
    indicators = config["indicators"]
    years_of_history = config["trend"]["years_of_history"]

    print(f"Running screening for {len(watchlist)} countries: {', '.join(watchlist)}")

    all_results = []
    for label, indicator_code in indicators.items():
        print(f"  fetching {label} ({indicator_code})...")
        all_results.extend(
            load_data.fetch_indicator(watchlist, indicator_code, years_of_history=years_of_history)
        )

    tidy = clean_data.to_tidy_frame(all_results)
    missing_count = tidy["is_missing"].sum()
    if missing_count:
        print(f"  note: {missing_count} country/indicator rows missing data, see report for detail")

    latest = clean_data.latest_non_missing(tidy)

    threshold = config["thresholds"]["external_debt_pct_gni_flag"]
    reserve_min = config["thresholds"].get("reserve_cover_min_ratio")
    screening = analyze.screen_watchlist(latest, threshold, reserve_min)
    trends = analyze.classify_trend(tidy, slope_threshold=config["trend"]["slope_threshold_pct_per_year"])
    compounding = analyze.compounding_risk_countries(trends)
    if compounding:
        print(f"  compounding risk (2+ indicators deteriorating): {', '.join(compounding)}")

    if no_ai:
        narrative = "Narrative generation skipped (--no-ai). Numeric results below are unaffected."
    else:
        narrative = build_narrative(screening, trends, model=config["narrative"]["model"])

    prior_csv = LATEST_CSV_PATH if LATEST_CSV_PATH.exists() else None
    md_path, csv_path = report.render_report(
        screening, trends, tidy, narrative, threshold, OUTPUT_DIR,
        compounding_countries=compounding, prior_csv_path=prior_csv,
    )
    shutil.copy(csv_path, LATEST_CSV_PATH)  # baseline for the next run's diff

    print(f"Report written to {md_path}")
    print(f"CSV export written to {csv_path}")
    return md_path


if __name__ == "__main__":
    args = parse_args()
    try:
        run(no_ai=args.no_ai, watchlist_override=args.watchlist)
    except Exception as exc:  # noqa: BLE001
        print(f"Pipeline failed: {exc}", file=sys.stderr)
        sys.exit(1)
