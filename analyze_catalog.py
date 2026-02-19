"""Analyze DSK catalog to identify special subset cards for overrides."""
import json

with open("data/dsk_cards.json", "r", encoding="utf-8") as f:
    data = json.load(f)

cards = data["cards"]

print("=== Cards with special attributes ===")
print(f"{'CN':>5} | {'Rarity':>8} | BL EA FA | FrameEffects | PromoTypes | Name")
print("-" * 110)

for c in sorted(cards, key=lambda x: int(x["collectorNumber"]) if x["collectorNumber"].isdigit() else 9999):
    fe = c.get("frameEffects", [])
    pt = c.get("promoTypes", [])
    fa = c.get("fullArt", False)
    bl = c.get("borderless", False)
    ea = c.get("extendedArt", False)
    cn = c.get("collectorNumber", "")
    r = c.get("rarity", "")
    tl = c.get("typeLine", "")
    name = c.get("name", "")
    sid = c.get("scryfallId", "")

    # Show all cards beyond the main set (high collector numbers = special treatments)
    try:
        cn_int = int(cn)
    except ValueError:
        cn_int = 9999

    if cn_int > 276 or bl or ea or fa or (fe and fe != []) or (pt and pt != []):
        flags = f"{'B' if bl else '.'} {'E' if ea else '.'} {'F' if fa else '.'}"
        print(f"{cn:>5} | {r:>8} | {flags} | {','.join(fe):>12} | {','.join(pt):>10} | {name[:50]} | {sid}")

print()
print("=== Land cards ===")
for c in sorted(cards, key=lambda x: int(x["collectorNumber"]) if x["collectorNumber"].isdigit() else 9999):
    tl = c.get("typeLine", "")
    if "Land" in tl:
        cn = c.get("collectorNumber", "")
        r = c.get("rarity", "")
        fa = c.get("fullArt", False)
        bl = c.get("borderless", False)
        name = c.get("name", "")
        sid = c.get("scryfallId", "")
        print(f"{cn:>5} | {r:>8} | FA={fa} BL={bl} | {name[:40]} | {sid}")
