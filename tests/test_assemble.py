from pdf2md.assemble import Unit, chapter_mdx, chapter_md, collect_exercises
from pdf2md.transcribe import PageChunk


def _unit():
    return Unit(
        title="Topic 1 — Number",
        slug="01-topic-1-number",
        first_page=1,
        last_page=2,
        chunks=[
            PageChunk(1, body="## Section 1\n\nprose A",
                      exercises=[{"id": "ex-1", "title": "Exercise 1", "questions": [{"id": "q1", "type": "numeric", "prompt": "p", "correctAnswer": 1}]}]),
            PageChunk(2, body="more prose B"),
        ],
    )


def test_chapter_mdx_frontmatter_once():
    out = chapter_mdx(_unit(), "cite line")
    assert out.count("---") == 2  # exactly one frontmatter block
    assert out.count("# Topic 1 — Number") == 1
    assert "> cite line" in out
    assert "prose A" in out and "more prose B" in out


def test_chapter_md_no_frontmatter():
    out = chapter_md(_unit(), "cite")
    assert "---" not in out.splitlines()[0]
    assert out.startswith("# Topic 1 — Number")


def test_collect_exercises_tags_and_dedupes():
    u1 = _unit()
    u2 = Unit("Ch2", "02-ch2", 3, 4, chunks=[
        PageChunk(3, exercises=[
            {"id": "ex-1", "questions": []},  # duplicate id → dropped
            {"id": "ex-2", "title": "E2", "questions": [{"id": "q", "type": "numeric", "prompt": "p", "correctAnswer": 2}]},
        ])
    ])
    exercises, warnings = collect_exercises([u1, u2])
    ids = [e["id"] for e in exercises]
    assert ids == ["ex-1", "ex-2"]
    assert exercises[0]["chapterId"] == "01-topic-1-number"
    assert exercises[1]["chapterId"] == "02-ch2"
    assert exercises[0]["position"] == 0 and exercises[1]["position"] == 1
    assert any("duplicate" in w for w in warnings)


def test_collect_backfills_missing_question_ids():
    ex = {
        "id": "ex-1",
        "title": "E",
        "questions": [
            {"type": "numeric", "prompt": "a", "correctAnswer": 1},  # no id
            {"id": "q1", "type": "numeric", "prompt": "b", "correctAnswer": 2},
            {"id": "q1", "type": "numeric", "prompt": "c", "correctAnswer": 3},  # dup id
        ],
    }
    unit = Unit("Ch", "ch", 1, 1, chunks=[PageChunk(1, exercises=[ex])])
    exercises, _ = collect_exercises([unit])
    ids = [q["id"] for q in exercises[0]["questions"]]
    assert len(ids) == len(set(ids)) == 3  # all unique after backfill
    assert all(i for i in ids)
