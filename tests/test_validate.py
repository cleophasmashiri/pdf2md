from pdf2md.validate import validate_mdx


def test_clean_mdx_no_issues():
    mdx = (
        "---\ntitle: \"T\"\n---\n\n# T\n\n> cite\n\n"
        "### Exercise 1\n\n<mdxExerciseButton id=\"ex-1\" title=\"Exercise 1\" />\n\n"
        "1. Evaluate $\\frac{1}{2}$.\n"
    )
    exercises = [
        {"id": "ex-1", "chapterId": "t", "title": "Exercise 1",
         "questions": [{"id": "q1", "type": "numeric", "prompt": "Half?", "correctAnswer": 0.5}]}
    ]
    assert validate_mdx([("t", mdx)], exercises) == []


def test_glued_fence_flagged():
    mdx = "$$\\begin{aligned}\nx &= 1\n\\end{aligned}$$\n"
    issues = validate_mdx([("c", mdx)], [])
    assert any("glued" in i for i in issues)


def test_bare_currency_flagged():
    mdx = "The price was $300 today.\n"
    issues = validate_mdx([("c", mdx)], [])
    assert any("currency" in i or "unbalanced" in i for i in issues)


def test_button_without_exercise():
    mdx = '<mdxExerciseButton id="ex-9" title="X" />\n'
    issues = validate_mdx([("c", mdx)], [])
    assert any("no matching exercise" in i for i in issues)


def test_orphan_exercise():
    issues = validate_mdx([("c", "# hi\n")], [{"id": "ex-1", "questions": [{"id": "q", "type": "numeric", "prompt": "p", "correctAnswer": 1}]}])
    assert any("no matching <mdxExerciseButton>" in i for i in issues)


def test_mc_correct_answer_must_be_option():
    ex = [{
        "id": "ex-1",
        "questions": [{"id": "q1", "type": "multipleChoice", "prompt": "p",
                       "options": ["a", "b"], "correctAnswer": "c"}],
    }]
    mdx = '<mdxExerciseButton id="ex-1" title="X" />\n'
    issues = validate_mdx([("c", mdx)], ex)
    assert any("correctAnswer not among options" in i for i in issues)
