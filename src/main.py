"""
MTG Sealed EV Engine — CLI entry-point.

Estimates EV(pack) and EV(box) for DSK Play Booster Boxes
using Monte Carlo simulation + JustTCG pricing.

Environment variables
---------------------
JUSTTCG_API_KEY       (required)  Your JustTCG API key.
SIMS                  (default 2000)   Number of simulated packs.
BOOTSTRAP_ITERS       (default 2000)   Bootstrap resample count.
MISSING_PRICE_POLICY  (default "zero") zero | skip | error.
CACHE_TTL_HOURS       (default 6)      Price cache TTL.
REQS_PER_MIN          (default 10)     JustTCG rate limit.
DRY_RUN               (default "0")    Set to "1" to skip pricing (fast validation).

Usage
-----
  # Windows
  set JUSTTCG_API_KEY=your_key
  set SIMS=100
  python -m src.main

  # macOS / Linux
  JUSTTCG_API_KEY=your_key SIMS=100 python -m src.main
"""

import os
import datetime

from tqdm import trange

from src.booster.config import load_json
from src.booster.simulate import simulate_pack
from src.booster.stats import mean, stdev_sample, ci95_mean_normal
from src.booster.bootstrap import bootstrap_ci_mean
from src.booster.validate import validate_pools
from src.pricing.cache import PriceCache
from src.pricing.throttle import Throttle
from src.pricing.aggregator import price_pulls


def main() -> None:
    # ── Environment ───────────────────────────────────────────────────
    sims = int(os.environ.get("SIMS", "2000"))
    bootstrap_iters = int(os.environ.get("BOOTSTRAP_ITERS", "2000"))
    missing_policy = os.environ.get("MISSING_PRICE_POLICY", "zero")
    cache_ttl_hours = float(os.environ.get("CACHE_TTL_HOURS", "6"))
    reqs_per_min = int(os.environ.get("REQS_PER_MIN", "10"))
    dry_run = os.environ.get("DRY_RUN", "0") == "1"
    cache_only = os.environ.get("CACHE_ONLY", "0") == "1"

    cache_ttl_seconds = int(cache_ttl_hours * 3600)

    # ── Load config + catalog ─────────────────────────────────────────
    cfg = load_json("configs/dsk_play_booster.json")
    catalog = load_json("data/dsk_catalog.json")
    packs_per_box = cfg["product"]["packsPerBox"]

    # ── Validate pools (fail fast) ────────────────────────────────────
    validate_pools(catalog)

    # ── Set up pricing infra ──────────────────────────────────────────
    os.makedirs("data", exist_ok=True)
    cache = PriceCache("data/prices.sqlite")
    throttle = Throttle(per_minute=reqs_per_min)

    # ── Simulate ──────────────────────────────────────────────────────
    print(f"\n{'=' * 60}")
    print(f"  MTG Sealed EV Engine — Duskmourn Play Booster Box")
    print(f"  Simulations : {sims}")
    print(f"  Missing $   : {missing_policy}")
    print(f"  Cache TTL   : {cache_ttl_hours}h")
    print(f"  Rate limit  : {reqs_per_min} req/min")
    if dry_run:
        print(f"  Mode        : DRY RUN (pricing skipped)")
    elif cache_only:
        print(f"  Mode        : CACHE ONLY (no API calls)")
    print(f"{'=' * 60}\n")

    pack_values: list[float] = []
    for _ in trange(sims, desc="Simulating packs"):
        pulls = simulate_pack(cfg, catalog)
        if dry_run:
            v = 0.0
        else:
            v = price_pulls(
                pulls,
                cache,
                throttle,
                max_age_seconds=cache_ttl_seconds,
                missing_policy=missing_policy,
                cache_only=cache_only,
            )
        pack_values.append(v)

    # ── Statistics ────────────────────────────────────────────────────
    ev_pack = mean(pack_values)
    sd_pack = stdev_sample(pack_values)
    lo_pack_n, hi_pack_n = ci95_mean_normal(pack_values)
    lo_pack_b, hi_pack_b = bootstrap_ci_mean(pack_values, iters=bootstrap_iters)

    ev_box = ev_pack * packs_per_box
    lo_box_n = lo_pack_n * packs_per_box
    hi_box_n = hi_pack_n * packs_per_box
    lo_box_b = lo_pack_b * packs_per_box
    hi_box_b = hi_pack_b * packs_per_box

    # ── Output ────────────────────────────────────────────────────────
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n{'─' * 60}")
    print(f"  Results  ({now})")
    print(f"{'─' * 60}")
    print(f"  Simulations        : {sims}")
    print(f"  EV(pack)           : ${ev_pack:.2f}")
    print(f"    95% CI (normal)  : ${lo_pack_n:.2f} – ${hi_pack_n:.2f}")
    print(f"    95% CI (bootstrap): ${lo_pack_b:.2f} – ${hi_pack_b:.2f}")
    print(f"  SD(pack)           : ${sd_pack:.2f}")
    print()
    print(f"  EV(box, {packs_per_box} packs)  : ${ev_box:.2f}")
    print(f"    95% CI (normal)  : ${lo_box_n:.2f} – ${hi_box_n:.2f}")
    print(f"    95% CI (bootstrap): ${lo_box_b:.2f} – ${hi_box_b:.2f}")
    print(f"{'─' * 60}\n")

    cache.close()


if __name__ == "__main__":
    main()
