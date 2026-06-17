"""Runtime configuration: merge CLI args with `.env` / environment defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_OLLAMA_HOST = "http://localhost:11434"
DEFAULT_DPI = 150


@dataclass
class Config:
    inputs: Path  # file or folder passed to -f
    output: Path  # output folder
    fmt: str  # "md" | "mdx"
    pages: str | None  # e.g. "18-59" (1-based PDF pages); None if not given
    chapters: str | None  # e.g. "1-3" (1-based chapter indices); None if not given
    model: str  # ollama model name
    ollama_host: str
    dpi: int
    input_mode: str  # "image" | "text"
    batch_size: int
    strict: bool
    verify: bool = False  # run a second self-correction pass per page
    clean: bool = True  # deterministic post-processing of the assembled md
    crosscheck: bool = False  # write a prose-vs-text-layer proofread report

    @property
    def is_mdx(self) -> bool:
        return self.fmt == "mdx"


def load_config(args) -> Config:
    """Build a Config from parsed argparse args, filling gaps from `.env`/env.

    CLI flags win over `.env`. `.env` is loaded from the current working
    directory (and parents) if present.
    """
    load_dotenv()

    model = args.model or os.getenv("OLLAMA_MODEL")
    if not model:
        raise ValueError(
            "No Ollama model specified. Pass --model <name> or set OLLAMA_MODEL "
            "in .env (e.g. OLLAMA_MODEL=llama3.2-vision)."
        )
    host = args.ollama_host or os.getenv("OLLAMA_HOST") or DEFAULT_OLLAMA_HOST

    return Config(
        inputs=Path(args.file).expanduser(),
        output=Path(args.output).expanduser(),
        fmt=args.format,
        pages=args.pages,
        chapters=args.chapters,
        model=model,
        ollama_host=host,
        dpi=args.dpi,
        input_mode=args.input_mode,
        batch_size=args.batch_size,
        strict=args.strict,
        verify=getattr(args, "verify", False),
        clean=not getattr(args, "raw", False),
        crosscheck=getattr(args, "crosscheck", False),
    )
