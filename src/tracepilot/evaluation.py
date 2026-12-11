"""Rank-aware retrieval metrics, independent of model providers."""
from math import log2

def evaluate_ranking(ranking, relevant, k=10):
    if k < 1:
        raise ValueError("k must be positive")
    gold=set(relevant)
    ids=list(dict.fromkeys(ranking))[:k]
    hits=[int(key in gold) for key in ids]
    dcg=sum(hit/log2(i+2) for i,hit in enumerate(hits))
    ideal=sum(1/log2(i+2) for i in range(min(k,len(gold))))
    return {"precision_at_k":sum(hits)/k,
            "recall_at_k":sum(hits)/len(gold) if gold else None,
            "mrr":next((1/(i+1) for i,hit in enumerate(hits) if hit),0.0),
            "ndcg":dcg/ideal if ideal else None}
