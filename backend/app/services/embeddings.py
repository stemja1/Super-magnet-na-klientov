"""Local embeddings + vector store (FAISS with numpy fallback).

Real model: sentence-transformers (multilingual) when installed (see
requirements-llm.txt). Otherwise a deterministic hashing embedder keeps the
module fully runnable offline / in CI. FAISS is used when available; otherwise
brute-force cosine/L2 search over an in-memory numpy matrix.
"""
from __future__ import annotations

import hashlib
import os
import json
import io
from pathlib import Path
from threading import RLock
from app.private import write_private
import re
from typing import Any, Dict, List, Optional

import numpy as np

EMBED_DIM = 256


class LocalEmbedder:
    def __init__(self) -> None:
        self.dim = EMBED_DIM
        self._st = True if os.getenv("EMBEDDINGS_DISABLED") != "1" else False
        self._maybe_load()

    def _maybe_load(self) -> None:
        if self._st is not True:
            return
        try:
            from sentence_transformers import SentenceTransformer

            self._st = SentenceTransformer(
                os.getenv("EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2"),
                local_files_only=True,
            )
            self.dim = self._st.get_sentence_embedding_dimension()
        except Exception:
            self._st = False

    def embed(self, texts: List[str]) -> np.ndarray:
        self._maybe_load()
        if self._st:
            arr = self._st.encode(texts, normalize_embeddings=True)
            return np.asarray(arr, dtype=np.float32)
        return self._hash_embed(texts)

    def _hash_embed(self, texts: List[str]) -> np.ndarray:
        X = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            toks = set(re.findall(r"\w+", t.lower()))
            for tok in toks:
                h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
                X[i, h % self.dim] += 1.0
            norm = np.linalg.norm(X[i])
            if norm > 0:
                X[i] /= norm
        return X


class VectorStore:
    def __init__(self, path: Optional[str] = None) -> None:
        self.path = Path(path or os.getenv("EMBEDDINGS_PATH", "embeddings_store.npz"))
        if self.path.suffix == ".pkl":
            self.path = self.path.with_suffix(".npz")
        self.lock = RLock()
        self.texts = {}
        self.dim = EMBED_DIM
        self.ids: List[str] = []
        self.meta: List[Dict[str, Any]] = []
        self._np = np.zeros((0, self.dim), dtype=np.float32)
        self._index = None
        self._load()

    # ---- FAISS (optional) ----
    def _ensure_index(self, dim: int) -> None:
        try:
            import faiss

            self._index = faiss.IndexFlatIP(dim)
            if self._np.shape[0]:
                self._index.add(self._np)
        except Exception:
            self._index = None

    def upsert(self, vector, doc_id, text, metadata):
        with self.lock:
            if self.ids and self.dim != len(vector):
                raise ValueError("Reindex documents for the new embedding model")
            ids = self.ids.copy()
            meta = self.meta.copy()
            texts = {**self.texts, doc_id: text}
            if doc_id in ids:
                idx = ids.index(doc_id)
                vectors = self._np.copy()
                vectors[idx] = vector
                meta[idx] = metadata
            else:
                ids.append(doc_id)
                meta.append(metadata)
                vectors = np.vstack([self._np, vector]) if self.ids else vector.reshape(1, -1)
            buf = io.BytesIO()
            np.savez(buf, vectors=vectors, docs=json.dumps([ids, meta, texts]))
            write_private(self.path, buf.getvalue())
            self.ids, self.meta, self.texts = ids, meta, texts
            self.dim, self._np = len(vector), vectors
            self._ensure_index(self.dim)

    def search(self, q, top_k=5):
        with self.lock:
            if self.ids and self.dim != q.shape[-1]:
                raise ValueError("Reindex documents for the new embedding model")
            return self._search(q, top_k)

    def _search(self, q, top_k):
        q = np.asarray(q, dtype=np.float32)
        if q.ndim == 1:
            q = q.reshape(1, -1)
        if self._np.shape[0] == 0:
            return []
        if self._index is not None:
            k = min(top_k, self._np.shape[0])
            D, I = self._index.search(q, k)
            out = []
            for dist, idx in zip(D[0], I[0]):
                if idx < 0:
                    continue
                out.append(
                    {"id": self.ids[idx], "metadata": self.meta[idx], "score": float(dist)}
                )
            return out
        sims = self._np @ q[0]
        k = min(top_k, len(sims))
        top = np.argsort(-sims)[:k]
        return [
            {"id": self.ids[i], "metadata": self.meta[i], "score": float(sims[i])}
            for i in top
        ]

    def _load(self):
        if self.path.exists():
            with np.load(self.path, allow_pickle=False) as archive:
                self.ids, self.meta, self.texts = json.loads(archive["docs"].item())
                self._np = archive["vectors"]
                self.dim = self._np.shape[1]
                self._ensure_index(self.dim)


embedder = LocalEmbedder()
store = VectorStore()
