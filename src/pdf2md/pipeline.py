"""End-to-end conversion of one PDF (looped over all inputs by the CLI)."""

from __future__ import annotations

import tempfile
from pathlib import Path

from . import assemble, render, validate
from .assemble import Unit
from .config import Config
from .ollama_client import OllamaClient
from .outline import NoOutlineError, read_chapters, select_chapters
from .transcribe import transcribe_pages
from .util import parse_range, slugify


class PipelineResult:
    def __init__(self, pdf: Path, output: Path):
        self.pdf = pdf
        self.output = output
        self.warnings: list[str] = []
        self.issues: list[str] = []


def _plan_units(pdf: Path, cfg: Config) -> tuple[list[Unit], str]:
    """Decide the output chapters (units) and the document title for this PDF."""
    total = render.page_count(pdf)
    stem = pdf.stem

    if cfg.chapters:
        chapters = read_chapters(pdf)  # raises NoOutlineError
        selected = select_chapters(chapters, cfg.chapters)
        if not selected:
            raise ValueError(f"--chapters {cfg.chapters!r} selected no chapters (have 1-{len(chapters)}).")
        units = [Unit(c.title, c.slug, c.start_page, c.end_page) for c in selected]
        return units, stem

    if cfg.pages:
        first, last = parse_range(cfg.pages, 1, total)
    else:
        first, last = 1, total
    return [Unit(stem, slugify(stem), first, last)], stem


def convert_pdf(pdf: Path, cfg: Config, client: OllamaClient) -> PipelineResult:
    result = PipelineResult(pdf, cfg.output)
    units, stem = _plan_units(pdf, cfg)
    citation = f"Converted from {pdf.name} by pdf2md (local model: {cfg.model})."

    with tempfile.TemporaryDirectory(prefix="pdf2md_") as tmp:
        tmpdir = Path(tmp)
        for unit in units:
            if cfg.input_mode == "text":
                pages = render.extract_text(pdf, unit.first_page, unit.last_page)
            else:
                pages = render.render_images(
                    pdf, unit.first_page, unit.last_page, cfg.dpi, tmpdir / unit.slug
                )
            context = unit.title if len(units) > 1 else ""
            unit.chunks = transcribe_pages(
                client, pages, is_mdx=cfg.is_mdx, context=context, verify=cfg.verify
            )

    if cfg.is_mdx:
        exercises, warns = assemble.collect_exercises(units)
        result.warnings.extend(warns)
        title = units[0].title if len(units) == 1 else stem
        pkg = assemble.write_mdx_package(cfg.output, stem, title, units, exercises, citation)
        result.output = pkg
        chapter_texts = [
            (u.slug, (pkg / "chapters" / f"{u.slug}.mdx").read_text(encoding="utf-8")) for u in units
        ]
        result.issues = validate.validate_mdx(chapter_texts, exercises)
    else:
        path = assemble.write_md(cfg.output, stem, units, citation)
        if cfg.clean:
            from . import postprocess

            stats = postprocess.clean_file(path)
            if stats["headers"] or stats["dups"]:
                result.warnings.append(
                    f"cleanup: removed {stats['headers']} running-header line(s) "
                    f"and {stats['dups']} duplicate paragraph(s)"
                )
        result.output = path

    if cfg.crosscheck:
        from . import crosscheck

        report = crosscheck.crosscheck(pdf, units, cfg.output, stem)
        result.warnings.append(f"proofread report written to {report}")

    return result


__all__ = ["convert_pdf", "PipelineResult", "NoOutlineError"]
