from pdf2md.transcribe import (
    _normalize_math,
    _parse,
    _parse_exercises,
    _repair_json_backslashes,
    _split_delimited,
)
from pdf2md.util import parse_range, slugify


def test_normalize_math_delimiters():
    assert _normalize_math(r"see \( x^2 \) inline") == "see $x^2$ inline"
    assert _normalize_math("a\n\\[ y = mx + b \\]\nb") == "a\n$$y = mx + b$$\nb"
    assert _normalize_math("keep $x$ and $$y$$") == "keep $x$ and $$y$$"


def test_repair_json_backslashes_recovers_latex():
    import json

    blob = '[{"id":"e","questions":[{"id":"q","type":"numeric","prompt":"$\\sqrt{2}$","correctAnswer":1}]}]'
    # raw blob is invalid JSON (single backslash); repaired version parses
    data = json.loads(_repair_json_backslashes(blob))
    assert data[0]["questions"][0]["prompt"] == r"$\sqrt{2}$"


def test_parse_exercises_repairs_latex_escape():
    data, warn = _parse_exercises('[{"id":"e","title":"t","questions":[{"id":"q","type":"numeric","prompt":"$\\sqrt{8}$","correctAnswer":2}]}]')
    assert warn is None and data[0]["id"] == "e"


def test_slugify():
    assert slugify("Topic 1 — Number") == "topic-1-number"
    assert slugify("  ") == "section"


def test_parse_range():
    assert parse_range("18-59", 1, 100) == (18, 59)
    assert parse_range("5", 1, 100) == (5, 5)
    assert parse_range("0-200", 1, 100) == (1, 100)  # clamped


def test_parse_range_bad():
    import pytest

    with pytest.raises(ValueError):
        parse_range("9-3", 1, 100)
    with pytest.raises(ValueError):
        parse_range("abc", 1, 100)


def test_split_delimited():
    raw = "<<<MDX>>>\n# Hi\n\ntext\n<<<EXERCISES>>>\n[]\n"
    mdx, ex = _split_delimited(raw)
    assert "# Hi" in mdx and ex.strip() == "[]"


def test_parse_md_strips_fence():
    chunk = _parse(3, "```markdown\n# Title\n```", is_mdx=False)
    assert chunk.body == "# Title"


def test_parse_exercises_tolerant():
    data, warn = _parse_exercises('prefix [ {"id":"a"} ] suffix')
    assert warn is None and data == [{"id": "a"}]
    bad, warn2 = _parse_exercises("not json")
    assert bad == [] and warn2 is not None


def test_parse_mdx_chunk():
    raw = (
        "<<<MDX>>>\n### Exercise 1\n\n<mdxExerciseButton id=\"ex-1\" title=\"Exercise 1\" />\n"
        "<<<EXERCISES>>>\n"
        '[{"id":"ex-1","title":"Exercise 1","questions":[{"id":"q1","type":"numeric","prompt":"2+2?","correctAnswer":4}]}]'
    )
    chunk = _parse(1, raw, is_mdx=True)
    assert 'mdxExerciseButton id="ex-1"' in chunk.body
    assert chunk.exercises[0]["id"] == "ex-1"
