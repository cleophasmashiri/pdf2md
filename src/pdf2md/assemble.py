"""Assemble per-page chunks into chapter files + an exercises.json package."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .transcribe import PageChunk
from .util import slugify


@dataclass
class Unit:
    """One output chapter: a contiguous page span with a title/slug."""

    title: str
    slug: str
    first_page: int
    last_page: int
    chunks: list[PageChunk] = field(default_factory=list)


def chapter_mdx(unit: Unit, citation: str) -> str:
    """Frontmatter + H1 + citation once, then each page's MDX body."""
    parts = [
        "---",
        f'title: "{_yaml_escape(unit.title)}"',
        "---",
        "",
        f"# {unit.title}",
        "",
        f"> {citation}",
        "",
    ]
    parts.append(_join_bodies(unit.chunks))
    return "\n".join(parts).rstrip() + "\n"


def chapter_md(unit: Unit, citation: str) -> str:
    parts = [f"# {unit.title}", "", f"> {citation}", "", _join_bodies(unit.chunks)]
    return "\n".join(parts).rstrip() + "\n"


def _join_bodies(chunks: list[PageChunk]) -> str:
    return "\n\n".join(c.body for c in chunks if c.body.strip())


def collect_exercises(units: list[Unit]) -> tuple[list[dict], list[str]]:
    """Flatten exercises across all units, tagging chapterId + position.

    Returns (exercises, warnings). De-duplicates by id (first wins).
    """
    out: list[dict] = []
    warnings: list[str] = []
    seen: set[str] = set()
    pos = 0
    for unit in units:
        for chunk in unit.chunks:
            warnings.extend(chunk.warnings)
            for ex in chunk.exercises:
                ex_id = str(ex.get("id") or "").strip()
                if not ex_id:
                    warnings.append("dropped an exercise with no id")
                    continue
                if ex_id in seen:
                    warnings.append(f"duplicate exercise id {ex_id!r} dropped")
                    continue
                seen.add(ex_id)
                out.append(
                    {
                        "id": ex_id,
                        "chapterId": unit.slug,
                        "title": ex.get("title"),
                        "position": pos,
                        "questions": _backfill_question_ids(ex.get("questions") or []),
                    }
                )
                pos += 1
    return out, warnings


def _backfill_question_ids(questions: list[dict]) -> list[dict]:
    """Assign `q{n}` ids to questions missing one / colliding (models often omit
    them). Ids only need to be unique within the exercise."""
    used: set[str] = set()
    for q in questions:
        qid = str(q.get("id") or "").strip()
        if not qid or qid in used:
            n = len(used) + 1
            qid = f"q{n}"
            while qid in used:
                n += 1
                qid = f"q{n}"
            q["id"] = qid
        used.add(qid)
    return questions


def write_md(output: Path, stem: str, units: list[Unit], citation: str) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    body = "\n\n".join(chapter_md(u, citation) for u in units)
    path = output / f"{stem}.md"
    path.write_text(body.rstrip() + "\n", encoding="utf-8")
    return path


def write_mdx_package(
    output: Path, stem: str, title: str, units: list[Unit], exercises: list[dict], citation: str
) -> Path:
    pkg = output / stem
    (pkg / "chapters").mkdir(parents=True, exist_ok=True)

    chapters_manifest = []
    for unit in units:
        fname = f"{unit.slug}.mdx"
        (pkg / "chapters" / fname).write_text(chapter_mdx(unit, citation), encoding="utf-8")
        chapters_manifest.append({"id": unit.slug, "file": fname, "title": unit.title})

    book = {
        "id": slugify(stem),
        "title": title,
        "authors": [],
        "version": "1.0.0",
        "type": "mdx",
        "format": "mdx",
        "subject": "General",
        "language": "en",
        "chapters": chapters_manifest,
    }
    (pkg / "book.json").write_text(json.dumps(book, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (pkg / "exercises.json").write_text(
        json.dumps({"exercises": exercises}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return pkg


def _yaml_escape(s: str) -> str:
    return s.replace('"', '\\"')
