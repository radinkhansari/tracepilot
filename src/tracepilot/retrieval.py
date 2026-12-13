"""Deterministic lexical retrieval and rank fusion."""
from collections import Counter
from math import log
import re
from tracepilot.domain import Evidence

def tokens(text):
    return re.findall(r"[a-z0-9_]+", text.lower())

def bm25(query: str, evidence: tuple[Evidence, ...], k: int = 10):
    if k < 1:
        raise ValueError("k must be positive")
    if not evidence:
        return []
    docs = [tokens(f"{e.service} {e.content}") for e in evidence]
    avg = sum(map(len, docs)) / len(docs) or 1
    terms = sorted(set(tokens(query)))
    counts_by_doc = [Counter(doc) for doc in docs]
    inverse_frequency = {}
    for term in terms:
        frequency = sum(term in counts for counts in counts_by_doc)
        inverse_frequency[term] = log(1 + (len(docs) - frequency + .5) / (frequency + .5))
    scored = []
    for item, doc, counts in zip(evidence, docs, counts_by_doc):
        score = sum(inverse_frequency[t] *
                    counts[t]*2.2/(counts[t]+1.2*(.25+.75*len(doc)/avg))
                    for t in terms if counts[t])
        if score > 0:
            scored.append((item.id, score))
    return sorted(scored, key=lambda x: (-x[1], x[0]))[:k]

def fuse(*rankings: list[str], k: int = 10):
    if k < 1:
        raise ValueError("k must be positive")
    scores = Counter()
    for ranking in rankings:
        for i, key in enumerate(dict.fromkeys(ranking), 1):
            scores[key] += 1/(60+i)
    return sorted(scores, key=lambda key: (-scores[key], key))[:k]
