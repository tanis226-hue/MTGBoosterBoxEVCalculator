"""
SQLite-backed price cache with configurable TTL.

Key format: provider|scryfallId|condition|printing
"""

import sqlite3
import time
from typing import Optional, Dict, Any


SCHEMA = """
CREATE TABLE IF NOT EXISTS prices (
    key       TEXT PRIMARY KEY,
    price     REAL NOT NULL,
    currency  TEXT NOT NULL,
    source    TEXT NOT NULL,
    asof      INTEGER NOT NULL
);
"""


class PriceCache:
    """Thread-unsafe SQLite price cache. Fine for single-threaded CLI use."""

    def __init__(self, path: str) -> None:
        self.conn = sqlite3.connect(path)
        self.conn.execute(SCHEMA)
        self.conn.commit()

    # ------------------------------------------------------------------
    def get(self, key: str, max_age_seconds: int) -> Optional[Dict[str, Any]]:
        """Return cached price dict if fresh enough, else None."""
        row = self.conn.execute(
            "SELECT price, currency, source, asof FROM prices WHERE key = ?",
            (key,),
        ).fetchone()
        if not row:
            return None
        price, currency, source, asof = row
        if int(time.time()) - int(asof) > max_age_seconds:
            return None
        return {
            "price": float(price),
            "currency": currency,
            "source": source,
            "asof": int(asof),
        }

    # ------------------------------------------------------------------
    def put(
        self,
        key: str,
        price: float,
        currency: str,
        source: str,
        asof: int,
    ) -> None:
        """Insert or replace a cached price entry."""
        self.conn.execute(
            "INSERT OR REPLACE INTO prices(key, price, currency, source, asof) "
            "VALUES (?, ?, ?, ?, ?)",
            (key, float(price), currency, source, int(asof)),
        )
        self.conn.commit()

    # ------------------------------------------------------------------
    def close(self) -> None:
        self.conn.close()
