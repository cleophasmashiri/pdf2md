"""Validation: the pdf2mdx skill's step-7 MDX-safety + exercise checks.

Returns a list of human-readable issue strings (empty == clean). The pipeline
prints them as warnings, and `--strict` turns a non-empty list into a non-zero
exit.
"""

from __future__ import annotations

import re

VALID_TYPES = {
    "multipleChoice",
    "multipleSelect",
    "trueFalse",
    "numeric",
    "fillInBlank",
    "shortAnswer",
    "matching",
    "ordering",
}

_BUTTON_ID = re.compile(r'mdxExerciseButton\s+[^>]*id="([^"]+)"')
_GLUED_OPEN = re.compile(r"\$\$\\(?:begin|end)\b")
_GLUED_CLOSE = re.compile(r"\\(?:begin|end)\{[a-zA-Z*]+\}\$\$")
_HYPHEN_ATTR = re.compile(r"(?:stroke|font|text|fill)-[a-z]+=")
_LT_TAG = re.compile(r"</?\s?([a-zA-Z][a-zA-Z0-9]*)")
_BARE_CURRENCY = re.compile(r"(?:^|[^\\$])\$[0-9]")

# Lowercase tag names we legitimately emit (JSX component + SVG/Mermaid + common
# inline HTML). A bare `<` before any OTHER lowercase letter in prose is a hazard.
_ALLOWED_TAGS = {
    "mdxexercisebutton", "svg", "line", "rect", "circle", "path", "polygon",
    "polyline", "ellipse", "text", "tspan", "g", "defs", "marker", "image",
    "use", "br", "hr", "sub", "sup", "em", "strong", "code", "pre", "a",
    "table", "thead", "tbody", "tr", "td", "th", "ul", "ol", "li", "p", "span", "div",
}


def _strip_math(line: str) -> str:
    """Remove $$…$$ and $…$ math spans (and escaped \\$) from a line."""
    out = re.sub(r"\$\$.*?\$\$", " ", line)
    out = re.sub(r"(?<!\\)\$(?:\\.|[^$\\])*?(?<!\\)\$", " ", out)
    return out.replace("\\$", " ")


def validate_mdx(chapters: list[tuple[str, str]], exercises: list[dict]) -> list[str]:
    issues: list[str] = []
    for slug, text in chapters:
        issues.extend(_check_mdx_text(slug, text))
    issues.extend(_check_button_exercise_pairing(chapters, exercises))
    issues.extend(_check_exercises(exercises))
    return issues


def _check_mdx_text(slug: str, text: str) -> list[str]:
    issues: list[str] = []
    in_display = False
    for i, line in enumerate(text.splitlines(), 1):
        where = f"{slug}:{i}"
        stripped = line.strip()
        if stripped == "$$":
            in_display = not in_display
            continue
        if _GLUED_OPEN.search(line) or _GLUED_CLOSE.search(line):
            issues.append(f"{where}: multi-line math fence glued to content (split $$ onto its own line)")
        if _HYPHEN_ATTR.search(line):
            issues.append(f"{where}: hyphenated SVG/HTML attribute (camelCase it)")
        if "<!--" in line:
            issues.append(f"{where}: HTML comment; use {{/* ... */}}")
        if not in_display:
            # odd number of unescaped inline $ on a line → broken math span
            no_disp = re.sub(r"\$\$.*?\$\$", "", line)
            if no_disp.replace("\\$", "").count("$") % 2 == 1:
                issues.append(f"{where}: unbalanced inline $ (likely a bare currency $ or stray delimiter)")
            prose = _strip_math(line)
            for m in _LT_TAG.finditer(prose):
                if m.group(1).lower() not in _ALLOWED_TAGS:
                    issues.append(f"{where}: bare '<' before a letter in prose (wrap comparisons in $...$)")
                    break
            if _BARE_CURRENCY.search(prose):
                issues.append(f"{where}: possible unescaped currency $ before a digit (use \\$)")
    if text.count("<svg") != text.count("</svg>"):
        issues.append(f"{slug}: unbalanced <svg>/</svg> tags")
    return issues


def _check_button_exercise_pairing(chapters: list[tuple[str, str]], exercises: list[dict]) -> list[str]:
    button_ids: set[str] = set()
    for _slug, text in chapters:
        button_ids.update(_BUTTON_ID.findall(text))
    ex_ids = {str(e.get("id")) for e in exercises if e.get("id")}

    issues = []
    for bid in sorted(button_ids - ex_ids):
        issues.append(f"button id {bid!r} has no matching exercise in exercises.json")
    for eid in sorted(ex_ids - button_ids):
        issues.append(f"exercise id {eid!r} has no matching <mdxExerciseButton> in the MDX")
    return issues


def _check_exercises(exercises: list[dict]) -> list[str]:
    issues: list[str] = []
    for e in exercises:
        eid = e.get("id") or "<no-id>"
        questions = e.get("questions") or []
        if not questions:
            issues.append(f"exercise {eid!r} has no questions")
        seen: set[str] = set()
        for q in questions:
            qid = q.get("id")
            if not qid:
                issues.append(f"exercise {eid!r}: a question is missing an id")
            elif qid in seen:
                issues.append(f"exercise {eid!r}: duplicate question id {qid!r}")
            else:
                seen.add(qid)
            qtype = q.get("type")
            if qtype not in VALID_TYPES:
                issues.append(f"exercise {eid!r} q {qid!r}: unknown type {qtype!r}")
                continue
            issues.extend(_check_question(eid, qid, q, qtype))
    return issues


def _check_question(eid, qid, q, qtype) -> list[str]:
    issues = []
    where = f"exercise {eid!r} q {qid!r}"
    if not q.get("prompt"):
        issues.append(f"{where}: missing prompt")
    if qtype == "multipleChoice":
        opts = q.get("options") or []
        if q.get("correctAnswer") not in opts:
            issues.append(f"{where}: correctAnswer not among options")
    elif qtype == "multipleSelect":
        opts = set(q.get("options") or [])
        if not set(q.get("correctAnswers") or []) <= opts:
            issues.append(f"{where}: correctAnswers not a subset of options")
    elif qtype == "numeric":
        if not isinstance(q.get("correctAnswer"), (int, float)):
            issues.append(f"{where}: numeric correctAnswer must be a number")
    elif qtype == "trueFalse":
        if not isinstance(q.get("correctAnswer"), bool):
            issues.append(f"{where}: trueFalse correctAnswer must be a boolean")
    elif qtype == "fillInBlank":
        if q.get("correctAnswer") is None and not q.get("acceptable"):
            issues.append(f"{where}: fillInBlank needs correctAnswer or acceptable")
    elif qtype == "matching":
        if not q.get("pairs"):
            issues.append(f"{where}: matching needs pairs")
    elif qtype == "ordering":
        if not q.get("items"):
            issues.append(f"{where}: ordering needs items")
    return issues
