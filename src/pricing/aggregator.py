"""
Pricing helpers:
  - cache_key()             — build canonical cache key
  - extract_first_variant_price() — pull price from JustTCG card object
  - handle_missing_price()  — enforce missing-price policy
  - price_pulls()           — batch-price a list of (scryfallId, printing) tuples
"""

import time
from typing import Optional, Dict, Any, List, Tuple

from src.pricing.cache import PriceCache
from src.pricing.throttle import Throttle
from src.pricing.justtcg import batch_lookup_by_scryfall


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------

def cache_key(scryfall_id: str, condition: str, printing: str) -> str:
    """Canonical cache key: provider|id|condition|printing."""
    return f"justtcg|{scryfall_id}|{condition}|{printing}"


def extract_first_variant_price(
    card_obj: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Pull the first variant price from a JustTCG card response object."""
    variants = card_obj.get("variants") or []
    if not variants:
        return None
    v = variants[0]
    price = v.get("price")
    if price is None:
        return None
    return {
        "price": float(price),
        "currency": "USD",
        "asof": int(v.get("lastUpdated") or int(time.time())),
        "source": "justtcg",
    }


def handle_missing_price(policy: str, scryfall_id: str, printing: str) -> float:
    """
    Apply a missing-price policy.

    Parameters
    ----------
    policy : str
        ``"zero"`` — treat as $0.00.
        ``"skip"`` — return 0.0 (caller doesn't add value).
        ``"error"`` — raise RuntimeError.

    Returns
    -------
    float
        The value to add (0.0 for zero/skip; raises for error).
    """
    if policy == "error":
        raise RuntimeError(
            f"Missing price for scryfallId={scryfall_id} printing={printing} "
            f"(policy=error). Set MISSING_PRICE_POLICY=zero or skip to continue."
        )
    # Both "zero" and "skip" contribute $0 in the MVP
    return 0.0


# ----------------------------------------------------------------------
# Main pricing entry-point
# ----------------------------------------------------------------------

def price_pulls(
    pulls: List[Tuple[str, str]],
    cache: PriceCache,
    throttle: Throttle,
    max_age_seconds: int = 6 * 3600,
    missing_policy: str = "zero",
    batch_size: int = 20,
    cache_only: bool = False,
) -> float:
    """
    Price a list of (scryfallId, printing) pairs.

    1. Check cache first.
    2. Batch-fetch uncached items from JustTCG (respecting rate limits).
       Skipped entirely when ``cache_only=True``.
    3. Apply missing-price policy for cards with no price found.

    Returns total value in USD.
    """
    total = 0.0
    need: List[Tuple[str, str]] = []

    # ---- cache lookup ------------------------------------------------
    for sid, printing in pulls:
        k = cache_key(sid, "NM", printing)
        hit = cache.get(k, max_age_seconds)
        if hit:
            total += hit["price"]
        else:
            need.append((sid, printing))

    # ---- if cache-only, apply missing policy to all uncached ----------
    if cache_only:
        for sid, printing in need:
            total += handle_missing_price(missing_policy, sid, printing)
        return total

    # ---- batch fetch missing (grouped by printing) -------------------
    for printing_group in ("Normal", "Foil"):
        batch = [sid for sid, p in need if p == printing_group]
        for i in range(0, len(batch), batch_size):
            chunk = batch[i : i + batch_size]
            if not chunk:
                continue
            throttle.wait()
            items = [{"scryfallId": sid} for sid in chunk]
            try:
                cards = batch_lookup_by_scryfall(
                    items, condition="NM", printing=printing_group
                )
            except Exception as exc:
                print(f"  [warn] JustTCG batch error: {exc}")
                cards = []

            # Index returned cards by scryfallId for matching
            returned: Dict[str, Dict[str, Any]] = {}
            for obj in cards:
                sid_ret = obj.get("scryfallId")
                if sid_ret:
                    returned[sid_ret] = obj

            for sid in chunk:
                obj = returned.get(sid)
                q = extract_first_variant_price(obj) if obj else None
                if q:
                    k = cache_key(sid, "NM", printing_group)
                    cache.put(k, q["price"], q["currency"], q["source"], q["asof"])
                    total += q["price"]
                else:
                    total += handle_missing_price(missing_policy, sid, printing_group)

    return total
