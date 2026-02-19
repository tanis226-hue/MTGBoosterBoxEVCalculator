"""
Monte Carlo pack simulation for DSK Play Boosters.

Each call to ``simulate_pack()`` returns a list of
(scryfallId, printing) tuples representing the value-bearing pulls
from one simulated pack.

Slot structure (Wizards' official odds):
  - 6 fixed commons  (+50 % chance of a 7th)
  - Special Guest replaces a common  (1 / 64, non-foil, NOT in wildcard / foil)
  - 3 uncommons
  - 1 rare / mythic  (weighted union: main R/M, Booster Fun R/M, Lurking Evil R/M)
  - 1 wildcard       (any rarity, same eligible pools, excluding Special Guests)
  - 1 traditional foil (same as wildcard, but foil finish)
  - 1 land            (weighted union: manor basics, regular basics, common duals)
"""

import random
from typing import Dict, Any, List, Tuple


def pick_uniform(pool: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Pick a card uniformly at random from a pool."""
    return random.choice(pool)


def simulate_pack(
    _cfg: Dict[str, Any],
    catalog: Dict[str, Any],
) -> List[Tuple[str, str]]:
    """
    Simulate opening one DSK Play Booster.

    Parameters
    ----------
    _cfg : dict
        Booster config (used for reference / future parameterisation).
    catalog : dict
        Must contain ``pools`` mapping pool names → lists of card dicts,
        each with at least a ``scryfallId`` field.

    Returns
    -------
    list of (scryfallId, printing)
        ``printing`` is ``"Normal"`` or ``"Foil"``.
    """
    pools = catalog["pools"]
    pulls: List[Tuple[str, str]] = []

    # ── Commons (6 fixed + 50 % extra) ────────────────────────────────
    for _ in range(6):
        c = pick_uniform(pools["set_commons"])
        pulls.append((c["scryfallId"], "Normal"))
    if random.random() < 0.5:
        c = pick_uniform(pools["set_commons"])
        pulls.append((c["scryfallId"], "Normal"))

    # ── Special Guest replaces a common 1/64 ──────────────────────────
    if random.random() < (1 / 64):
        sg = pick_uniform(pools["special_guests"])
        # Replace last common-ish slot
        pulls[-1] = (sg["scryfallId"], "Normal")

    # ── Uncommons (3) ─────────────────────────────────────────────────
    for _ in range(3):
        u = pick_uniform(pools["set_uncommons"])
        pulls.append((u["scryfallId"], "Normal"))

    # ── Rare / Mythic slot (weighted union from Wizards' odds) ────────
    r = random.random()
    if r < 0.750:
        x = pick_uniform(pools["set_rares_main"])
    elif r < 0.750 + 0.126:
        x = pick_uniform(pools["set_mythics_main"])
    elif r < 0.750 + 0.126 + 0.082:
        x = pick_uniform(pools["booster_fun_rares"])
    elif r < 0.750 + 0.126 + 0.082 + 0.014:
        x = pick_uniform(pools["booster_fun_mythics"])
    elif r < 0.750 + 0.126 + 0.082 + 0.014 + 0.025:
        x = pick_uniform(pools["lurking_evil_rares"])
    else:
        x = pick_uniform(pools["lurking_evil_mythics"])
    pulls.append((x["scryfallId"], "Normal"))

    # ── Wildcard (any rarity, excluding Special Guests) ───────────────
    wildcard_pool = (
        pools["set_commons"]
        + pools["set_uncommons"]
        + pools["set_rares_main"]
        + pools["set_mythics_main"]
        + pools["booster_fun_rares"]
        + pools["booster_fun_mythics"]
        + pools["lurking_evil_rares"]
        + pools["lurking_evil_mythics"]
    )
    w = pick_uniform(wildcard_pool)
    pulls.append((w["scryfallId"], "Normal"))

    # ── Traditional foil (same eligibility as wildcard, foil finish) ──
    f = pick_uniform(wildcard_pool)
    pulls.append((f["scryfallId"], "Foil"))

    # ── Land slot (weighted union from Wizards' odds) ─────────────────
    r = random.random()
    if r < 0.133:
        land = pick_uniform(pools["full_art_manor_basics"])
        pulls.append((land["scryfallId"], "Normal"))
    elif r < 0.133 + 0.033:
        land = pick_uniform(pools["full_art_manor_basics"])
        pulls.append((land["scryfallId"], "Foil"))
    elif r < 0.133 + 0.033 + 0.267:
        land = pick_uniform(pools["regular_basic_lands"])
        pulls.append((land["scryfallId"], "Normal"))
    elif r < 0.133 + 0.033 + 0.267 + 0.067:
        land = pick_uniform(pools["regular_basic_lands"])
        pulls.append((land["scryfallId"], "Foil"))
    elif r < 0.133 + 0.033 + 0.267 + 0.067 + 0.400:
        land = pick_uniform(pools["common_dual_lands"])
        pulls.append((land["scryfallId"], "Normal"))
    else:
        land = pick_uniform(pools["common_dual_lands"])
        pulls.append((land["scryfallId"], "Foil"))

    return pulls
