# pdf2md

Convert PDF(s) to **Markdown** or **MDX** using a **local Ollama model** — no
cloud AI. Modeled on the `pdf2mdx` Claude skill: it renders each page to an image
and asks a local **vision** model to transcribe it following the skill's
formatting rules (faithful LaTeX math, GitHub tables, JSX-safe MDX, and — for
MDX — the prose-+-`<mdxExerciseButton>` exercise model with a companion
`exercises.json`).

The program itself is deterministic plumbing (render → prompt → assemble →
validate). **The transcription is done by the local model you choose**, so
accuracy is bounded by that model (see *Limits*).

## Install

```bash
cd pdf2md
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

Requirements:
- **poppler** on PATH (`pdftoppm`, `pdftotext`, `pdfinfo`) — macOS: `brew install poppler`.
- **Ollama** running locally with a model pulled. For the default image mode use a
  **vision** model, e.g. `ollama pull llama3.2-vision` (or `qwen2.5vl`, `minicpm-v`).

Copy `.env.example` to `.env` and set `OLLAMA_MODEL` (and `OLLAMA_HOST` if not the
default `http://localhost:11434`). CLI flags override `.env`.

## Usage

```bash
pdf2md -f <pdf-or-folder> [--pages A-B | --chapters A-B] \
       --format md|mdx --output <folder> \
       [--model NAME] [--ollama-host URL] [--dpi 150] \
       [--input-mode image|text] [--verify] [--raw] [--crosscheck] [--strict]
```

- `-f` — a PDF file, or a folder (every `*.pdf` in it is converted).
- `--pages A-B` — 1-based **PDF** page range (e.g. `18-59`).
- `--chapters A-B` — 1-based chapter range, resolved from the PDF's outline
  (bookmarks). Errors clearly if the PDF has no outline — use `--pages` then.
- `--format md` → one `<stem>.md` per PDF.
- `--format mdx` → an importable package per PDF: `book.json` +
  `chapters/<slug>.mdx` + `exercises.json`.
- `--input-mode text` — send the extracted text layer instead of page images
  (for text-only models; lower fidelity, no math reconstruction).
- `--verify` — **self-correction pass.** After drafting each page, re-show the
  page image plus the draft and ask the model to fix wrong math, dropped text and
  repetition. Roughly doubles runtime (two model calls/page); image mode only.
  The single biggest quality lever short of a bigger model — it gives a one-shot
  model the second look it otherwise never gets. Falls back to the draft if the
  correction returns suspiciously short.
- `--raw` — skip the default post-processing of `md` output (running-header
  stripping + duplicate-paragraph collapse). Use to inspect the model's raw text.
- `--crosscheck` — also write `<stem>.proofread.md`, diffing the model's prose
  against the PDF's text layer to flag pages with dropped/invented words. A
  targeted proofreading list (it can't judge math — that's the text layer's blind
  spot).
- `--strict` — exit non-zero if validation finds any issue.

> **Getting the `md` better.** The accuracy ceiling is the model, but these close
> the gap a lot: pick the strongest vision model that fits your RAM
> (`qwen2.5vl:7b` ≫ `gemma4` ≫ `llama3.2-vision` for math), add `--dpi 200`, and
> add `--verify` for a self-correcting second pass. Post-processing of `md` is on
> by default; add `--crosscheck` to get a proofreading report. Recommended:
> `--model qwen2.5vl:7b --dpi 200 --verify --crosscheck`.

### Examples

```bash
# A chapter range of a textbook → MDX package, with a vision model
pdf2md -f book.pdf --chapters 1-2 --format mdx --output ./out --model llama3.2-vision

# A page range → single Markdown file
pdf2md -f book.pdf --pages 18-59 --format md --output ./out

# Every PDF in a folder
pdf2md -f ./pdfs --format md --output ./out
```

## How it works

The pipeline is deterministic plumbing around one model call per page (two with
`--verify`). End to end:

