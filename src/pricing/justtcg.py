"""
JustTCG API client — batch card lookups via POST /v1/cards.

Free-tier limits:
  - 1 000 requests / month
  - 100 requests / day
  - 10 requests / minute
  - 20 cards per batch request

Requires JUSTTCG_API_KEY environment variable.
"""

import os
import requests
from typing import List, Dict, Any

BASE_URL = "https://api.justtcg.com/v1"


def _headers() -> Dict[str, str]:
    """Build HTTP headers with the API key."""
    api_key = os.environ.get("JUSTTCG_API_KEY") or os.environ.get("JUSTTCG_APIKEY")
    if not api_key:
        raise RuntimeError(
            "Set the JUSTTCG_API_KEY environment variable to your JustTCG API key."
        )
    return {
        "X-API-Key": api_key,
        "Content-Type": "application/json",
    }


def batch_lookup_by_scryfall(
    items: List[Dict[str, Any]],
    condition: str = "NM",
    printing: str = "Normal",
) -> List[Dict[str, Any]]:
    """
    Send a batch POST to /v1/cards.

    Parameters
    ----------
    items : list of dicts
        Each dict must contain ``scryfallId``.  Max 20 on the free tier.
    condition : str
        Card condition, e.g. ``"NM"``.
    printing : str
        ``"Normal"`` or ``"Foil"``.

    Returns
    -------
    list of card objects returned by JustTCG.
    """
    body = [
        {
            "scryfallId": it["scryfallId"],
            "condition": condition,
            "printing": printing,
        }
        for it in items
    ]

    resp = requests.post(
        f"{BASE_URL}/cards",
        headers=_headers(),
        json=body,
        timeout=30,
    )
    data = resp.json()
    if resp.status_code != 200:
        raise RuntimeError(f"JustTCG error {resp.status_code}: {data}")
    return data.get("data", [])
