"""Optional CPU inference from explicitly provisioned local model directories."""
from pathlib import Path

class LocalModels:
    def __init__(self, embedding_path, reranking_path=None):
        paths=[embedding_path]+([reranking_path] if reranking_path else [])
        if not all(Path(p).is_dir() for p in paths):
            raise ValueError("Supply existing local model directories")
        from sentence_transformers import SentenceTransformer, CrossEncoder
        self.encoder=SentenceTransformer(str(embedding_path),device="cpu",local_files_only=True,trust_remote_code=False)
        self.reranker=CrossEncoder(str(reranking_path),device="cpu",local_files_only=True,trust_remote_code=False) if reranking_path else None

    def embed(self,texts):
        return self.encoder.encode(texts,normalize_embeddings=True,show_progress_bar=False).tolist()

    def rerank(self,pairs):
        if self.reranker is None:
            raise ValueError("No reranker configured")
        return self.reranker.predict(pairs,show_progress_bar=False).tolist()
