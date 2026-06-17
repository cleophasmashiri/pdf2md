"""Small shared helpers: slugify, page-range parsing."""

from __future__ import annotations

import re


def slugify(text: str, fallback: str = "section") -> str:
    """Lowercase kebab-case slug safe for filenames and chapter ids."""
    s = text.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = s.strip("-")
    return s or fallback


def parse_range(spec: str, lo: int, hi: int) -> tuple[int, int]:
    """Parse a "A-B" (or single "A") 1-based inclusive range.

    Clamps to [lo, hi]. Raises ValueError on malformed/empty/reversed input.
    """
    spec = spec.strip()
    m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", spec)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
    elif re.fullmatch(r"\d+", spec):
        a = b = int(spec)
    else:
        raise ValueError(f"Bad range {spec!r}; expected 'A-B' or 'A'.")
    if a > b:
        raise ValueError(f"Range start > end: {spec!r}.")
    a = max(a, lo)
    b = min(b, hi)
    if a > b:
        raise ValueError(f"Range {spec!r} is outside the available bounds {lo}-{hi}.")
    return a, b
