import pytest

from pdf2md.cli import build_parser, main
from pdf2md.outline import Chapter, select_chapters


def test_parser_basic():
    args = build_parser().parse_args(
        ["-f", "x.pdf", "--format", "md", "--output", "out", "--pages", "1-3"]
    )
    assert args.file == "x.pdf" and args.format == "md" and args.pages == "1-3"


def test_pages_and_chapters_mutually_exclusive():
    with pytest.raises(SystemExit):
        build_parser().parse_args(
            ["-f", "x.pdf", "--format", "md", "--output", "o", "--pages", "1-3", "--chapters", "1-2"]
        )


def test_missing_model_returns_error(tmp_path, monkeypatch, capsys):
    # No --model and no OLLAMA_MODEL in env → graceful error, exit 2.
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    monkeypatch.setattr("pdf2md.config.load_dotenv", lambda *a, **k: None)
    rc = main(["-f", str(tmp_path / "x.pdf"), "--format", "md", "--output", str(tmp_path)])
    assert rc == 2
    assert "model" in capsys.readouterr().err.lower()


def test_select_chapters():
    chapters = [
        Chapter(1, "A", "01-a", 1, 10),
        Chapter(2, "B", "02-b", 11, 20),
        Chapter(3, "C", "03-c", 21, 30),
    ]
    picked = select_chapters(chapters, "2-3")
    assert [c.index for c in picked] == [2, 3]
