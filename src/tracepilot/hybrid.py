"""Dependency-injected dense retrieval and optional local cross-encoder."""
from math import sqrt, isfinite
from tracepilot.retrieval import bm25, fuse

def hybrid_search(query, evidence, embed, rerank=None, k=10):
    if k<1:
        raise ValueError("k must be positive")
    if not evidence:
        return []
    if len({e.id for e in evidence})!=len(evidence):
        raise ValueError("Duplicate evidence IDs")
    texts=[e.content for e in evidence]
    vectors=list(embed([query,*texts]))
    if len(vectors)!=len(evidence)+1:
        raise ValueError("Embedding count mismatch")
    q,*docs=vectors
    def cosine(v):
        if len(v)!=len(q) or not all(isfinite(x) for x in [*q,*v]):
            raise ValueError("Invalid embedding")
        denom=sqrt(sum(x*x for x in q)*sum(x*x for x in v))
        return sum(a*b for a,b in zip(q,v))/denom if denom else 0
    dense_scores=[(e.id,cosine(v)) for e,v in zip(evidence,docs)]
    dense=[key for key,score in sorted(dense_scores,key=lambda x:(-x[1],x[0])) if score>0]
    candidates=fuse([key for key,_ in bm25(query,evidence,k*5)],dense[:k*5],k=k*5)
    if rerank and candidates:
        lookup={e.id:e.content for e in evidence}
        scores=list(rerank([(query,lookup[key]) for key in candidates]))
        if len(scores)!=len(candidates) or not all(isfinite(s) for s in scores):
            raise ValueError("Invalid reranker scores")
        candidates=[key for key,_ in sorted(zip(candidates,scores),key=lambda x:(-x[1],x[0]))]
    return candidates[:k]
