"""PDF outline (bookmarks) → chapter list, and chapter-range → page span.

Used by `--chapters A-B`. We treat the PDF's *top-level* outline entries as
"chapters", in document order. Each chapter spans from its start page up to the
page before the next top-level entry (the last one runs to the final page).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

from .util import parse_range, slugify


@dataclass
class Chapter:
    index: int  # 1-based position in the outline
    title: str
    slug: str
    start_page: int  # 1-based PDF page (inclusive)
    end_page: int  # 1-based PDF page (inclusive)


class NoOutlineError(RuntimeError):
    """Raised when a PDF has no usable outline for --chapters."""


def read_chapters(pdf_path: Path) -> list[Chapter]:
    """Return top-level outline entries as Chapters with resolved page spans.

    Raises NoOutlineError if the PDF has no top-level bookmarks.
    """
    reader = PdfReader(str(pdf_path))
    page_count = len(reader.pages)

    raw: list[tuple[str, int]] = []  # (title, start_page 1-based)
    try:
        outline = reader.outline
    except Exception as exc:  # pragma: no cover - pypdf raises various types
        raise NoOutlineError(f"Could not read outline from {pdf_path.name}: {exc}") from exc

    for item in outline:
        # Top-level only: nested chapters arrive as lists; skip them here.
        if isinstance(item, list):
            continue
        try:
            page0 = reader.get_destination_page_number(item)  # 0-based
        except Exception:
            continue
        title = (getattr(item, "title", None) or "").strip()
        if page0 is None:
            continue
        raw.append((title or f"Chapter {len(raw) + 1}", page0 + 1))

    if not raw:
        raise NoOutlineError(
            f"{pdf_path.name} has no usable top-level outline; use --pages instead."
        )

    chapters: list[Chapter] = []
    for i, (title, start) in enumerate(raw):
        end = (raw[i + 1][1] - 1) if i + 1 < len(raw) else page_count
        end = max(end, start)
        chapters.append(
            Chapter(
                index=i + 1,
                title=title,
                slug=f"{i + 1:02d}-{slugify(title)}",
                start_page=start,
                end_page=end,
            )
        )
    return chapters


def select_chapters(chapters: list[Chapter], spec: str) -> list[Chapter]:
    """Pick the chapters whose 1-based index falls in `spec` (e.g. "1-3")."""
    a, b = parse_range(spec, 1, len(chapters))
    return [c for c in chapters if a <= c.index <= b]
