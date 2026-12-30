"""Local text embeddings."""

from typing import List, Protocol

# The BGE v1.5 model card recommends this prefix for short queries that search
# longer passages. Passages are embedded without a prefix.
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder(Protocol):
    """What the vector index needs from an embedding model."""

    def embed_passages(self, texts: List[str]) -> List[List[float]]: ...

    def embed_query(self, text: str) -> List[float]: ...


class LocalEmbedder:
    """Sentence-transformers model that runs on this machine."""

    def __init__(self, model_name: str):
        # Imported here because it loads PyTorch, which takes seconds.
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)
        self.query_prefix = BGE_QUERY_PREFIX if "bge-" in model_name.lower() else ""

    def embed_passages(self, texts: List[str]) -> List[List[float]]:
        return self.model.encode(texts, normalize_embeddings=True).tolist()

    def embed_query(self, text: str) -> List[float]:
        return self.model.encode(self.query_prefix + text, normalize_embeddings=True).tolist()
