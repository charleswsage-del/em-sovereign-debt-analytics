"""
insights.py

Optional narrative summary via the Claude API. Additive only (FR-06):
a `--no-ai` run must produce a full numeric report without this module.
Sends aggregated screening output only, never raw per-country payloads.
"""

from __future__ import annotations

import os

DEFAULT_MODEL = "claude-sonnet-5"
MAX_NARRATIVE_WORDS = 60  # a headline, not a paragraph: the charts carry the story


def build_narrative(screening_frame, trend_frame, model: str | None = None) -> str:
    """
    Builds a plain-English summary covering only countries with a
    threshold breach or a trend-status change. Returns a fallback string
    (not an exception) if the API call fails or no API key is
    configured, so report generation never hard-depends on this step.
    """
    try:
        import anthropic
    except ImportError:
        return _fallback_message("the anthropic package is not installed")

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return _fallback_message("no ANTHROPIC_API_KEY is configured")

    flagged = screening_frame[screening_frame["any_breach"]]
    changed = trend_frame[trend_frame["trend"].isin(["deteriorating", "improving"])]

    if flagged.empty and changed.empty:
        return "No countries on the watchlist breached a configured threshold or showed a material trend change this run."

    summary_input = _build_summary_input(flagged, changed)
    model_name = model or os.environ.get("LGT_ANALYSIS_MODEL", DEFAULT_MODEL)

    try:
        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model=model_name,
            max_tokens=400,
            messages=[
                {
                    "role": "user",
                    "content": (
                        "One-sentence headline for an investment committee pack, "
                        f"max {MAX_NARRATIVE_WORDS} words. The charts already show the "
                        "detail. State only the single most important change, using only "
                        "the figures below. No causal speculation, no buy/sell recommendation."
                        "\n\n" + summary_input
                    ),
                }
            ],
        )
        return response.content[0].text.strip()
    except Exception as exc:  # noqa: BLE001 - narrative failures must never break the report
        return _fallback_message(f"narrative generation failed ({exc})")


def _build_summary_input(flagged, changed) -> str:
    lines = ["Threshold breaches:"]
    if flagged.empty:
        lines.append("- none")
    else:
        for _, row in flagged.iterrows():
            lines.append(
                f"- {row['country_name']}: external debt {row.get('external_debt_pct_gni'):.1f}% of GNI"
            )

    lines.append("\nTrend changes:")
    if changed.empty:
        lines.append("- none")
    else:
        for _, row in changed.iterrows():
            lines.append(
                f"- {row['country_iso3']} / {row['indicator_code']}: {row['trend']} ({row['slope']}%/yr)"
            )

    return "\n".join(lines)


def _fallback_message(reason: str) -> str:
    return f"Narrative summary unavailable this run ({reason}). Numeric screening results below are unaffected."
