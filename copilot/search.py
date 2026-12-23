"""Keyword search with BM25, written out in full so every step is visible.

BM25 is the ranking formula behind most search engines. For each word in the
question it asks two things:
  - Is the word rare across all documents? (rare words like "seal" matter more
    than common ones like "device")  -> the IDF part
  - How often does the word appear in this document, compared with how long the
    document is? (more mentions help, but with diminishing returns) -> the TF part
A document's score is the sum over the question's words.
"""

import math
import re
from collections import Counter

# Very common words that carry no meaning for search.
STOP_WORDS = set(
    "a an and are as at be by for from has have how in is it its of on or that the "
    "this to was were what when where which who why will with did do does any all "
    "there their they them can could should would about into than then these those".split()
)


def simple_stem(word):
    """Strip a plural 's' so 'complaints' matches 'complaint' (but keep 'glass', 'process')."""
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokenize(text):
    """Lowercase, keep letters/digits/dots (so '820.100' stays one token), drop stop words."""
    words = re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text.lower())
    return [simple_stem(w) for w in words if w not in STOP_WORDS]


class BM25Index:
    def __init__(self, documents, k1=1.5, b=0.75):
        self.documents = documents
        self.k1 = k1   # how quickly repeated words stop adding score
        self.b = b     # how much long documents are penalised

        # Index the title too: it holds the firm name and the recall number.
        self.term_counts = [Counter(tokenize(d["title"] + " " + d["text"])) for d in documents]
        self.lengths = [sum(c.values()) for c in self.term_counts]
        self.average_length = sum(self.lengths) / len(self.lengths)

        # How many documents contain each word.
        document_frequency = Counter()
        for counts in self.term_counts:
            document_frequency.update(counts.keys())
        n = len(documents)
        self.idf = {
            word: math.log(1 + (n - df + 0.5) / (df + 0.5))
            for word, df in document_frequency.items()
        }

    def score(self, query_words, i):
        counts = self.term_counts[i]
        length_ratio = self.lengths[i] / self.average_length
        total = 0.0
        for word in query_words:
            tf = counts.get(word, 0)
            if tf == 0:
                continue
            tf_part = tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * length_ratio))
            total += self.idf[word] * tf_part
        return total

    def search(self, query, top_k=5, kind=None, year=None, root_cause=None):
        """Return the top_k (score, document) pairs, best first.

        Optional filters: kind ("recall" or "regulation"), year ("2024"),
        root_cause ("Process control").
        """
        query_words = tokenize(query)
        results = []
        for i, doc in enumerate(self.documents):
            if kind and doc["kind"] != kind:
                continue
            if year and doc["meta"].get("year") != str(year):
                continue
            if root_cause and doc["meta"].get("root_cause", "").lower() != root_cause.lower():
                continue
            s = self.score(query_words, i)
            if s > 0:
                results.append((s, doc))
        results.sort(key=lambda pair: pair[0], reverse=True)
        return results[:top_k]

    def coverage(self, query, doc):
        """How much of the question the document covers, from 0 to 1.

        Each question word counts by its IDF (rare words count more). Words that
        appear in no document at all (like "pizza") get the highest IDF, so a
        question about something absent from the records scores low here even
        if a few common words match.
        """
        query_words = set(tokenize(query))
        if not query_words:
            return 0.0
        max_idf = max(self.idf.values())
        doc_words = set(tokenize(doc["title"] + " " + doc["text"]))
        total = sum(self.idf.get(w, max_idf) for w in query_words)
        found = sum(self.idf.get(w, max_idf) for w in query_words if w in doc_words)
        return found / total

    def get(self, doc_id):
        for doc in self.documents:
            if doc["id"].lower() == doc_id.lower():
                return doc
        return None
