"""
load_data.py

Retrieves raw indicator data from the World Bank Indicators API
(https://api.worldbank.org/v2) for a configured watchlist of countries.

The API returns a two-element JSON array: [metadata, records]. Most bugs
in code that talks to this API come from expecting a flat record list at
the root; see tests/fixtures/worldbank_sample_response.json for a real
captured response and tests/test_pipeline.py for a regression test on
this exact shape.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import requests

logger = logging.getLogger(__name__)

BASE_URL = "https://api.worldbank.org/v2"
DEFAULT_TIMEOUT = 20
DEFAULT_RETRIES = 2


@dataclass
class IndicatorFetchResult:
    country_iso3: str
    indicator_code: str
    records: list[dict]
    error: str | None = None


def fetch_indicator(
    country_iso3_list: list[str],
    indicator_code: str,
    years_of_history: int = 8,
    timeout: int = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
) -> list[IndicatorFetchResult]:
    """
    Fetch one indicator for a list of countries in a single API call
    (the API supports semicolon-separated country codes natively).

    Returns one IndicatorFetchResult per country so that a malformed or
    missing entry for one country doesn't blank out the others
    (NFR-03: partial failure isolation).
    """
    countries_param = ";".join(c.lower() for c in country_iso3_list)
    url = f"{BASE_URL}/country/{countries_param}/indicator/{indicator_code}"
    # mrnev = most recent *non-empty* values. Plain mrv can burn a slot on a
    # null forecast-year row (e.g. next year, not yet reported) and quietly
    # return fewer usable data points than requested.
    params = {"format": "json", "per_page": 1000, "mrnev": years_of_history}

    last_error = None
    for attempt in range(retries + 1):
        try:
            response = requests.get(url, params=params, timeout=timeout)
            response.raise_for_status()
            payload = response.json()
            return _split_by_country(payload, country_iso3_list, indicator_code)
        except (requests.RequestException, ValueError) as exc:
            last_error = str(exc)
            logger.warning(
                "Attempt %d/%d failed for indicator %s: %s",
                attempt + 1,
                retries + 1,
                indicator_code,
                last_error,
            )
            time.sleep(1.5 * (attempt + 1))

    # Every country reported as unavailable for this run, rather than
    # the run silently omitting the indicator (FR-05).
    return [
        IndicatorFetchResult(
            country_iso3=c, indicator_code=indicator_code, records=[], error=last_error
        )
        for c in country_iso3_list
    ]


def _split_by_country(
    payload, requested_countries: list[str], indicator_code: str
) -> list[IndicatorFetchResult]:
    """
    Parses the World Bank API's [metadata, records] structure and splits
    the flat record list back out by country, so downstream code can
    reason about one country at a time.
    """
    if not isinstance(payload, list) or len(payload) < 2 or payload[1] is None:
        return [
            IndicatorFetchResult(
                country_iso3=c,
                indicator_code=indicator_code,
                records=[],
                error="empty or malformed API response",
            )
            for c in requested_countries
        ]

    records = payload[1]
    by_country: dict[str, list[dict]] = {c: [] for c in requested_countries}

    for record in records:
        iso3 = record.get("countryiso3code", "").upper()
        if iso3 in by_country:
            by_country[iso3].append(record)

    results = []
    for country in requested_countries:
        country_records = by_country.get(country, [])
        error = None if country_records else "no data returned for this country/indicator"
        results.append(
            IndicatorFetchResult(
                country_iso3=country,
                indicator_code=indicator_code,
                records=country_records,
                error=error,
            )
        )
    return results
