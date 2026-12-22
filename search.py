"""search.py - finds the texts that are closest to your question."""
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

try:
    from sentence_transformers import SentenceTransformer
    meaning_model = SentenceTransformer("intfloat/multilingual-e5-small")
except ImportError:
    meaning_model = None  # not installed yet? we still have word search


class Search:
    def __init__(self, texts):
        self.texts = texts
        # Way 1: same WORDS
        self.word_tool = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True,
                                         stop_words="english")
        self.word_table = self.word_tool.fit_transform(texts)
        # Way 2: same MEANING
        self.meaning_table = None
        if meaning_model:
            self.meaning_table = meaning_model.encode(
                ["passage: " + t for t in texts], normalize_embeddings=True)

    def find(self, question, how_many=5):
        """Return a list of (position, score), best first."""
        words = (self.word_table @ self.word_tool.transform([question]).T).toarray()[:, 0]
        order = np.argsort(-words)
        points = np.zeros(len(self.texts))
        points[order] += 1 / (60 + np.arange(len(order)))
        if self.meaning_table is not None:
            q = meaning_model.encode(["query: " + question], normalize_embeddings=True)[0]
            order = np.argsort(-(self.meaning_table @ q))
            points[order] += 1 / (60 + np.arange(len(order)))
        best = np.argsort(-points)[:how_many]
        return [(int(i), float(points[i])) for i in best]
