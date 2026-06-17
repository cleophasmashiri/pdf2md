from pdf2md.postprocess import clean_markdown


def test_strips_repeated_running_header_h1_only():
    text = "\n\n".join(
        ["# 2 Algebra", "para one", "# 2 Algebra", "para two",
         "# 2 Algebra", "para three", "# 2 Algebra", "para four"]
    )
    out, stats = clean_markdown(text)
    assert "# 2 Algebra" not in out
    assert stats["headers"] == 4
    assert "para one" in out and "para four" in out


def test_keeps_unique_h1_and_recurring_subheadings():
    text = "\n\n".join(
        ["# Surds", "intro", "## Worked examples", "a", "## Worked examples", "b",
         "## Worked examples", "c", "## Worked examples", "d"]
    )
    out, stats = clean_markdown(text)
    # unique H1 kept; H2 'Worked examples' recurs but is NOT a running header
    assert "# Surds" in out
    assert out.count("## Worked examples") == 4
    assert stats["headers"] == 0


def test_collapses_consecutive_duplicate_paragraphs():
    dup = "If a number can be simplified, then $\\sqrt{12} = 2\\sqrt{3}$."
    text = "\n\n".join([dup, dup, dup, "next para"])
    out, stats = clean_markdown(text)
    assert out.count(dup) == 1
    assert stats["dups"] == 2
    assert "next para" in out


def test_does_not_merge_nonadjacent_or_heading_repeats():
    text = "\n\n".join(["same", "other", "same"])  # not consecutive
    out, stats = clean_markdown(text)
    assert out.count("same") == 2
    assert stats["dups"] == 0
