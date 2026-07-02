"""Detect when the user explicitly asks for a chart or graph."""

from __future__ import annotations

import re

_CHART_KEYWORDS = re.compile(
    r"\b(?:graph|graphs|chart|charts|plot|plots|visuali[sz]e|visuali[sz]ation|diagram)\b",
    re.IGNORECASE,
)


def wants_chart(query: str) -> bool:
    """True when the natural-language query requests a visual chart."""
    return bool(_CHART_KEYWORDS.search(query.strip()))
