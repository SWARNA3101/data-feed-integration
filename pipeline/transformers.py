"""
transformers.py

Normalizes each source's own shape into ONE common internal record format:

    {source, domain, metric, value, unit, observed_at}

This common schema is the core of "reusability across business domains" —
the reporting layer only ever needs to understand this one shape, no matter
how many new sources get added later.

Add a new source = add a new `transform_<source>()` function + register it
in TRANSFORMER_REGISTRY. Nothing else in the pipeline changes.
"""

from typing import List, Dict, Any


def transform_weather(source_name: str, domain: str, data: dict) -> List[Dict[str, Any]]:
    observed_at = data["observed_at"]
    return [
        {"source": source_name, "domain": domain, "metric": "temperature", "value": data["temperature_c"], "unit": "celsius", "observed_at": observed_at},
        {"source": source_name, "domain": domain, "metric": "humidity", "value": data["humidity_pct"], "unit": "percent", "observed_at": observed_at},
        {"source": source_name, "domain": domain, "metric": "wind_speed", "value": data["wind_speed_kmh"], "unit": "km/h", "observed_at": observed_at},
    ]


def transform_forex(source_name: str, domain: str, data: dict) -> List[Dict[str, Any]]:
    records = []
    for currency, rate in data["rates"].items():
        records.append({
            "source": source_name,
            "domain": domain,
            "metric": f"{data['base']}_to_{currency}",
            "value": rate,
            "unit": "exchange_rate",
            "observed_at": data["date"],
        })
    return records


def transform_crypto(source_name: str, domain: str, data: dict) -> List[Dict[str, Any]]:
    records = []
    for coin, price_map in data["prices"].items():
        for currency, price in price_map.items():
            # Currency goes in the metric name, not just `unit` — otherwise
            # the report's groupby (source, domain, metric) averages USD and
            # INR prices for the same coin together, which is meaningless
            # since 1 BTC in INR is a ~85x bigger number than in USD.
            records.append({
                "source": source_name,
                "domain": domain,
                "metric": f"{coin}_price_{currency}",
                "value": price,
                "unit": currency,
                "observed_at": None,  # CoinGecko simple/price has no per-call timestamp
            })
    return records


TRANSFORMER_REGISTRY = {
    "weather": transform_weather,
    "forex": transform_forex,
    "crypto": transform_crypto,
}
