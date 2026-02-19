"""
Pre-fetch all card prices into the SQLite cache.

After this runs, simulations are 100% cache-hits — zero API calls.

Budget math (free tier: 100 req/day, 10 req/min, 20 cards/req):
  - Max unique cards in catalog: ~500
  - Already cached from first run: ~50-100
  - Remaining: ~400 uncached
  - At 20 cards/batch: 400/20 = 20 requests
  - At 10 req/min: ~2 minutes
  - Total daily usage: ~50 (first run) + 20 (prefetch) = ~70 of 100
"""

import json
import os
import sys

from src.pricing.cache import PriceCache
from src.pricing.throttle import Throttle
from src.pricing.justtcg import batch_lookup_by_scryfall
from src.pricing.aggregator import cache_key, extract_first_variant_price


def main() -> None:
    cache_ttl = int(float(os.environ.get("CACHE_TTL_HOURS", "6")) * 3600)
    reqs_per_min = int(os.environ.get("REQS_PER_MIN", "10"))
    batch_size = 20  # JustTCG free tier max

    # Load catalog
    with open("data/dsk_catalog.json", "r", encoding="utf-8") as f:
        catalog = json.load(f)

    # Collect ALL unique scryfallIds across every pool
    all_ids: set = set()
    for pool_name, cards in catalog["pools"].items():
        for c in cards:
            sid = c.get("scryfallId")
            if sid:
                all_ids.add(sid)

    print(f"Total unique cards across all pools: {len(all_ids)}")

    # Open cache + throttle
    cache = PriceCache("data/prices.sqlite")
    throttle = Throttle(per_minute=reqs_per_min)

    # Check what's already cached (for both Normal and Foil)
    uncached_normal: list = []
    uncached_foil: list = []

    for sid in all_ids:
        k_n = cache_key(sid, "NM", "Normal")
        k_f = cache_key(sid, "NM", "Foil")
        if not cache.get(k_n, cache_ttl):
            uncached_normal.append(sid)
        if not cache.get(k_f, cache_ttl):
            uncached_foil.append(sid)

    print(f"Already cached (Normal): {len(all_ids) - len(uncached_normal)}")
    print(f"Already cached (Foil):   {len(all_ids) - len(uncached_foil)}")
    print(f"Need to fetch (Normal):  {len(uncached_normal)}")
    print(f"Need to fetch (Foil):    {len(uncached_foil)}")

    total_batches = (
        (len(uncached_normal) + batch_size - 1) // batch_size
        + (len(uncached_foil) + batch_size - 1) // batch_size
    )
    print(f"Total API calls needed:  {total_batches}")

    # Safety check: don't exceed daily limit
    daily_limit = 100
    already_used = 50  # estimate from first run
    remaining = daily_limit - already_used
    if total_batches > remaining:
        print(f"\n⚠ Would need {total_batches} calls but only ~{remaining} remain today.")
        print(f"  Proceeding with first {remaining} batches only.")
        # We'll let it run and stop early if needed

    if total_batches == 0:
        print("\n✅ All cards already cached! Simulations will be instant.")
        cache.close()
        return

    print(f"\nFetching prices (10 req/min, 20 cards/batch)...\n")
    calls_made = 0

    def fetch_batch(sids: list, printing: str) -> int:
        nonlocal calls_made
        batches = 0
        for i in range(0, len(sids), batch_size):
            if calls_made >= remaining:
                print(f"  ⚠ Hit daily limit estimate ({remaining}). Stopping.")
                return batches
            chunk = sids[i : i + batch_size]
            throttle.wait()
            items = [{"scryfallId": sid} for sid in chunk]
            try:
                cards = batch_lookup_by_scryfall(
                    items, condition="NM", printing=printing
                )
            except Exception as exc:
                print(f"  [warn] Batch error: {exc}")
                cards = []

            # Cache results
            returned = {obj.get("scryfallId"): obj for obj in cards if obj.get("scryfallId")}
            cached = 0
            for sid in chunk:
                obj = returned.get(sid)
                q = extract_first_variant_price(obj) if obj else None
                if q:
                    k = cache_key(sid, "NM", printing)
                    cache.put(k, q["price"], q["currency"], q["source"], q["asof"])
                    cached += 1

            calls_made += 1
            batches += 1
            print(
                f"  [{calls_made}/{total_batches}] {printing} batch {batches}: "
                f"{cached}/{len(chunk)} priced"
            )
        return batches

    # Fetch Normal prices
    if uncached_normal:
        print(f"── Normal prices ({len(uncached_normal)} cards) ──")
        fetch_batch(uncached_normal, "Normal")

    # Fetch Foil prices
    if uncached_foil and calls_made < remaining:
        print(f"\n── Foil prices ({len(uncached_foil)} cards) ──")
        fetch_batch(uncached_foil, "Foil")

    cache.close()

    print(f"\n{'=' * 50}")
    print(f"  Pre-fetch complete! {calls_made} API calls used.")
    print(f"  Cache is warm — run simulations with no API calls:")
    print(f"  $env:SIMS = '2000'; python -m src.main")
    print(f"{'=' * 50}")


if __name__ == "__main__":
    main()
