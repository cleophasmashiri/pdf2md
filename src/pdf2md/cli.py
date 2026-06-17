"""Command-line entry point.

    pdf2md -f <pdf-or-folder> [--pages A-B | --chapters A-B]
           --format md|mdx --output <folder>
           [--model M] [--ollama-host URL] [--dpi N]
           [--input-mode image|text] [--batch-size N] [--strict]
"""

from __future__ import annotations

import argparse
import sys

from .config import load_config
from .inputs import resolve_pdfs
from .ollama_client import OllamaClient
from .outline import NoOutlineError
from .pipeline import convert_pdf


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="pdf2md",
        description="Convert PDF(s) to Markdown or MDX using a local Ollama model (no cloud AI).",
    )
    p.add_argument("-f", "--file", required=True, metavar="PATH",
                   help="A PDF file, or a folder (converts every *.pdf inside).")
    sel = p.add_mutually_exclusive_group()
    sel.add_argument("--pages", metavar="A-B", help="1-based PDF page range, e.g. 18-59.")
    sel.add_argument("--chapters", metavar="A-B",
                     help="1-based chapter range resolved from the PDF outline, e.g. 1-3.")
    p.add_argument("--format", required=True, choices=["md", "mdx"], help="Output format.")
    p.add_argument("--output", required=True, metavar="DIR", help="Output folder.")
    p.add_argument("--model", help="Ollama model (overrides OLLAMA_MODEL in .env).")
    p.add_argument("--ollama-host", help="Ollama host URL (overrides OLLAMA_HOST in .env).")
    p.add_argument("--dpi", type=int, default=150, help="Render DPI for image mode (default 150).")
    p.add_argument("--input-mode", choices=["image", "text"], default="image",
                   help="image: send page PNGs to a vision model (default). text: send extracted text.")
    p.add_argument("--batch-size", type=int, default=1, help="Pages per model call (reserved; default 1).")
    p.add_argument("--strict", action="store_true",
                   help="Exit non-zero if any validation issue is found.")
    p.add_argument("--verify", action="store_true",
                   help="Self-correction pass: re-show each page image + draft and fix "
                        "math/dropped-text/repetition errors (~2x slower, image mode).")
    p.add_argument("--raw", action="store_true",
                   help="Skip deterministic post-processing (running-header strip, "
                        "duplicate-paragraph collapse) of the md output.")
    p.add_argument("--crosscheck", action="store_true",
                   help="Also write <stem>.proofread.md diffing model prose against the "
                        "PDF text layer (flags dropped/invented words per page).")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cfg = load_config(args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        pdfs = resolve_pdfs(cfg.inputs)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    client = OllamaClient(model=cfg.model, host=cfg.ollama_host)

    any_issues = False
    for pdf in pdfs:
        print(f"→ {pdf.name} ({cfg.fmt}, {cfg.input_mode} mode, model={cfg.model})", file=sys.stderr)
        try:
            result = convert_pdf(pdf, cfg, client)
        except NoOutlineError as exc:
            print(f"  error: {exc}", file=sys.stderr)
            any_issues = True
            continue
        except Exception as exc:  # surface, keep going with the next PDF
            print(f"  error converting {pdf.name}: {exc}", file=sys.stderr)
            any_issues = True
            continue

        print(f"  wrote {result.output}", file=sys.stderr)
        for w in result.warnings:
            print(f"  warning: {w}", file=sys.stderr)
        for issue in result.issues:
            print(f"  issue: {issue}", file=sys.stderr)
        if result.issues:
            any_issues = True

    if any_issues and cfg.strict:
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
