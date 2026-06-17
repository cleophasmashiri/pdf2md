"""pdf2md — local-Ollama PDF→Markdown/MDX converter, modeled on the pdf2mdx skill.

The program is deterministic plumbing: it resolves inputs, renders pages, drives
a user-selected local Ollama model to transcribe them following the pdf2mdx
ruleset, then assembles and validates the output. No cloud AI is used.
"""

__version__ = "0.1.0"
