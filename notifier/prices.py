"""Price providers.

Every provider returns rupees per gram for gold and silver:
    {"gold": 7123.45, "silver": 89.12}

To add another source, write a function with the same shape and add it
to PROVIDERS at the bottom. Then set `prices.provider` in config.yaml.
"""
from __future__ import annotations

import os

import requests

GRAMS_PER_TROY_OUNCE = 31.1034768
TIMEOUT = 20
HEADERS = {"User-Agent": "gold-rate-notifier/1.0"}


class PriceError(RuntimeError):
    pass


def _get_json(url: str, **kwargs) -> dict:
    resp = requests.get(url, timeout=TIMEOUT, headers=HEADERS, **kwargs)
    resp.raise_for_status()
    return resp.json()


def usd_to_inr() -> float:
    """Today's USD->INR rate from free, key-less sources."""
    try:
        data = _get_json("https://open.er-api.com/v6/latest/USD")
        rate = float(data["rates"]["INR"])
        if rate > 0:
            return rate
    except Exception:  # noqa: BLE001 - try the next source
        pass
    data = _get_json("https://api.frankfurter.app/latest", params={"from": "USD", "to": "INR"})
    return float(data["rates"]["INR"])


def _gold_api_per_ounce_inr(symbol: str, fx: dict) -> float:
    """Price per troy ounce in INR from gold-api.com.

    Tries the INR endpoint first; if that is unavailable, converts the
    USD price with a free exchange-rate source.
    """
    base = "https://api.gold-api.com/price"
    try:
        data = _get_json(f"{base}/{symbol}/INR")
        if str(data.get("currency", "")).upper() == "INR" and float(data["price"]) > 0:
            return float(data["price"])
    except Exception:  # noqa: BLE001 - fall back to USD + conversion
        pass
    data = _get_json(f"{base}/{symbol}")
    if "rate" not in fx:
        fx["rate"] = usd_to_inr()
    return float(data["price"]) * fx["rate"]


def fetch_gold_api() -> dict:
    """gold-api.com - free, no API key."""
    fx: dict = {}
    return {
        "gold": _gold_api_per_ounce_inr("XAU", fx) / GRAMS_PER_TROY_OUNCE,
        "silver": _gold_api_per_ounce_inr("XAG", fx) / GRAMS_PER_TROY_OUNCE,
    }


def fetch_metals_dev() -> dict:
    """metals.dev - needs METALS_API_KEY. One call returns both metals."""
    key = os.environ.get("METALS_API_KEY", "").strip()
    if not key:
        raise PriceError("metals-dev needs the METALS_API_KEY secret")
    data = _get_json(
        "https://api.metals.dev/v1/latest",
        params={"api_key": key, "currency": "INR", "unit": "g"},
    )
    if data.get("status") != "success":
        raise PriceError(f"metals.dev error: {data.get('error_message') or data}")
    metals = data["metals"]
    return {"gold": float(metals["gold"]), "silver": float(metals["silver"])}


PROVIDERS = {
    "gold-api": fetch_gold_api,
    "metals-dev": fetch_metals_dev,
}


def fetch_prices(config: dict) -> dict:
    """Prices in INR per gram, with the optional India premium added."""
    name = config["prices"]["provider"]
    if name not in PROVIDERS:
        raise PriceError(f"Unknown provider '{name}'. Choose one of: {', '.join(PROVIDERS)}")
    prices = PROVIDERS[name]()
    for metal, value in prices.items():
        if not value or value <= 0:
            raise PriceError(f"{name} returned a bad {metal} price: {value!r}")
    premium = float(config["prices"].get("india_premium_percent") or 0)
    factor = 1 + premium / 100
    return {metal: round(value * factor, 4) for metal, value in prices.items()}
