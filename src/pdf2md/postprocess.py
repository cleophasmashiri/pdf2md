"""Deterministic cleanup of the assembled Markdown (no model involved).

Targets the residual mess a vision model leaves behind:
- running page-headers it emitted as headings (e.g. a bare `# 2 Algebra`
  repeated on every page of a chapter),
- duplicate consecutive paragraphs/lines (a mild repetition the decoding
  params don't fully kill),
- runs of blank lines.

Conservative by design: a heading is only treated as a running header when the
SAME top-level (`#`) heading text recurs many times — real section headings are
deeper (`##`/`###`) or unique, so they are left untouched.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

# A bare H1 line repeated at least this many times is a running page-header.
_RUNNING_HEADER_MIN = 4
_H1 = re.compile(r"^#\s+(.+?)\s*$")


def clean_markdown(text: str) -> tuple[str, dict]:
    """Return (cleaned_text, stats). stats: {headers, dups, blanks}."""
    lines = text.split("\n")

    running = _running_headers(lines)
    lines, headers_removed = _drop_running_headers(lines, running)
    lines, dups_removed = _drop_consecutive_duplicate_blocks(lines)
    cleaned = _collapse_blank_runs("\n".join(lines))

    stats = {"headers": headers_removed, "dups": dups_removed,
             "blanks": text.count("\n\n\n") - cleaned.count("\n\n\n")}
    return cleaned.rstrip() + "\n", stats


def _running_headers(lines: list[str]) -> set[str]:
    counts: Counter[str] = Counter()
    for line in lines:
        m = _H1.match(line)
        if m:
            counts[m.group(1)] += 1
    return {h for h, n in counts.items() if n >= _RUNNING_HEADER_MIN}


def _drop_running_headers(lines: list[str], running: set[str]) -> tuple[list[str], int]:
    if not running:
        return lines, 0
    out: list[str] = []
    removed = 0
    for line in lines:
        m = _H1.match(line)
        if m and m.group(1) in running:
            removed += 1
            continue
        out.append(line)
    return out, removed


def _drop_consecutive_duplicate_blocks(lines: list[str]) -> tuple[list[str], int]:
    """Collapse immediately-repeated non-empty paragraphs (separated by blanks)
    into a single copy. Only consecutive exact repeats are removed."""
    blocks = _to_blocks(lines)
    out: list[list[str]] = []
    removed = 0
    for block in blocks:
        if out and _is_para(block) and block == out[-1]:
            removed += 1
            continue
        out.append(block)
    rebuilt: list[str] = []
    for i, block in enumerate(out):
        rebuilt.extend(block)
        if i < len(out) - 1:
            rebuilt.append("")
    return rebuilt, removed


def _to_blocks(lines: list[str]) -> list[list[str]]:
    """Split lines into blocks separated by blank lines (blank runs dropped)."""
    blocks: list[list[str]] = []
    cur: list[str] = []
    for line in lines:
        if line.strip() == "":
            if cur:
                blocks.append(cur)
                cur = []
        else:
            cur.append(line)
    if cur:
        blocks.append(cur)
    return blocks


def _is_para(block: list[str]) -> bool:
    """A prose/markdown paragraph (not a heading) — only these get de-duped, so
    legitimately repeated headings like '## Worked examples' are never merged."""
    return bool(block) and not block[0].lstrip().startswith("#")


def _collapse_blank_runs(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", text)


def clean_file(path: Path) -> dict:
    """Clean a Markdown file in place; return cleanup stats."""
    original = path.read_text(encoding="utf-8")
    cleaned, stats = clean_markdown(original)
    path.write_text(cleaned, encoding="utf-8")
    return stats
