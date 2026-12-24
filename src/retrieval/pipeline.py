"""Hybrid retrieval pipeline supporting configs A, B, C, and D.

Modes:
- A: Vector-only (dense FAISS, BAAI/bge-small-en-v1.5)
- B: BM25-only (rank_bm25 with code-preserving tokenizer)
- C: Hybrid (BM25 top 30 + Dense top 30 -> RRF k=60 with exact-ID lexical boost)
- D: Hybrid + Cross-Encoder Rerank (BAAI/bge-reranker-base) + Authority-Aware Ordering + Guardrails
"""
from __future__ import annotations

import json
import pickle
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import faiss
import numpy as np
from rank_bm25 import BM25Okapi

from src.config_loader import get_repo_root, load_settings


class RetrievalMode(str, Enum):
    A_VECTOR_ONLY = "A"
    B_BM25_ONLY = "B"
    C_HYBRID_RRF = "C"
    D_HYBRID_RERANK = "D"


AUTHORITY_RANK: dict[str, int] = {
    "statute": 4,
    "regulator_circular": 3,
    "network_rule": 2,
    "company_policy": 1,
}

# Exact identifier patterns for query routing
_EXACT_ID_RE = re.compile(
    r"(?:\bRBI/\d{4}-\d{2}/\d+\b|\bDPSS\.CO\.PD[\s.]*(?:No\.?\s*)?\d+|\bDBR\.No\.[A-Za-z.]+\d+|"
    r"\b12\s+CFR\s*§?\s*\d+(?:\.\d+)?|\b§\s*\d+(?:\.\d+)*|\b(?:section|clause|rule)\s+\d+(?:\.\d+)*|"
    r"\b\d{1,2}\.\d{1,2}\b|\b\d{4}\b|\bU\d{3}\b|\bpay_[A-Za-z0-9]+\b)",
    re.IGNORECASE,
)

# Tokenizer preserving codes like 10.4, 1005.11, RBI/2019-20/67
_TOKEN_RE = re.compile(r"[a-zA-Z0-9]+(?:[./_-][a-zA-Z0-9]+)*")


def tokenize_for_bm25(text: str) -> list[str]:
    return [m.group(0).lower() for m in _TOKEN_RE.finditer(text)]


def detect_exact_identifiers(query: str) -> list[str]:
    return [m.group(0) for m in _EXACT_ID_RE.finditer(query)]


@dataclass
class RetrievedChunk:
    chunk_id: str
    doc_id: str
    section: str
    page: int
    authority_level: str
    effective_date: str
    text: str
    score: float
    bm25_rank: int | None = None
    dense_rank: int | None = None
    rerank_score: float | None = None
    superseded_by: str = ""


