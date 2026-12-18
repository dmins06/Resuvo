from abc import ABC, abstractmethod

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class SemanticMatcher(ABC):
    """Abstract interface for computing semantic similarity (0..100) between two texts."""

    @abstractmethod
    def compute_similarity(self, text_a: str, text_b: str) -> float:
        """Compute semantic similarity score bounded between 0.0 and 100.0."""


class TfidfSemanticMatcher(SemanticMatcher):
    """Deterministic TF-IDF (1-2 gram, English stop words) cosine similarity matcher."""

    def __init__(self, ngram_range: tuple[int, int] = (1, 2), stop_words: str = "english") -> None:
        self._ngram_range = ngram_range
        self._stop_words = stop_words

    def compute_similarity(self, text_a: str, text_b: str) -> float:
        clean_a = (text_a or "").strip()
        clean_b = (text_b or "").strip()
        if not clean_a or not clean_b:
            return 0.0

        vectorizer = TfidfVectorizer(
            ngram_range=self._ngram_range,
            stop_words=self._stop_words,
        )
        try:
            tfidf_matrix = vectorizer.fit_transform([clean_a, clean_b])
        except ValueError:
            return 0.0

        sim = float(cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0])
        bounded = max(0.0, min(100.0, sim * 100.0))
        return round(bounded, 2)
