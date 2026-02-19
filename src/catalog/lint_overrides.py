"""
Lint / validate the overrides JSON file.

Checks:
  - All ID arrays exist and are lists of valid UUIDs
  - No duplicate IDs across pools
  - Expected-count hints (Special Guests = 10, manor basics = 5, etc.)

Usage:
  python -m src.catalog.lint_overrides
"""

import json
import os
import re
from collections import Counter
from typing import List, Tuple, Any

UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)


def flatten_lists(overrides: dict) -> List[Tuple[str, Any]]:
    """Extract all ID arrays with their dotted path names."""
    paths: List[Tuple[str, Any]] = []

    def add(path: str, arr: Any) -> None:
        paths.append((path, arr if arr is not None else []))

    add(
        "specialGuests.scryfallIds",
        (overrides.get("specialGuests") or {}).get("scryfallIds"),
    )

    le = overrides.get("lurkingEvil") or {}
    add("lurkingEvil.commons", le.get("commons"))
    add("lurkingEvil.uncommons", le.get("uncommons"))
    add("lurkingEvil.rares", le.get("rares"))
    add("lurkingEvil.mythics", le.get("mythics"))

    bf = overrides.get("boosterFun") or {}
    add("boosterFun.commons", bf.get("commons"))
    add("boosterFun.uncommons", bf.get("uncommons"))
    add("boosterFun.rares", bf.get("rares"))
    add("boosterFun.mythics", bf.get("mythics"))

    lands = overrides.get("lands") or {}
    add("lands.fullArtManorBasics", lands.get("fullArtManorBasics"))
    add("lands.commonDualLands", lands.get("commonDualLands"))

    add(
        "excludeCollectorOnly.scryfallIds",
        (overrides.get("excludeCollectorOnly") or {}).get("scryfallIds"),
    )
    return paths


def main() -> None:
    path = os.path.join("src", "catalog", "overrides.dsk.json")
    if not os.path.exists(path):
        print(f"ERROR: {path} not found. Copy overrides.template.json first.")
        return

    with open(path, "r", encoding="utf-8") as f:
        overrides = json.load(f)

    paths = flatten_lists(overrides)
    all_ids: List[str] = []
    errors: List[str] = []

    # ── Validate format ───────────────────────────────────────────────
    for p, arr in paths:
        if not isinstance(arr, list):
            errors.append(f"{p} is not a list")
            continue
        for sid in arr:
            if not isinstance(sid, str):
                errors.append(f"{p} contains non-string: {sid!r}")
                continue
            if not UUID_RE.match(sid):
                errors.append(f"{p} contains non-UUID: {sid}")
        all_ids.extend(arr)

    # ── Duplicate detection (global across all pools) ─────────────────
    counts = Counter(all_ids)
    dups = [sid for sid, c in counts.items() if c > 1]
    if dups:
        errors.append(f"Duplicate Scryfall IDs found across overrides: {len(dups)}")

    # ── Coverage hints (informational, not hard failures) ─────────────
    hints: List[str] = []

    sg_len = len(
        (overrides.get("specialGuests") or {}).get("scryfallIds") or []
    )
    if sg_len not in (0, 10):
        hints.append(f"Special Guests count is {sg_len}; expected 10 for DSK SPG.")

    manor_len = len(
        (overrides.get("lands") or {}).get("fullArtManorBasics") or []
    )
    if manor_len not in (0, 5):
        hints.append(f"Manor full-art basics count is {manor_len}; expected 5.")

    dual_len = len(
        (overrides.get("lands") or {}).get("commonDualLands") or []
    )
    if dual_len not in (0, 10):
        hints.append(f"Common dual lands count is {dual_len}; expected 10.")

    # ── Output ────────────────────────────────────────────────────────
    if errors:
        print("OVERRIDES LINT: FAIL")
        for e in errors:
            print(f"  ✗ {e}")
    else:
        print("OVERRIDES LINT: PASS")

    if hints:
        print("\nHints:")
        for h in hints:
            print(f"  ⚑ {h}")

    if dups:
        print("\nDuplicate IDs:")
        for sid in dups[:50]:
            print(f"  - {sid}")

    pool_summary: List[Tuple[str, int]] = [(p, len(arr)) for p, arr in paths if isinstance(arr, list)]
    print("\nPool sizes:")
    for p, n in pool_summary:
        print(f"  {p}: {n}")


if __name__ == "__main__":
    main()