```mermaid
flowchart TD
    A[PDF + flags] --> B{Select pages}
    B -->|--chapters| C[Read outline / bookmarks<br/>resolve chapter → page span]
    B -->|--pages| D[Parse page range]
    B -->|neither| E[Whole document]
    C --> F[Units: title + page span]
    D --> F
    E --> F

    F --> G{Input mode}
    G -->|image default| H[pdftoppm: render each page → PNG<br/>downscale to ≤1500px]
    G -->|text| I[pdftotext: extract text layer]
    H --> J[Per-page transcription loop]
    I --> J

    J --> K{Format}
    K -->|md| L[Assemble: H1 + citation + page bodies<br/>→ one stem.md]
    K -->|mdx| M[Assemble JSX-safe chapters<br/>+ collect exercises]

    L --> N{--clean?<br/>on by default}
    N -->|yes| O[Post-process:<br/>strip running headers,<br/>collapse dup paragraphs]
    N -->|--raw| P[leave as-is]
    O --> Q[stem.md]
    P --> Q

    M --> R[Write package:<br/>book.json + chapters/*.mdx<br/>+ exercises.json]
    R --> S[Validate: balanced svg/mermaid,<br/>button↔exercise ids]
    S --> T[MDX package]

    Q --> U{--crosscheck?}
    T --> U
    U -->|yes| V[Diff prose vs text layer<br/>→ stem.proofread.md]
    U -->|no| W[Done]
    V --> W
```

Each page is transcribed by the model from the rendered **image** (not the text
layer), so equations and figures survive. `--verify` adds a second, self-correcting
call:

```mermaid
sequenceDiagram
    participant P as Pipeline
    participant O as Ollama (vision model)
    participant X as Parser

    P->>O: system(transcription rules) + page image
    O-->>P: draft markdown/MDX
    opt --verify
        P->>O: VERIFY system + page image + draft
        O-->>P: corrected text
        Note over P: keep draft if correction<br/>comes back <50% length
    end
    P->>X: raw text
    X->>X: strip code fences, normalise \( \) \[ \] → $ $$
    alt MDX
        X->>X: split <<<MDX>>> / <<<EXERCISES>>><br/>parse exercises JSON (repair backslashes)
    end
    X-->>P: PageChunk(body, exercises, warnings)
```

The accuracy of the transcription step is bounded by the local model (see
*Limits* and *Model comparison*); everything around it — selection, rendering,
parsing, assembly, cleanup, validation — is deterministic.

## What it produces

- **md**: GitHub-Flavored Markdown — headings, LaTeX math, pipe tables, figures
  as captions/`*[Photo: …]*`.
- **mdx**: the `pdf2mdx` package shape. Chapters are JSX-safe MDX (escaped `<`,
  `{`, `}`, currency `\$`, isolated `$$` fences, SVG-as-JSX / Mermaid). Each
  answerable exercise appears as faithful prose with a
  `<mdxExerciseButton id="…" title="…" />`, and its auto-gradable version (8
  question types; drawing tasks converted to numeric/MC) lands in
  `exercises.json`. Output is validated with the skill's step-7 checks.

DB import is **out of scope** — this tool only writes files.

## Limits (be honest)

- **Accuracy is bounded by the local model.** A strong vision model approximates
  the skill; a weak or text-only model mostly reformats and won't reliably
  reconstruct math or redraw diagrams. This is not Claude-level out of the box.
- The `exercises.json` heuristic (including drawing→answerable conversion)
  depends on the model and may be weaker than the skill.
- Requires Ollama + a pulled model and poppler on PATH.

## Model comparison — Cambridge IGCSE International Mathematics

All local runs below converted the **same pages (PDF 28–32: Hindu mathematicians →
sets → surds)** of *Cambridge IGCSE International Mathematics* (Pimentel & Wall),
so the rows are directly comparable. The **Claude** column is the reference
output produced by the cloud `pdf2mdx` skill (Anthropic Claude, run via Claude
Code) — the quality bar the local models are measured against, not something this
CLI produces.

### Benchmark machine

All local timings and the model-size ceiling below are from this machine:

| | |
| --- | --- |
| **Chip** | Apple M4 Pro |
| **Memory** | 24 GB unified (shared CPU/GPU) |
| **OS** | macOS (Darwin 25.5) |
| **Runtime** | Ollama (Metal backend), models `Q4_K_M`-quantized |

The 24 GB unified-memory budget is the binding constraint: `qwen2.5vl:7b` (~6 GB)
runs comfortably, but `qwen2.5vl:32b` (Q4 ≈ 20 GB) won't fit alongside macOS
without heavy swapping — so **7B is the practical maximum here**, and further
quality has to come from `--verify` / process rather than a bigger model. A
machine with more unified memory (or a discrete 24 GB+ GPU) could run the 32B/72B
tiers and would narrow the gap to Claude further. Local throughput on this box was
roughly **2–3 min/page at `--dpi 200`** (image render + one model call); `--verify`
doubles that.

