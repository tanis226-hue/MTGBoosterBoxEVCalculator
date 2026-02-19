# MTG Sealed EV Engine (MVP)

Estimate the expected value (EV) of a **Duskmourn: House of Horror** Play Booster Box (36 packs) using Monte Carlo simulation and real-time singles pricing from JustTCG.

## Features

- **Monte Carlo simulation** of Pack openings with official slot probabilities
- **JustTCG pricing** with batching (20/request), SQLite caching, and rate limiting
- **Scryfall-based catalog builder** with overrides for special subsets
- **Confidence intervals**: Normal approximation + Bootstrap (2 000 resamples)
- **Configurable** missing-price policy: `zero` | `skip` | `error`

---

## Prerequisites

- Python 3.11+
- A [JustTCG](https://justtcg.com) API key

## Install

```bash
pip install -r requirements.txt
```

---

## Environment Variables

| Variable               | Default  | Description                        |
|------------------------|----------|------------------------------------|
| `JUSTTCG_API_KEY`      | *(req)*  | Your JustTCG API key               |
| `SIMS`                 | `2000`   | Number of simulated packs          |
| `BOOTSTRAP_ITERS`      | `2000`   | Bootstrap resample iterations      |
| `MISSING_PRICE_POLICY` | `zero`   | `zero` / `skip` / `error`          |
| `CACHE_TTL_HOURS`      | `6`      | Price cache time-to-live (hours)   |
| `REQS_PER_MIN`         | `10`     | JustTCG rate limit (requests/min)  |

---

## Workflow

### 1. Set up overrides (one-time per set)

Edit `src/catalog/overrides.dsk.json` with Scryfall IDs for:
- **Special Guests** (10 IDs from SPG)
- **Booster Fun** rares / mythics / uncommons / commons
- **Lurking Evil** rares / mythics / uncommons / commons
- **Land subsets**: full-art manor basics (5), common dual lands (10)
- **Collector-only exclusions** (optional)

#### Helper: Resolve card names → Scryfall IDs

Create `src/catalog/resolve_input.json`:
```json
[
  { "name": "Card Name Here", "set": "DSK" },
  { "set": "DSK", "collectorNumber": "145" }
]
```

Run:
```bash
python -m src.catalog.resolve_ids
```

Output appears in `data/resolve_output.json` — copy the `scryfallId` values into the overrides file.

### 2. Lint overrides

```bash
python -m src.catalog.lint_overrides
```

Checks for: invalid UUIDs, duplicates, unexpected counts.

### 3. Build the catalog

```bash
python -m src.catalog.build_dsk_catalog
```

Fetches all DSK cards from Scryfall, applies overrides, outputs:
- `data/dsk_cards.json` — normalized card list
- `data/dsk_catalog.json` — pool membership for the simulator

### 4. Run EV simulation

```bash
# Windows
set JUSTTCG_API_KEY=your_key
set SIMS=100
python -m src.main

# macOS / Linux
JUSTTCG_API_KEY=your_key SIMS=100 python -m src.main
```

Start with low `SIMS` (e.g., 100) to warm the price cache, then increase for tighter CIs.

---

## Key Assumptions (MVP)

- **Condition**: Near Mint (NM) only
- **Finishes**: Normal + Traditional Foil
- **Common slots**: 6 fixed + 50% chance of a 7th (Wizards' "6–7 commons")
- **Special Guests**: 1 in 64 packs, non-foil, replaces a common — excluded from wildcard/foil slots
- **Rare slot weights**: main rares 75%, main mythics 12.6%, Booster Fun rares 8.2%, Booster Fun mythics 1.4%, Lurking Evil rares 2.5%, Lurking Evil mythics 0.3%
- **Land odds**: manor basics 13.3%/3.3% (NF/F), regular basics 26.7%/6.7%, common duals 40%/10%
- **Prices cached** in `data/prices.sqlite` with configurable TTL

---

## Next Steps

- Add secondary pricing providers (Scryfall, MTGJSON) → compute "lowest across sources"
- Replace simplified common-slot model with empirical distribution
- Validate subset membership programmatically against Wizards' article
- Add `--seed` option for deterministic simulations
- Multi-set support
- Web dashboard / historical EV tracking
