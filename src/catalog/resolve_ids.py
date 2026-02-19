"""
Resolve card names / collector numbers → Scryfall IDs.

Input:  src/catalog/resolve_input.json
Output: data/resolve_output.json

Usage:
  python -m src.catalog.resolve_ids

Input format (JSON array):
  [
    { "name": "Card Name", "set": "DSK" },
    { "set": "DSK", "collectorNumber": "145" }
  ]
"""

import json
import os
import time
import requests
from typing import Dict, Any, List, Optional

SCRYFALL = "https://api.scryfall.com"


def search_by_name_set(name: str, set_code: str) -> Optional[Dict[str, Any]]:
    """Exact name match within a set."""
    q = f'!"{name}" e:{set_code}'
    r = requests.get(f"{SCRYFALL}/cards/search", params={"q": q}, timeout=60)
    if r.status_code != 200:
        return None
    data = r.json()
    for c in data.get("data", []):
        if c.get("name", "").lower() == name.lower():
            return c
    # If exact match didn't hit, return first result as best guess
    results = data.get("data", [])
    return results[0] if results else None


def search_by_collector(set_code: str, collector_number: str) -> Optional[Dict[str, Any]]:
    """Lookup by set + collector number."""
    q = f"e:{set_code} cn:{collector_number}"
    r = requests.get(f"{SCRYFALL}/cards/search", params={"q": q}, timeout=60)
    if r.status_code != 200:
        return None
    data = r.json()
    arr = data.get("data", [])
    return arr[0] if arr else None


def main() -> None:
    input_path = os.path.join("src", "catalog", "resolve_input.json")
    output_path = os.path.join("data", "resolve_output.json")

    if not os.path.exists(input_path):
        print(f"Create {input_path} with a JSON array of card identifiers first.")
        print('Example: [{"name": "Card Name", "set": "DSK"}]')
        return

    with open(input_path, "r", encoding="utf-8") as f:
        items: List[Dict[str, Any]] = json.load(f)

    os.makedirs("data", exist_ok=True)
    results: List[Dict[str, Any]] = []

    for i, it in enumerate(items):
        name = it.get("name")
        set_code = (it.get("set") or "").upper()
        cn = it.get("collectorNumber")

        card: Optional[Dict[str, Any]] = None
        if name and set_code:
            card = search_by_name_set(name, set_code)
        if not card and set_code and cn:
            card = search_by_collector(set_code, cn)

        if not card:
            results.append({"input": it, "status": "not_found"})
            print(f"  [{i + 1}/{len(items)}] NOT FOUND: {it}")
        else:
            results.append(
                {
                    "input": it,
                    "status": "ok",
                    "name": card.get("name"),
                    "set": (card.get("set") or "").upper(),
                    "collectorNumber": card.get("collector_number"),
                    "scryfallId": card.get("id"),
                    "oracleId": card.get("oracle_id"),
                    "rarity": card.get("rarity"),
                }
            )
            print(
                f"  [{i + 1}/{len(items)}] OK: {card.get('name')} → {card.get('id')}"
            )

        time.sleep(0.11)  # polite delay for Scryfall

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    found = sum(1 for r in results if r["status"] == "ok")
    print(f"\nWrote {output_path}  ({found}/{len(results)} resolved)")


if __name__ == "__main__":
    main()
