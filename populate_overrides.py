"""
Auto-populate overrides.dsk.json using Scryfall queries.

This queries Scryfall for DSK special subsets and builds the overrides file.
"""

import json
import time
import requests
import os

SCRYFALL = "https://api.scryfall.com"
SLEEP = 0.12


def search(q, include_extras=True):
    params = {"q": q}
    if include_extras:
        params["include_extras"] = "true"
    cards = []
    r = requests.get(f"{SCRYFALL}/cards/search", params=params, timeout=60)
    if r.status_code != 200:
        print(f"  Query '{q}' returned {r.status_code}")
        return []
    data = r.json()
    while True:
        cards.extend(data.get("data", []))
        if not data.get("has_more"):
            break
        time.sleep(SLEEP)
        data = requests.get(data["next_page"], timeout=60).json()
    time.sleep(SLEEP)
    return cards


def ids(cards):
    return [c["id"] for c in cards]


def show(label, cards):
    print(f"\n{label} ({len(cards)} cards):")
    for c in cards:
        cn = c.get("collector_number", "?")
        name = c.get("name", "?")
        r = c.get("rarity", "?")
        fe = c.get("frame_effects", [])
        pt = c.get("promo_types", [])
        print(f"  {cn:>5} | {r:>8} | fe={fe} pt={pt} | {name}")


print("Querying Scryfall for DSK special subsets...\n")

# ── 1. Full-art Manor Basics ─────────────────────────────────────────
# These are the full-art basic lands in DSK (collector numbers 272-276)
manor_basics = search("e:dsk t:basic is:full_art lang:en -is:digital")
show("Full-art Manor Basics", manor_basics)

# ── 2. Common Dual Lands ─────────────────────────────────────────────
# Common nonbasic lands in DSK (tap lands / gainlands)
all_common_lands = search("e:dsk r:common t:land -t:basic lang:en -is:digital")
# Exclude Terramorphic Expanse (it's not a dual land, it's colorless utility)
common_duals = [c for c in all_common_lands if "Terramorphic" not in c.get("name", "")]
show("Common Dual Lands", common_duals)

# ── 3. Special Guests (SPG set) ──────────────────────────────────────
# DSK Special Guests are SPG cards #64-73 (10 cards for DSK)
spg_all = search("e:spg lang:en -is:digital")
# DSK-era SPG cards are numbered 64-73
dsk_spg = [c for c in spg_all if c.get("collector_number", "0").isdigit() 
           and 64 <= int(c.get("collector_number", "0")) <= 73]
if not dsk_spg:
    # Fallback: take the first 10 from around that range
    dsk_spg = sorted([c for c in spg_all if c.get("collector_number", "0").isdigit()],
                     key=lambda c: int(c["collector_number"]))
    # Try to identify DSK-era ones
    print(f"  (Full SPG set has {len(spg_all)} cards, trying to identify DSK subset)")
show("DSK Special Guests", dsk_spg)

# ── 4. Booster Fun variants ──────────────────────────────────────────
# In DSK, Booster Fun includes: borderless, paranormal frame, mirror monster, 
# double exposure treatments. These are separate printings in Scryfall
# with promo_types like "boosterfun"
bf_candidates = search('e:dsk is:boosterfun lang:en -is:digital')
show("Booster Fun candidates (is:boosterfun)", bf_candidates)

# Also try frame:showcase
showcase = search('e:dsk frame:showcase lang:en -is:digital')
show("Showcase frame cards", showcase)

# Also try borderless
borderless = search('e:dsk is:borderless lang:en -is:digital')
show("Borderless cards", borderless)

# Extended art
extart = search('e:dsk is:extendedart lang:en -is:digital')
show("Extended art cards", extart)

# Combine all Booster Fun candidates (deduplicate by ID)
bf_ids_seen = set()
all_bf = []
for c in bf_candidates + showcase + borderless + extart:
    if c["id"] not in bf_ids_seen:
        bf_ids_seen.add(c["id"])
        all_bf.append(c)

