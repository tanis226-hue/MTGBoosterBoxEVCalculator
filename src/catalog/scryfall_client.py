"""
Scryfall API client with polite rate limiting.

Uses ``/cards/search`` with automatic paging.
"""

import time
import requests
from typing import Dict, Any, Optional, Iterator

SCRYFALL = "https://api.scryfall.com"


class ScryfallClient:
    """Minimal Scryfall client for card search with auto-paging."""

    def __init__(self, polite_sleep: float = 0.11) -> None:
        # Scryfall asks developers to wait at least 50-100 ms between requests.
        self.polite_sleep = polite_sleep

    # ------------------------------------------------------------------
    def _get(
        self, url: str, params: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """GET with polite delay."""
        r = requests.get(url, params=params, timeout=60)
        r.raise_for_status()
        time.sleep(self.polite_sleep)
        return r.json()

    # ------------------------------------------------------------------
    def search_cards(
        self,
        query: str,
        include_extras: bool = True,
    ) -> Iterator[Dict[str, Any]]:
        """
        Page through ``/cards/search`` until all results are yielded.

        Parameters
        ----------
        query : str
            Scryfall search syntax, e.g. ``"e:DSK"``.
        include_extras : bool
            Whether to include tokens, extras, etc.
        """
        params: Dict[str, str] = {"q": query}
        if include_extras:
            params["include_extras"] = "true"

        data = self._get(f"{SCRYFALL}/cards/search", params=params)
        while True:
            for card in data.get("data", []):
                yield card
            if not data.get("has_more"):
                break
            next_page = data.get("next_page")
            if not next_page:
                break
            data = self._get(next_page)