### Settings that mattered

Two non-model levers moved quality a lot and are now the recommended defaults:

- **Render `--dpi 200`** (up from 150) — sharpens roots/subscripts; fixed e.g. a
  `√32` misread.
- **Decoding params** (set in `ollama_client.py`):
  `temperature 0.2, top_p 0.9, repeat_penalty 1.3, repeat_last_n 256, num_ctx 8192`.
  ⚠️ **`temperature 0` is harmful** — greedy decoding makes vision models collapse
  into a sentence-repetition loop they cannot escape (observed: one sentence
  emitted ~270×, then a hallucinated fake "Practice Problems / Answer Key"
  section). A low-but-nonzero temperature + a repeat penalty is what prevents it.

#### What these decoding parameters mean

A vision model doesn't "read out" the page — at each step it produces a
*probability distribution* over the next token (word-piece) and then *samples* one.
These knobs (all standard Ollama options) shape that sampling. For transcription
you want the model to faithfully copy what's on the page, not write creatively, so
most are tuned toward determinism — but not all the way, for the reason above.

- **`temperature` (0.2)** — how random the choice is. `0` always takes the single
  most-likely token (greedy/deterministic); higher values flatten the odds so less
  likely tokens get picked, i.e. more "creative" but more error-prone. Low keeps it
  faithful; **exactly 0 is a trap** because a greedy model that starts repeating a
  phrase has no randomness to break out, so it loops forever. `0.2` is low enough to
  stay accurate, high enough to escape loops.
- **`top_p` (0.9) — "nucleus sampling"** — before sampling, keep only the most
  likely tokens whose probabilities add up to 90%, and discard the long tail of
  unlikely ones. This stops rare garbage tokens from ever being chosen while still
  allowing the small variation `temperature` needs. (`top_p 1.0` = consider
  everything; lower = stricter.)
- **`repeat_penalty` (1.3)** — actively lowers the probability of tokens that have
  appeared recently, discouraging the model from repeating itself. `1.0` = off;
  `1.3` is a fairly strong penalty, deliberately chosen to break the repetition
  loops these models fall into.
- **`repeat_last_n` (256)** — how far back the repeat penalty looks, in tokens.
  A sentence is ~20–30 tokens, so the Ollama default of 64 only "remembers" the last
  two or three and misses a sentence repeating every few lines; `256` (≈10+
  sentences) is enough to catch and penalize sentence-level loops.
- **`num_ctx` (8192) — the context window** — the total tokens the model can hold at
  once: the prompt **+** the page image's tokens **+** everything it generates. A
  dense, full page can exceed the small default, which silently *truncates* the
  transcription mid-page; `8192` gives ample headroom so nothing is dropped.

(`--dpi` is **not** a decoding param — it's the image render resolution, set before
the model ever sees the page. Higher DPI = a sharper image = better OCR of small
notation, at the cost of slower processing.)

### Overall

| Model | Config | Verdict | Faithful prose | LaTeX math | Structure / headings | Figures | Exercises |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **llama3.2-vision:11b** | default | ❌ Unusable | none — placeholder `…` & invented titles | none | hallucinated | none | none |
| **gemma4:9b** | default temp (~0.8) | ⚠️ Usable, error-prone | good | mostly correct, some wrong | flat | `*Figure:*` captions | plain prose, some dup |
| **gemma4:9b** | `temp 0` | ❌ Worse | collapses | repetition loop + fake sections | broken | — | hallucinated |
| **gemma4:9b** | `temp 0.2` + repeat-penalty, dpi 200 | ✅ Good (local) | good | structurally clean, residual arithmetic errors | reasonable | captions | plain prose |
| **qwen2.5vl:7b** | `temp 0.2` + repeat-penalty, dpi 200 | ✅✅ **Best local** | very good | most multi-step math correct; own notation quirk | good | captions | plain prose |
| **Claude (pdf2mdx skill)** | cloud reference | 🏆 Gold standard | verbatim | fully correct, `aligned` blocks | syllabus map + sections table + numbered sections | 11 redrawn `<svg>` + `*[Photo:]*` | interactive `<MdxExercise>` w/ auto-grading |

### Same-content accuracy spot-check (PDF p.28–32)

