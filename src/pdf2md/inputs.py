"""Resolve the `-f` argument (a PDF file or a folder) to a list of PDFs."""

from __future__ import annotations

from pathlib import Path


def resolve_pdfs(path: Path) -> list[Path]:
    """Return the PDF(s) referenced by `path`.

    - A file → [that file] (must end in .pdf).
    - A folder → every `*.pdf` directly inside it (non-recursive), sorted.
    Raises FileNotFoundError / ValueError with a clear message otherwise.
    """
    if not path.exists():
        raise FileNotFoundError(f"Input path does not exist: {path}")

    if path.is_file():
        if path.suffix.lower() != ".pdf":
            raise ValueError(f"Not a PDF file: {path}")
        return [path]

    if path.is_dir():
        pdfs = sorted(p for p in path.iterdir() if p.is_file() and p.suffix.lower() == ".pdf")
        if not pdfs:
            raise ValueError(f"No .pdf files found in folder: {path}")
        return pdfs

    raise ValueError(f"Input path is neither a file nor a folder: {path}")
