"""
Pool completeness validation — fail fast if required pools are missing or empty.
"""

from typing import List


REQUIRED_POOLS = [
    "set_commons",
    "set_uncommons",
    "set_rares_main",
    "set_mythics_main",
    "booster_fun_rares",
    "booster_fun_mythics",
    "lurking_evil_rares",
    "lurking_evil_mythics",
    "special_guests",
    "full_art_manor_basics",
    "regular_basic_lands",
    "common_dual_lands",
]


def validate_pools(
    catalog: dict,
    required_pools: List[str] | None = None,
) -> None:
    """
    Raise ``RuntimeError`` if any required pool is missing or empty.

    Parameters
    ----------
    catalog : dict
        The loaded ``dsk_catalog.json`` dict (must contain ``pools``).
    required_pools : list of str, optional
        Pool names to check.  Defaults to ``REQUIRED_POOLS``.
    """
    if required_pools is None:
        required_pools = REQUIRED_POOLS

    pools = catalog.get("pools") or {}
    missing = [p for p in required_pools if not pools.get(p)]
    if missing:
        raise RuntimeError(
            f"Missing or empty required pools: {missing}\n"
            "Populate the overrides file and rebuild the catalog with:\n"
            "  python -m src.catalog.build_dsk_catalog"
        )