| Test point | Correct answer | llama3.2-vision | gemma4 (tuned) | qwen2.5vl:7b | Claude |
| --- | --- | --- | --- | --- | --- |
| "overdrawn at the bank" | overdrawn | ✗ junk | ✗ `oweddrawn` | ✓ overdrawn | ✓ overdrawn |
| Bhascara's sin(A+B) | `sin A cos B + cos A sin B` | ✗ | ✗ dropped | ✓ | ✓ |
| Pythagoras hypotenuse AC | `√2` | ✗ | ✗ `AC=2` (12²+12²=2) | ✓ `AC=√2` | ✓ `√2` |
| Simplify √363 | `11√3` | ✗ | ✗ `√36=…=33` nonsense | ✓ `11√3` | ✓ `11√3` |
| `(2+√3)(3−√3)` | `3+√3` | ✗ | ✗ `6+√3` | ✓ `3+√3` | ✓ `3+√3` |
| Root example `ⁿ√32=2` | `⁵√32=2` | ✗ | ✗ `√32=4√2` | ✗ `³√32=2` | ✓ `⁵√32=2` |
| Repetition / hallucination | none | ✗ total | ✓ none | ✓ none | ✓ none |

**Takeaways.** Among **local, no-cloud** models: `llama3.2-vision` is unusable on
math pages; `gemma4` is workable but invents arithmetic; **`qwen2.5vl:7b` is the
best local choice** — it fixes the multi-step arithmetic, with a residual quirk of
occasionally reading `√` as an *n*-th root (`\sqrt[17]{17}`) and dropping `√` in
dense fraction lists. None match **Claude**, which additionally rebuilds the
syllabus map, redraws diagrams as SVG, emits auto-gradable interactive exercises,
and flags/repairs garbled source rows. For faithful local output use:

```bash
pdf2md -f book.pdf --pages 27-157 --format md --output ./out \
       --model qwen2.5vl:7b --dpi 200
```

### Why the local models can't match Claude

The gap is not "bad prompting" — the same prompt drives both. It comes from five
structural differences, in rough order of impact:

1. **Parameter scale.** The local models are 7–11B parameters; Claude Opus is far
   larger. Faithful transcription of a math page is a *reasoning* task — e.g.
   Pythagoras needs "square 1, square 1, add → 2, take √ → √2" held across four
   steps. Small models lose intermediate state and emit a plausible-but-wrong
   value (`AC=2`, `√36=33`). Scale is what buys reliable multi-step arithmetic.

2. **4-bit quantization.** These are `Q4_K_M` builds (~4 bits/weight) chosen to fit
   in VRAM. Quantization blunts exactly the fine distinctions that matter here —
   numeric precision and OCR discrimination of near-identical glyphs (`√` vs ⁿ√,
   subscripts, `2` vs `²`). That's the source of qwen's `\sqrt[17]{17}` slips.

3. **Weaker vision encoders.** The local ViT/mllama image encoders run at lower
   effective resolution and were trained on less document/OCR data than Claude's.
   Raising `--dpi` to 200 helps the encoder but can't add resolution it doesn't
   have — so dense notation still degrades.

4. **Single-pass, no verification.** This CLI is deterministic plumbing: render →
   **one** chat turn per page → assemble. There is no chain-of-thought, no
   self-check, no re-reading. Claude (via the skill) *reasons* about the page,
   sanity-checks its own math, and notices when an answer is impossible — that's
   why the reference even flags-and-repairs garbled source rows. A one-shot
   forward pass has no chance to catch its own error.

5. **No cross-page / agentic context.** The local model sees one isolated page
   image with no memory of the others. Claude works the whole document: it maps
   the table of contents, derives the page offset, builds the syllabus list and
   the sections table, numbers sections consistently, redraws figures as SVG, and
   generates auto-gradable exercises. Those outputs require *planning across
   pages* and tool use — impossible for a stateless per-page call regardless of
   model quality.

A sixth, smaller factor: small models follow long multi-constraint format specs
only partially (they kept running headers, under-built exercise structure) and
are more prone to greedy-decoding repetition loops — which is why the temperature
/ repeat-penalty tuning above was necessary just to make them stable.

The practical implication: tuning (model choice, DPI, decoding) closes the
*structural/formatting* gap, but the *reasoning and document-level* gap is
inherent to running a small, quantized, single-pass model locally. That ceiling
is the price of "no cloud AI."

> Note on chapter selection: this particular PDF's bookmarks are one-per-page
> (`zoompage1`, …), so `--chapters` resolves to the wrong pages — use `--pages`
> (printed page + 9 = PDF page for this book).
