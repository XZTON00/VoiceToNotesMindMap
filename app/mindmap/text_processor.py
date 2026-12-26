from __future__ import annotations

import re

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।۔])\s+")
_WORD_RE = re.compile(r"[\w']+", re.UNICODE)


def split_sentences(paragraph: str) -> list[str]:
    cleaned = paragraph.strip()
    if not cleaned:
        return []
    return [p.strip() for p in _SENTENCE_SPLIT_RE.split(cleaned) if p.strip()]


def split_paragraphs(text: str, sentences_per_paragraph: int = 4) -> list[str]:
    """Split on blank lines; if the text has none (typical for raw speech output),
    group sentences into chunks."""
    explicit = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if len(explicit) > 1:
        return explicit
    sentences = split_sentences(text)
    if not sentences:
        return []
    return [" ".join(sentences[i:i + sentences_per_paragraph])
            for i in range(0, len(sentences), sentences_per_paragraph)]


def tokenize_words(text: str) -> list[str]:
    return [w.lower() for w in _WORD_RE.findall(text)]
