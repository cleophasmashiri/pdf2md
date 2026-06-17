"""End-to-end pipeline test with poppler + Ollama stubbed out."""

import json
from pathlib import Path

from pdf2md import pipeline, render
from pdf2md.config import Config
from pdf2md.render import Page


CANNED_MDX = (
    "<<<MDX>>>\n"
    "## Section 1 — Surds\n\n"
    "### Exercise 1.1\n\n"
    '<mdxExerciseButton id="ex-1-1" title="Exercise 1.1" />\n\n'
    "1. Simplify $\\sqrt{8}$.\n"
    "<<<EXERCISES>>>\n"
    '[{"id":"ex-1-1","title":"Exercise 1.1","questions":['
    '{"id":"q1","type":"numeric","prompt":"Simplify sqrt(8) as k*sqrt(2); give k.","correctAnswer":2}]}]'
)


class FakeClient:
    def __init__(self):
        self.calls = 0

    def transcribe(self, system, user, image_path=None):
        self.calls += 1
        return CANNED_MDX


def _cfg(tmp_path: Path, fmt: str) -> Config:
    return Config(
        inputs=tmp_path / "book.pdf",
        output=tmp_path / "out",
        fmt=fmt,
        pages="1-2",
        chapters=None,
        model="fake-model",
        ollama_host="http://localhost:11434",
        dpi=150,
        input_mode="image",
        batch_size=1,
        strict=False,
    )


def _patch_render(monkeypatch, tmp_path):
    monkeypatch.setattr(render, "page_count", lambda pdf: 2)

    def fake_images(pdf, first, last, dpi, workdir):
        return [Page(number=n, image_path=tmp_path / f"p{n}.png") for n in range(first, last + 1)]

    monkeypatch.setattr(render, "render_images", fake_images)


def test_pipeline_mdx_writes_valid_package(tmp_path, monkeypatch):
    _patch_render(monkeypatch, tmp_path)
    pdf = tmp_path / "book.pdf"
    pdf.write_bytes(b"%PDF-1.4 stub")
    cfg = _cfg(tmp_path, "mdx")

    result = pipeline.convert_pdf(pdf, cfg, FakeClient())

    pkg = result.output
    assert (pkg / "book.json").exists()
    assert (pkg / "chapters" / "book.mdx").exists()
    exercises = json.loads((pkg / "exercises.json").read_text())["exercises"]
    assert exercises[0]["id"] == "ex-1-1"
    assert exercises[0]["chapterId"] == "book"
    # canned page has matching button + exercise → no validation issues
    assert result.issues == []


def test_pipeline_md_writes_single_file(tmp_path, monkeypatch):
    _patch_render(monkeypatch, tmp_path)
    pdf = tmp_path / "book.pdf"
    pdf.write_bytes(b"%PDF-1.4 stub")
    cfg = _cfg(tmp_path, "md")

    result = pipeline.convert_pdf(pdf, cfg, FakeClient())
    assert result.output.name == "book.md"
    assert "Section 1 — Surds" in result.output.read_text()
