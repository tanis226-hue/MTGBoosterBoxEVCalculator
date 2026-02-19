"""
Helpers for loading JSON configuration and catalog files.
"""

import json
from typing import Any, Dict


def load_json(path: str) -> Dict[str, Any]:
    """Load and return a JSON file as a dict."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