# Exclude basic lands from Booster Fun
all_bf = [c for c in all_bf if "Basic" not in (c.get("type_line") or "")]

bf_rares = [c for c in all_bf if c.get("rarity") == "rare"]
bf_mythics = [c for c in all_bf if c.get("rarity") == "mythic"]
bf_uncommons = [c for c in all_bf if c.get("rarity") == "uncommon"]
bf_commons = [c for c in all_bf if c.get("rarity") == "common"]

print(f"\nBooster Fun totals: R={len(bf_rares)}, M={len(bf_mythics)}, U={len(bf_uncommons)}, C={len(bf_commons)}")

# ── 5. Lurking Evil ──────────────────────────────────────────────────
# Lurking Evil cards have the "inverted" frame effect in Scryfall
lurking = search('e:dsk frame:inverted lang:en -is:digital')
if not lurking:
    lurking = search('e:dsk fo:"Lurking Evil" lang:en -is:digital')
show("Lurking Evil cards (frame:inverted)", lurking)

le_rares = [c for c in lurking if c.get("rarity") == "rare"]
le_mythics = [c for c in lurking if c.get("rarity") == "mythic"]
le_uncommons = [c for c in lurking if c.get("rarity") == "uncommon"]
le_commons = [c for c in lurking if c.get("rarity") == "common"]

print(f"\nLurking Evil totals: R={len(le_rares)}, M={len(le_mythics)}, U={len(le_uncommons)}, C={len(le_commons)}")

# ── 6. Collector-only exclusions ──────────────────────────────────────
# Extended art cards are typically collector-only in play boosters
# But we need to check — for DSK, extended art IS collector-only
collector_only_ids = ids(extart)  # Extended art = collector booster only

# ── Build overrides JSON ──────────────────────────────────────────────
# Remove collector-only from booster fun pools
bf_rares = [c for c in bf_rares if c["id"] not in collector_only_ids]
bf_mythics = [c for c in bf_mythics if c["id"] not in collector_only_ids]

overrides = {
    "setCode": "DSK",
    "notes": [
        "Auto-populated by populate_overrides.py",
        "Reference: Wizards' Collecting Duskmourn article."
    ],
    "specialGuests": {
        "setCode": "SPG",
        "scryfallIds": ids(dsk_spg)
    },
    "lurkingEvil": {
        "rares": ids(le_rares),
        "mythics": ids(le_mythics),
        "commons": ids(le_commons),
        "uncommons": ids(le_uncommons),
    },
    "boosterFun": {
        "rares": ids(bf_rares),
        "mythics": ids(bf_mythics),
        "uncommons": ids(bf_uncommons),
        "commons": ids(bf_commons),
    },
    "lands": {
        "fullArtManorBasics": ids(manor_basics),
        "commonDualLands": ids(common_duals),
    },
    "excludeCollectorOnly": {
        "scryfallIds": collector_only_ids
    }
}

out_path = os.path.join("src", "catalog", "overrides.dsk.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(overrides, f, ensure_ascii=False, indent=2)

print(f"\n{'='*60}")
print(f"Wrote {out_path}")
print(f"  Special Guests     : {len(overrides['specialGuests']['scryfallIds'])}")
print(f"  Lurking Evil R/M/U/C: {len(overrides['lurkingEvil']['rares'])}/{len(overrides['lurkingEvil']['mythics'])}/{len(overrides['lurkingEvil']['uncommons'])}/{len(overrides['lurkingEvil']['commons'])}")
print(f"  Booster Fun R/M/U/C : {len(overrides['boosterFun']['rares'])}/{len(overrides['boosterFun']['mythics'])}/{len(overrides['boosterFun']['uncommons'])}/{len(overrides['boosterFun']['commons'])}")
print(f"  Manor Basics       : {len(overrides['lands']['fullArtManorBasics'])}")
print(f"  Common Duals       : {len(overrides['lands']['commonDualLands'])}")
print(f"  Collector-Only Excl: {len(overrides['excludeCollectorOnly']['scryfallIds'])}")
print(f"{'='*60}")
