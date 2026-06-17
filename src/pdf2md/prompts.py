"""System/user prompts that embed the pdf2mdx skill's ruleset.

These are the contract handed to the local Ollama model. They are derived from
`smatext/.claude/skills/pdf2mdx/{SKILL.md,reference/output-style.md,
reference/exercise-components.md}`. The model does the transcription; this file
encodes *how* it must format the result so the deterministic assembler +
validator can rely on it.
"""

from __future__ import annotations

# ── shared transcription principle (the skill's core idea) ──────────────────
_CORE = """\
You transcribe ONE page of a textbook into clean output. Transcribe what you SEE
on the page faithfully and completely — every worked example with its steps and
every exercise with full question text. Do not summarise, add, or skip content.
Reconstruct the CORRECT math from what you see (an image of √3 + √12 becomes
$\\sqrt{3} + \\sqrt{12}$, never OCR soup). Before writing any numeric result or
simplification, verify the arithmetic against the image (e.g. $\\sqrt{363}=
\\sqrt{121\\times3}=11\\sqrt{3}$, not a guessed value). Strip running headers,
footers and page-number boxes — never emit a running page-header (a bare repeated
chapter/topic name like "2 Algebra") as a heading. Output ONLY the transcription
— no preamble, no commentary, and NO closing remarks (never write "I hope this
helps" or similar). Do NOT repeat a sentence, heading, or equation you have
already written. Preserve the book's heading hierarchy: a numbered Topic/Chapter
is the top level, its named Sections sit one level below, and sub-headings below
that — do not flatten everything to the same depth.
"""

# ── verification (self-correction) pass ─────────────────────────────────────
VERIFY_SYSTEM = """\
You are a meticulous proofreader of a single textbook page. You are given the
ORIGINAL page image and a DRAFT transcription of it. Compare them line by line
and produce a corrected version. Fix:
- wrong math or arithmetic (recompute every result from the image),
- text that was dropped, altered, or hallucinated (it must match the page),
- repeated/duplicated lines, sentences or equations,
- running page-headers/footers that slipped in as headings.
Keep the EXACT same output format and structure as the draft (same Markdown/MDX,
same $…$/$$…$$ math, same delimiters if present). Do NOT summarise or add
content that is not on the page. Output ONLY the corrected document — no
commentary, no notes about what you changed.
"""


def verify_user_prompt(page_number: int, draft: str) -> str:
    """User message for the verification pass: image is attached, draft inline."""
    return (
        f"Page {page_number}. The attached image is the original page. Below is a "
        "draft transcription of it. Correct every error per your instructions and "
        "output ONLY the corrected version:\n\n" + draft
    )

# ── Markdown (plain .md) ────────────────────────────────────────────────────
MD_SYSTEM = _CORE + """
Output GitHub-Flavored **Markdown**:
- Headings with #/##/###/#### matching the book's structure (chapter, section,
  worked example, exercise). Do not invent a frontmatter block.
- Math in LaTeX: inline $...$, display $$...$$.
- Tables as GitHub pipe tables.
- Figures/diagrams: describe with an italic caption like *Figure: ...*; for a
  photograph you cannot redraw write *[Photo: caption]*.
- Exercises stay as the book's own numbered question list (plain prose).
"""

# ── MDX rules shared by the MDX prompt ──────────────────────────────────────
_MDX_RULES = """\
Output strict **MDX** (Markdown that also parses JSX). MDX-safe rules — breaking
any of these fails the build, so follow them exactly:
1. Math: inline $...$, display $$...$$. Keep every < > { } INSIDE math
   ($1 \\le a < 10$, $\\{0,1,2\\}$). In prose, escape literal { } as \\{ \\} and
   never write a bare < before a letter.
2. Multi-line display math: put $$, \\begin{...}, \\end{...}, and the closing $$
   each on their OWN line. NEVER glue content to a fence (no $$\\begin{aligned}
   and no \\end{aligned}$$) — the opening-$$ line is treated as discardable meta
   and the block breaks. Single-line $$x = 1$$ is fine.
3. Currency: a money amount is plain prose with an escaped dollar (\\$300,
   \\$14 500). NEVER a bare $ before a digit (it opens a phantom math span), and
   NEVER an escaped \\$ inside inline $...$.
4. SVG must be valid JSX: camelCase attributes (strokeWidth, fontSize,
   textAnchor), self-close leaf tags (<line ... />, <rect ... />), className not
   class, no style="..." strings. Add an *italic caption* after each figure.
   Use a ```mermaid fenced block for flow/structure. For photos you cannot
   redraw: *[Photo: caption]*.
5. Comments are {/* ... */}, never <!-- ... -->.
6. Tables: GitHub pipe tables.
"""

# ── MDX + exercises (the delimited contract the assembler parses) ───────────
MDX_DELIM_MDX = "<<<MDX>>>"
MDX_DELIM_EXERCISES = "<<<EXERCISES>>>"

MDX_SYSTEM = _CORE + "\n" + _MDX_RULES + f"""
Interactive exercises (this app's model). Every ANSWERABLE exercise (something
the learner solves) is represented twice:
  (a) In the MDX: the questions as faithful prose (the book's numbered list,
      verbatim, with LaTeX math) with a button on its own line at the very start
      of the exercise:  <mdxExerciseButton id="ex-<unique>" title="Exercise N.x" />
      Worked examples (already solved) get NO button.
  (b) In an exercises JSON array: the structured, auto-gradable version of the
      same questions.
Drawing/graph/construction tasks cannot be auto-graded: keep the original
"Draw..." wording in the PROSE, but in the JSON convert them to numeric /
fillInBlank / multipleChoice that probe the same idea (e.g. "draw y=2x+1" →
numeric gradient=2, numeric intercept=1). NEVER emit shortAnswer for a drawing
task.

The 8 question types (JSON fields):
- multipleChoice: options[], correctAnswer (one of options)
- multipleSelect: options[], correctAnswers[]
- trueFalse: correctAnswer (boolean)
- numeric: correctAnswer (number), optional tolerance (number), unit (string)
- fillInBlank: correctAnswer (string OR string[] of accepted answers)
- shortAnswer: optional sampleAnswer (open response; use sparingly)
- matching: pairs[] of {{left, right}}
- ordering: items[] in the CORRECT order
Prompts/options/explanations use real LaTeX in $...$ (doubled backslashes in
JSON, e.g. "$\\\\sqrt{{2}}$"). BUT graded answer fields stay PLAIN text: numeric
correctAnswer is a number; fillInBlank correctAnswer/acceptable are plain
strings the learner types ("73/100"). Add "explanation" when the book gives the
answer. Every question id is unique within its exercise.

RESPONSE FORMAT — output EXACTLY these two sections and nothing else:
{MDX_DELIM_MDX}
<the MDX for this page>
{MDX_DELIM_EXERCISES}
<a JSON array of exercise objects for the answerable exercises on this page, or
 [] if none. Each object: {{"id": "ex-...", "title": "Exercise N.x",
 "questions": [ ... ]}}. The "id" MUST equal the matching mdxExerciseButton id.>
"""


def user_prompt_for_page(page_number: int, context: str, text: str | None) -> str:
    """The per-page user message. `text` is the extracted text in text mode."""
    head = f"Transcribe page {page_number}."
    if context:
        head += f" Context: {context}."
    if text is not None:
        return (
            head
            + "\n\nThe page's extracted text layer follows (it may be garbled — "
            "reconstruct the correct content and math):\n\n"
            + text
        )
    return head + " The page image is attached."
