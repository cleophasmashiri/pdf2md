"""Render PDF pages to PNGs (image mode) or extract text (text mode) via poppler.

Mirrors the pdf2mdx skill's rendering: `pdftoppm -png -r <dpi>`.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

MAX_IMAGE_WIDTH = 1500  # downscale wide renders before sending to the model


@dataclass
class Page:
    number: int  # 1-based PDF page number
    image_path: Path | None = None  # set in image mode
    text: str | None = None  # set in text mode


def _require(tool: str) -> str:
    path = shutil.which(tool)
    if not path:
        raise RuntimeError(
            f"Required tool '{tool}' not found on PATH. Install poppler "
            "(macOS: `brew install poppler`)."
        )
    return path


def page_count(pdf_path: Path) -> int:
    return len(PdfReader(str(pdf_path)).pages)


def render_images(pdf_path: Path, first: int, last: int, dpi: int, workdir: Path) -> list[Page]:
    """Render pages [first, last] (1-based) to PNGs under `workdir`."""
    _require("pdftoppm")
    workdir.mkdir(parents=True, exist_ok=True)
    prefix = workdir / "page"
    subprocess.run(
        ["pdftoppm", "-png", "-r", str(dpi), "-f", str(first), "-l", str(last),
         str(pdf_path), str(prefix)],
        check=True,
        capture_output=True,
    )
    pages: list[Page] = []
    for n in range(first, last + 1):
        img = _find_page_png(workdir, n, first, last)
        if img is None:
            continue
        _downscale(img)
        pages.append(Page(number=n, image_path=img))
    return pages


def _find_page_png(workdir: Path, n: int, first: int, last: int) -> Path | None:
    # pdftoppm zero-pads the suffix to the width of the largest page number.
    width = len(str(last))
    for w in {width, len(str(n)), 2, 3, 4}:
        cand = workdir / f"page-{n:0{w}d}.png"
        if cand.exists():
            return cand
    matches = sorted(workdir.glob(f"page-*{n}.png"))
    return matches[0] if matches else None


def _downscale(img: Path) -> None:
    try:
        from PIL import Image
    except Exception:  # pragma: no cover - pillow is a declared dep
        return
    with Image.open(img) as im:
        if im.width > MAX_IMAGE_WIDTH:
            ratio = MAX_IMAGE_WIDTH / im.width
            im = im.resize((MAX_IMAGE_WIDTH, int(im.height * ratio)))
            im.save(img)


def extract_text(pdf_path: Path, first: int, last: int) -> list[Page]:
    """Extract the text layer of pages [first, last] (1-based) via pdftotext."""
    _require("pdftotext")
    pages: list[Page] = []
    for n in range(first, last + 1):
        out = subprocess.run(
            ["pdftotext", "-f", str(n), "-l", str(n), "-layout", str(pdf_path), "-"],
            check=True,
            capture_output=True,
            text=True,
        )
        pages.append(Page(number=n, text=out.stdout))
    return pages
