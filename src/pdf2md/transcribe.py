"""Drive the model page-by-page and collect raw chunks.

For MD: each page yields a markdown string.
For MDX: each page yields (mdx_text, [exercise dicts]) parsed from the delimited
response contract defined in prompts.py.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from . import prompts
from .ollama_client import OllamaClient
from .render import Page


@dataclass
class PageChunk:
    page_number: int
    body: str = ""  # the MD or MDX text
    exercises: list[dict] = field(default_factory=list)  # mdx only
    warnings: list[str] = field(default_factory=list)


def transcribe_pages(
    client: OllamaClient,
    pages: list[Page],
    *,
    is_mdx: bool,
    context: str,
    verify: bool = False,
) -> list[PageChunk]:
    system = prompts.MDX_SYSTEM if is_mdx else prompts.MD_SYSTEM
    chunks: list[PageChunk] = []
    for page in pages:
        user = prompts.user_prompt_for_page(page.number, context, page.text)
        raw = client.transcribe(system, user, image_path=page.image_path)
        if verify and page.image_path is not None:
            raw = _verify_page(client, raw, page)
        chunks.append(_parse(page.number, raw, is_mdx))
    return chunks


def _verify_page(client: OllamaClient, draft: str, page: Page) -> str:
    """Second pass: re-show the image + draft and ask the model to fix errors.

    Falls back to the draft if the correction comes back suspiciously short
    (a guard against the verify pass deleting content instead of fixing it).
    """
    if not draft.strip():
        return draft
    user = prompts.verify_user_prompt(page.number, draft)
    corrected = client.transcribe(prompts.VERIFY_SYSTEM, user, image_path=page.image_path)
    if len(corrected.strip()) < 0.5 * len(draft.strip()):
        return draft
    return corrected


def _parse(page_number: int, raw: str, is_mdx: bool) -> PageChunk:
    if not is_mdx:
        return PageChunk(page_number=page_number, body=_normalize_math(_strip_fences(raw).strip()))

    body, ex_text = _split_delimited(raw)
    chunk = PageChunk(page_number=page_number, body=_normalize_math(body.strip()))
    if ex_text is not None:
        parsed, warn = _parse_exercises(ex_text)
        chunk.exercises = parsed
        if warn:
            chunk.warnings.append(f"page {page_number}: {warn}")
    return chunk


def _split_delimited(raw: str) -> tuple[str, str | None]:
    """Split a delimited MDX response into (mdx, exercises_json_text|None).

    Tolerant: if the MDX delimiter is missing, treat everything before the
    EXERCISES delimiter (or the whole text) as MDX.
    """
    text = _strip_fences(raw)
    ex_marker = prompts.MDX_DELIM_EXERCISES
    mdx_marker = prompts.MDX_DELIM_MDX

    ex_text = None
    if ex_marker in text:
        before, _, after = text.partition(ex_marker)
        ex_text = after
        text = before
    if mdx_marker in text:
        text = text.split(mdx_marker, 1)[1]
    return text, ex_text


def _parse_exercises(ex_text: str) -> tuple[list[dict], str | None]:
    """json.loads the exercises array; tolerate a code fence or trailing prose."""
    candidate = _strip_fences(ex_text).strip()
    start = candidate.find("[")
    end = candidate.rfind("]")
    if start == -1 or end == -1 or end < start:
        return [], "no exercises JSON array found"
    blob = candidate[start : end + 1]
    try:
        data = json.loads(blob)
    except json.JSONDecodeError:
        # Common LLM slip: LaTeX in JSON with single backslashes ("$\sqrt{2}$").
        # Double any backslash that isn't a valid JSON escape, then retry.
        try:
            data = json.loads(_repair_json_backslashes(blob))
        except json.JSONDecodeError as exc:
            return [], f"exercises JSON did not parse ({exc.msg}); skipped"
    if not isinstance(data, list):
        return [], "exercises JSON was not an array; skipped"
    return [d for d in data if isinstance(d, dict)], None


def _repair_json_backslashes(text: str) -> str:
    """Double backslashes that aren't part of a valid JSON escape sequence."""
    return re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", text)


def _normalize_math(text: str) -> str:
    r"""Nudge any model's math delimiters to the KaTeX convention the skill uses.

    Converts LaTeX `\[ … \]` → `$$ … $$` and `\( … \)` → `$ … $` so the output
    renders with remark-math/KaTeX regardless of which delimiters the model
    chose. Leaves existing `$…$`/`$$…$$` untouched.
    """
    text = re.sub(r"\\\[(.+?)\\\]", lambda m: f"$${m.group(1).strip()}$$", text, flags=re.S)
    text = re.sub(r"\\\((.+?)\\\)", lambda m: f"${m.group(1).strip()}$", text, flags=re.S)
    return text


def _strip_fences(text: str) -> str:
    """Remove a wrapping ```lang ... ``` fence if the model added one."""
    t = text.strip()
    if t.startswith("```"):
        first_nl = t.find("\n")
        if first_nl != -1:
            t = t[first_nl + 1 :]
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    return t
