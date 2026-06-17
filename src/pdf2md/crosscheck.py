"""Proofreading aid: diff the model's prose against the PDF's own text layer.

The text layer (via pdftotext) is unreliable for *math notation* but reliable
for *words*. So comparing word sets per page surfaces where the model dropped or
invented prose — a targeted list of pages to eyeball, instead of re-reading all
of them. It does not judge math (that's the text layer's blind spot).

Output: `<stem>.proofread.md` listing low-coverage pages and sample dropped words.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import render
from .assemble import Unit

# Pages whose word-coverage falls below this are flagged for review.
_COVERAGE_FLAG = 0.65
# Ignore very short words / pure punctuation when comparing.
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]{2,}")
# LaTeX command names etc. the model legitimately adds — don't count as "invented".
_MATH_NOISE = {"sqrt", "frac", "times", "left", "right", "begin", "end", "quad",
               "mathbb", "circ", "text", "aligned", "cdot", "ldots", "dots"}


def _words(text: str) -> set[str]:
    return {m.group(0).lower() for m in _WORD.finditer(text)}


def crosscheck(pdf: Path, units: list[Unit], output_dir: Path, stem: str) -> Path:
    """Write a proofreading report comparing model prose vs the text layer."""
    rows: list[str] = []
    flagged = 0
    total = 0

    for unit in units:
        for chunk in unit.chunks:
            total += 1
            layer = render.extract_text(pdf, chunk.page_number, chunk.page_number)[0].text or ""
            layer_w = _words(layer)
            model_w = _words(chunk.body) - _MATH_NOISE
            if not layer_w:
                continue
            covered = layer_w & model_w
            coverage = len(covered) / len(layer_w)
            dropped = sorted(layer_w - model_w)
            invented = sorted(model_w - layer_w)
            if coverage < _COVERAGE_FLAG or len(dropped) > 25:
                flagged += 1
                rows.append(
                    f"### Page {chunk.page_number} — coverage {coverage:.0%}\n\n"
                    f"- **Dropped words ({len(dropped)})** (in PDF text, not in output): "
                    f"{_sample(dropped)}\n"
                    f"- **Only-in-output ({len(invented)})** (often fine — math/rewrites): "
                    f"{_sample(invented)}\n"
                )

    header = (
        f"# Proofread report — {stem}\n\n"
        f"> Model prose vs PDF text layer. {flagged} of {total} pages flagged "
        f"(coverage < {_COVERAGE_FLAG:.0%} or >25 dropped words). The text layer "
        f"can't judge math — verify equations against the page image.\n\n"
    )
    body = "\n".join(rows) if rows else "_No pages flagged — prose coverage looks good._\n"
    path = output_dir / f"{stem}.proofread.md"
    path.write_text(header + body, encoding="utf-8")
    return path


def _sample(words: list[str], n: int = 20) -> str:
    if not words:
        return "_none_"
    shown = ", ".join(f"`{w}`" for w in words[:n])
    return shown + (f" … (+{len(words) - n} more)" if len(words) > n else "")
