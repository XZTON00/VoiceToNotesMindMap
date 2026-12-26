from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .stopwords import get_stopwords
from .text_processor import tokenize_words


@dataclass(frozen=True)
class Keyword:
    word: str
    weight: float  # normalized 0..1


def extract_keywords(text: str, language: str = "en-us", top_n: int = 15,
                     min_word_length: int = 3) -> list[Keyword]:
    """Stopword-filtered term frequency; ties favor longer (more topical) words."""
    stopwords = get_stopwords(language)
    tokens = [w for w in tokenize_words(text)
              if len(w) >= min_word_length and w not in stopwords and not w.isdigit()]
    if not tokens:
        return []
    counts = Counter(tokens)
    max_count = max(counts.values())
    ranked = sorted(counts.items(), key=lambda item: (-item[1], -len(item[0])))[:top_n]
    return [Keyword(word=w, weight=round(c / max_count, 3)) for w, c in ranked]


def extract_keywords_per_paragraph(paragraphs: list[str], language: str = "en-us",
                                   top_n_per_paragraph: int = 3) -> list[list[Keyword]]:
    return [extract_keywords(p, language=language, top_n=top_n_per_paragraph) for p in paragraphs]


def pick_main_topic(paragraphs: list[str], language: str = "en-us") -> str:
    keywords = extract_keywords(" ".join(paragraphs), language=language, top_n=1)
    return keywords[0].word.capitalize() if keywords else "Main Topic"
