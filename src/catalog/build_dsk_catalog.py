"""
Build the DSK card catalog and pool files from Scryfall + overrides.

Outputs:
  data/dsk_cards.json    — normalized card list
  data/dsk_catalog.json  — pool membership for the simulator

Usage:
  python -m src.catalog.build_dsk_catalog
"""

import json
import os
from typing import Dict, Any, List, Set

from src.catalog.scryfall_client import ScryfallClient


# ======================================================================
# Normalization
# ======================================================================

def norm_card(c: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a Scryfall card object to the fields we need."""
    return {
        "name": c.get("name"),
        "set": (c.get("set") or "").upper(),
        "collectorNumber": str(c.get("collector_number") or ""),
        "rarity": c.get("rarity"),
        "typeLine": c.get("type_line"),
        "scryfallId": c.get("id"),
        "oracleId": c.get("oracle_id"),
        "lang": c.get("lang"),
        "releasedAt": c.get("released_at"),
        "setType": c.get("set_type"),
        "borderColor": c.get("border_color"),
        "frameEffects": c.get("frame_effects") or [],
        "promoTypes": c.get("promo_types") or [],
        "finishes": c.get("finishes") or [],
        "foil": bool(c.get("foil")),
        "nonfoil": bool(c.get("nonfoil")),
        "fullArt": bool(c.get("full_art")),
        "borderless": bool(c.get("borderless")),
        "extendedArt": bool(c.get("extended_art")),
        "games": c.get("games") or [],
        "digital": bool(c.get("digital")),
        "reprint": bool(c.get("reprint")),
        "variation": bool(c.get("variation")),
        "securityStamp": c.get("security_stamp"),
    }


# ======================================================================
# Filters
# ======================================================================

def in_paper_legal_printing(card: Dict[str, Any]) -> bool:
    """Only keep paper-legal printings (ignore digital-only)."""
    if card.get("digital"):
        return False
    games = set(card.get("games") or [])
    return ("paper" in games) or (len(games) == 0)


def is_basic_land(card: Dict[str, Any]) -> bool:
    tl = (card.get("typeLine") or "").lower()
    return "basic" in tl and "land" in tl


def is_land(card: Dict[str, Any]) -> bool:
    return "land" in (card.get("typeLine") or "").lower()


# ======================================================================
# Override helpers
# ======================================================================

def load_overrides(path: str) -> Dict[str, Any]:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ======================================================================
# Main
# ======================================================================

def main() -> None:
    set_code = "DSK"
    overrides_path = os.path.join("src", "catalog", "overrides.dsk.json")
    overrides = load_overrides(overrides_path)

    os.makedirs("data", exist_ok=True)

    # ------------------------------------------------------------------
    # Pull all DSK cards from Scryfall (multiple queries to cover all
    # printings: main set, Booster Fun, Lurking Evil, manor basics, SPG)
    # ------------------------------------------------------------------
    print(f"Fetching {set_code} cards from Scryfall …")
    client = ScryfallClient()

    # Queries that together cover main set + all special printings
    queries = [
        f"e:{set_code}",                           # Main set (~276 cards)
        f"e:{set_code} is:boosterfun",              # Booster Fun variants
        f"e:{set_code} is:borderless",              # Borderless
        f"e:{set_code} frame:showcase",             # Showcase / Paranormal Frame
        f"e:{set_code} frame:inverted",             # Lurking Evil (inverted back)
        f"e:{set_code} is:full_art t:basic",        # Full-art manor basics
        f"e:{set_code} is:extendedart",             # Extended art (collector-only)
        "e:spg lang:en -is:digital",                # Special Guests (all)
    ]

    seen_ids: set = set()
    cards_raw: List[Dict[str, Any]] = []

    for q in queries:
        try:
            for c in client.search_cards(query=q, include_extras=True):
                nc = norm_card(c)
                if nc["scryfallId"] not in seen_ids:
                    seen_ids.add(nc["scryfallId"])
                    cards_raw.append(nc)
        except Exception as exc:
            print(f"  [warn] Query '{q}' failed: {exc}")

    # Filter: paper-only + English
    cards_raw = [c for c in cards_raw if in_paper_legal_printing(c)]
    cards_raw = [c for c in cards_raw if c.get("lang") == "en"]
    print(f"  Retrieved {len(cards_raw)} English paper cards (deduplicated).")

    # ------------------------------------------------------------------
    # Exclusions (collector-only treatments, etc.)
    # ------------------------------------------------------------------
    exclude_ids: Set[str] = set(
        (overrides.get("excludeCollectorOnly") or {}).get("scryfallIds") or []
    )
    cards = [c for c in cards_raw if c["scryfallId"] not in exclude_ids]

    # ------------------------------------------------------------------
    # Base pools by rarity
    # ------------------------------------------------------------------
    pools: Dict[str, List[Dict[str, Any]]] = {
        "set_commons": [],
        "set_uncommons": [],
        "set_rares_main": [],
        "set_mythics_main": [],
        "regular_basic_lands": [],
        "all_lands": [],
    }

    for c in cards:
        r = (c.get("rarity") or "").lower()
        if is_land(c):
            pools["all_lands"].append(c)
            if is_basic_land(c) and not c.get("fullArt") and not c.get("borderless"):
                pools["regular_basic_lands"].append(c)
        if r == "common":
            pools["set_commons"].append(c)
        elif r == "uncommon":
            pools["set_uncommons"].append(c)
        elif r == "rare":
            pools["set_rares_main"].append(c)
        elif r == "mythic":
            pools["set_mythics_main"].append(c)

    # ------------------------------------------------------------------
    # Special subset pools (filled via overrides)
    # ------------------------------------------------------------------
    pools.update(
        {
            "booster_fun_rares": [],
            "booster_fun_mythics": [],
            "booster_fun_uncommons": [],
            "booster_fun_commons": [],
            "lurking_evil_rares": [],
            "lurking_evil_mythics": [],
            "lurking_evil_uncommons": [],
            "lurking_evil_commons": [],
            "special_guests": [],
            "full_art_manor_basics": [],
            "common_dual_lands": [],
        }
    )

    # Build lookup index (pre-exclusion so we can report missing)
    by_id: Dict[str, Dict[str, Any]] = {c["scryfallId"]: c for c in cards_raw}

    def add_ids(pool_name: str, ids: List[str]) -> None:
        for sid in ids:
            c = by_id.get(sid)
            if not c:
                print(f"  [warn] Override ID not found in Scryfall data: {sid}")
                continue
            if sid in exclude_ids:
                continue
            pools[pool_name].append(c)

    # Apply overrides ──────────────────────────────────────────────────
    bf = overrides.get("boosterFun") or {}
    add_ids("booster_fun_rares", bf.get("rares") or [])
    add_ids("booster_fun_mythics", bf.get("mythics") or [])
    add_ids("booster_fun_uncommons", bf.get("uncommons") or [])
    add_ids("booster_fun_commons", bf.get("commons") or [])

    le = overrides.get("lurkingEvil") or {}
    add_ids("lurking_evil_rares", le.get("rares") or [])
    add_ids("lurking_evil_mythics", le.get("mythics") or [])
    add_ids("lurking_evil_uncommons", le.get("uncommons") or [])
    add_ids("lurking_evil_commons", le.get("commons") or [])

    sg = overrides.get("specialGuests") or {}
    add_ids("special_guests", sg.get("scryfallIds") or [])

    lands = overrides.get("lands") or {}
    add_ids("full_art_manor_basics", lands.get("fullArtManorBasics") or [])
    add_ids("common_dual_lands", lands.get("commonDualLands") or [])

    # ------------------------------------------------------------------
    # Write outputs
    # ------------------------------------------------------------------
    with open("data/dsk_cards.json", "w", encoding="utf-8") as f:
        json.dump({"set": set_code, "cards": cards}, f, ensure_ascii=False, indent=2)

    with open("data/dsk_catalog.json", "w", encoding="utf-8") as f:
        json.dump({"set": set_code, "pools": pools}, f, ensure_ascii=False, indent=2)

    # ------------------------------------------------------------------
    # Report
    # ------------------------------------------------------------------
    def count(name: str) -> int:
        return len(pools.get(name) or [])

    print()
    print("Built DSK catalog.")
    print(f"  cards total: {len(cards)} (excluded: {len(exclude_ids)})")
    print(
        f"  commons: {count('set_commons')}, uncommons: {count('set_uncommons')}, "
        f"rares: {count('set_rares_main')}, mythics: {count('set_mythics_main')}"
    )
    print(
        f"  booster fun (R/M/U/C): "
        f"{count('booster_fun_rares')}/{count('booster_fun_mythics')}/"
        f"{count('booster_fun_uncommons')}/{count('booster_fun_commons')}"
    )
    print(
        f"  lurking evil (R/M/U/C): "
        f"{count('lurking_evil_rares')}/{count('lurking_evil_mythics')}/"
        f"{count('lurking_evil_uncommons')}/{count('lurking_evil_commons')}"
    )
    print(f"  special guests: {count('special_guests')}")
    print(f"  manor basics: {count('full_art_manor_basics')}")
    print(f"  regular basics: {count('regular_basic_lands')}")
    print(f"  common duals: {count('common_dual_lands')}")
    print()
    print("Outputs:")
    print("  data/dsk_cards.json")
    print("  data/dsk_catalog.json")


if __name__ == "__main__":
    main()
