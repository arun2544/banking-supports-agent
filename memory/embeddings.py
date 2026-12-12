from .config import cfg

"""Embedding model. Uses the same HuggingFace model as the notebook; falls back to a hashing embedder
(offline, deterministic) so tests and demos run without downloads. Force with MEMORY_EMBEDDINGS=hash."""
import hashlib
import logging
import os
import re
from functools import lru_cache

import numpy as np



log = logging.getLogger("memory")


class HashEmbedder:
    dim = 384

    def embed_query(self, text: str) -> list[float]:
        v = np.zeros(self.dim, dtype=np.float32)
        for tok in re.findall(r"[a-z0-9]+", text.lower()):
            v[int(hashlib.md5(tok.encode()).hexdigest(), 16) % self.dim] += 1.0
        return v.tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(t) for t in texts]


@lru_cache(maxsize=1)
def get_embedder():
    if os.getenv("MEMORY_EMBEDDINGS", "hf").lower() == "hash":
        return HashEmbedder()
    try:
        from langchain_huggingface import HuggingFaceEmbeddings
        return HuggingFaceEmbeddings(model_name=cfg.EMBEDDING_MODEL)
    except Exception as e:  # pragma: no cover
        log.warning("HF embeddings unavailable (%s); using hash embedder", e)
        return HashEmbedder()


#==============================================================================