class HybridRetriever:
    """Local BM25 + FAISS + Cross-Encoder retriever backed by .cache/index/."""

    def __init__(self, settings: dict[str, Any] | None = None) -> None:
        self.root: Path = get_repo_root()
        self.settings = settings or load_settings()
        ret_cfg = self.settings.get("retrieval", {})
        paths_cfg = self.settings.get("paths", {})

        self.chunks_path = self.root / paths_cfg.get("chunks_file", "data/processed/chunks.jsonl")
        self.index_dir = self.root / paths_cfg.get("index_dir", ".cache/index")
        self.embedding_model_name = str(ret_cfg.get("embedding_model", "BAAI/bge-small-en-v1.5"))
        self.reranker_model_name = str(ret_cfg.get("reranker_model", "BAAI/bge-reranker-base"))
        self.bm25_top_k = int(ret_cfg.get("bm25_top_k", 30))
        self.dense_top_k = int(ret_cfg.get("dense_top_k", 30))
        self.rrf_k = int(ret_cfg.get("rrf_k", 60))
        self.rerank_top_k = int(ret_cfg.get("rerank_top_k", 5))
        self.lexical_boost = float(ret_cfg.get("exact_id_lexical_boost", 2.0))

        self.chunks: list[dict[str, Any]] = []
        self.bm25: BM25Okapi | None = None
        self.faiss_index: faiss.Index | None = None
        self._embedder: Any = None
        self._reranker: Any = None

    def _get_embedder(self) -> Any:
        if self._embedder is None:
            from sentence_transformers import SentenceTransformer

            self._embedder = SentenceTransformer(self.embedding_model_name, device="cpu")
        return self._embedder

    def _get_reranker(self) -> Any:
        if self._reranker is None:
            from sentence_transformers import CrossEncoder

            self._reranker = CrossEncoder(self.reranker_model_name, device="cpu")
        return self._reranker

    def load_chunks(self) -> list[dict[str, Any]]:
        if not self.chunks_path.exists():
            return []
        self.chunks = [
            json.loads(ln)
            for ln in self.chunks_path.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        return self.chunks

    def build_and_save_index(self, build_dense: bool = True) -> dict[str, Any]:
        """Build BM25 (and optionally FAISS dense) index and save to .cache/index/."""
        self.index_dir.mkdir(parents=True, exist_ok=True)
        if not self.chunks:
            self.load_chunks()
        if not self.chunks:
            raise ValueError(f"No chunks found at {self.chunks_path}")

        tokenized = [tokenize_for_bm25(f"{c['doc_id']} {c['section']} {c['text']}") for c in self.chunks]
        self.bm25 = BM25Okapi(tokenized)
        with (self.index_dir / "bm25.pkl").open("wb") as f:
            pickle.dump(self.bm25, f)

        meta_path = self.index_dir / "chunks_meta.json"
        meta_path.write_text(json.dumps(self.chunks, ensure_ascii=False), encoding="utf-8")

        dense_dim = 0
        if build_dense:
            embedder = self._get_embedder()
            passages = [f"{c['doc_id']} | {c['section']}\n{c['text']}" for c in self.chunks]
            embeddings = embedder.encode(
                passages,
                batch_size=32,
                show_progress_bar=False,
                normalize_embeddings=True,
            )
            emb_f32 = np.asarray(embeddings, dtype=np.float32)
            dense_dim = int(emb_f32.shape[1])
            index = faiss.IndexFlatIP(dense_dim)
            index.add(emb_f32)
            faiss.write_index(index, str(self.index_dir / "dense.faiss"))
            self.faiss_index = index

        return {"chunks": len(self.chunks), "dense_built": build_dense, "dense_dim": dense_dim}

    def load_index(self, load_dense: bool = True) -> None:
        meta_path = self.index_dir / "chunks_meta.json"
        bm25_path = self.index_dir / "bm25.pkl"
        faiss_path = self.index_dir / "dense.faiss"

        if not self.chunks and meta_path.exists():
            self.chunks = json.loads(meta_path.read_text(encoding="utf-8"))
        elif not self.chunks:
            self.load_chunks()

        if self.bm25 is None and bm25_path.exists():
            with bm25_path.open("rb") as f:
                self.bm25 = pickle.load(f)

        if load_dense and self.faiss_index is None and faiss_path.exists():
            self.faiss_index = faiss.read_index(str(faiss_path))

    def _bm25_search(self, query: str, top_k: int) -> list[tuple[int, float]]:
        if self.bm25 is None:
            self.load_index(load_dense=False)
        assert self.bm25 is not None
        scores = self.bm25.get_scores(tokenize_for_bm25(query))
        ranked = np.argsort(scores)[::-1][:top_k]
        return [(int(i), float(scores[i])) for i in ranked if scores[i] > 0]

    def _dense_search(self, query: str, top_k: int) -> list[tuple[int, float]]:
        if self.faiss_index is None:
            self.load_index(load_dense=True)
        assert self.faiss_index is not None
        embedder = self._get_embedder()
        # BGE retrieval prompt prefix recommended for bge-small-en-v1.5 queries
        q_emb = embedder.encode(
            [f"Represent this sentence for searching relevant passages: {query}"],
            normalize_embeddings=True,
        )
        q_f32 = np.asarray(q_emb, dtype=np.float32)
        scores, idxs = self.faiss_index.search(q_f32, min(top_k, len(self.chunks)))
        out: list[tuple[int, float]] = []
        for idx, sc in zip(idxs[0], scores[0]):
            if idx >= 0:
                out.append((int(idx), float(sc)))
        return out

    def _to_retrieved(
        self,
        idx: int,
        score: float,
        bm25_rank: int | None = None,
        dense_rank: int | None = None,
        rerank_score: float | None = None,
    ) -> RetrievedChunk:
        c = self.chunks[idx]
        return RetrievedChunk(
            chunk_id=c["chunk_id"],
            doc_id=c["doc_id"],
            section=c["section"],
            page=int(c["page"]),
            authority_level=c["authority_level"],
            effective_date=c["effective_date"],
            text=c["text"],
            score=round(score, 6),
            bm25_rank=bm25_rank,
            dense_rank=dense_rank,
            rerank_score=round(rerank_score, 6) if rerank_score is not None else None,
            superseded_by=c.get("superseded_by", ""),
        )

    def retrieve(self, query: str, mode: str = "D", top_k: int | None = None) -> tuple[list[RetrievedChunk], dict[str, Any]]:
        """Run retrieval under mode A, B, C, or D and return (chunks, router_info)."""
        k_out = top_k or self.rerank_top_k
        mode_u = mode.upper()
        exact_ids = detect_exact_identifiers(query)
        lex_weight = self.lexical_boost if exact_ids else 1.0
        router_info = {"mode": mode_u, "exact_ids_detected": exact_ids, "lexical_weight": lex_weight}

        if mode_u == RetrievalMode.B_BM25_ONLY.value:
            self.load_index(load_dense=False)
            hits = self._bm25_search(query, k_out)
            return [self._to_retrieved(i, sc, bm25_rank=r + 1) for r, (i, sc) in enumerate(hits)], router_info

        if mode_u == RetrievalMode.A_VECTOR_ONLY.value:
            self.load_index(load_dense=True)
            hits = self._dense_search(query, k_out)
            return [self._to_retrieved(i, sc, dense_rank=r + 1) for r, (i, sc) in enumerate(hits)], router_info

        # C or D: Hybrid RRF (k=60)
        self.load_index(load_dense=True)
        bm25_hits = self._bm25_search(query, self.bm25_top_k)
        dense_hits = self._dense_search(query, self.dense_top_k)

        bm25_ranks = {i: r + 1 for r, (i, _) in enumerate(bm25_hits)}
        dense_ranks = {i: r + 1 for r, (i, _) in enumerate(dense_hits)}
        all_idxs = set(bm25_ranks) | set(dense_ranks)

        rrf_scores: dict[int, float] = {}
        for i in all_idxs:
            s = 0.0
            if i in bm25_ranks:
                s += lex_weight / (self.rrf_k + bm25_ranks[i])
            if i in dense_ranks:
                s += 1.0 / (self.rrf_k + dense_ranks[i])
            rrf_scores[i] = s

        fused_sorted = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)

        if mode_u == RetrievalMode.C_HYBRID_RRF.value:
            top_fused = fused_sorted[:k_out]
            return [
                self._to_retrieved(i, sc, bm25_rank=bm25_ranks.get(i), dense_rank=dense_ranks.get(i))
                for i, sc in top_fused
            ], router_info

        # Mode D: Hybrid + Cross-Encoder Rerank + Authority-Aware Ordering
        candidates = fused_sorted[: max(k_out * 4, 20)]
        if not candidates:
            return [], router_info

        reranker = self._get_reranker()
        pairs = [(query, f"{self.chunks[i]['doc_id']} | {self.chunks[i]['section']}\n{self.chunks[i]['text']}") for i, _ in candidates]
        raw_logits = reranker.predict(pairs)
        # Convert logits to sigmoid probability [0, 1] for calibrated abstention threshold
        probs = 1.0 / (1.0 + np.exp(-np.asarray(raw_logits, dtype=np.float64)))

        reranked: list[RetrievedChunk] = []
        for (i, rrf_sc), prob in zip(candidates, probs):
            reranked.append(
                self._to_retrieved(
                    i,
                    float(prob),
                    bm25_rank=bm25_ranks.get(i),
                    dense_rank=dense_ranks.get(i),
                    rerank_score=float(prob),
                )
            )
        reranked.sort(key=lambda ch: ch.rerank_score or 0.0, reverse=True)
        top_k_chunks = reranked[:k_out]

        # Authority-aware tie-break ordering within close score band (0.08) so higher authority surfaces first
        if len(top_k_chunks) >= 2:
            best_score = top_k_chunks[0].rerank_score or 0.0
            top_k_chunks.sort(
                key=lambda ch: (
                    1 if (best_score - (ch.rerank_score or 0.0)) <= 0.08 else 0,
                    AUTHORITY_RANK.get(ch.authority_level, 0) if (best_score - (ch.rerank_score or 0.0)) <= 0.08 else 0,
                    ch.rerank_score or 0.0,
                ),
                reverse=True,
            )
        return top_k_chunks, router_info
