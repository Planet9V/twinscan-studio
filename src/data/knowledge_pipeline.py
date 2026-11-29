"""Idempotent Bronze -> Silver -> Gold Hardware & DFM Knowledge Pipeline (pgvector + Neo4j 5).

Indexes:
1. Controller boards & electronics catalog (``src/microbit/catalog.py``)
2. 3D-Printing materials & DFM handbook rules (``src/microbit/print_materials.py``)
3. Saved hardware prototype enclosures (``src/microbit/project_store.py``)

Uses deterministic 64-D L2-normalized hashing feature embeddings + hybrid lexical
matching so RAG retrieval runs at sub-millisecond latency offline or backed by
PostgreSQL 18 ``pgvector`` HNSW cosine indexes.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
import threading
from typing import Any, Dict, List, Optional, Protocol, Sequence

import numpy as np
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from src.microbit.catalog import BOARD_PROFILES, MICROBIT_ACCESSORIES
from src.microbit.print_materials import PRINT_MATERIALS, PRINTER_PROFILES

EMBED_DIM = 64


def compute_feature_embedding(text: str, dim: int = EMBED_DIM) -> List[float]:
    """Compute a deterministic L2-normalized dense vector via word + char-trigram feature hashing."""
    vec = np.zeros(dim, dtype=np.float32)
    tokens = re.findall(r"[a-z0-9_]+", text.lower())
    for tok in tokens:
        h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=4).hexdigest(), 16)
        vec[h % dim] += 1.0
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                tri = tok[i : i + 3]
                th = int(hashlib.blake2b(tri.encode("utf-8"), digest_size=4).hexdigest(), 16)
                vec[th % dim] += 0.4
    norm = float(np.linalg.norm(vec))
    if norm > 1e-8:
        vec /= norm
    return [round(float(x), 6) for x in vec.tolist()]


def _cosine_sim(a: Sequence[float], b: Sequence[float]) -> float:
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    na = float(np.linalg.norm(va))
    nb = float(np.linalg.norm(vb))
    if na <= 1e-8 or nb <= 1e-8:
        return 0.0
    return float(np.dot(va, vb) / (na * nb))


def build_silver_knowledge_records(
    projects: Optional[Sequence[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Transform Bronze hardware catalogs, materials & saved enclosures into clean Silver records."""
    records: List[Dict[str, Any]] = []

    for bid, b in BOARD_PROFILES.items():
        snippet = (
            f"{b['name']} ({b.get('mcu', '')}, {b.get('logic_v', 3.3)}V logic, "
            f"{b.get('dimensions_mm')} mm, pins: {', '.join(p['id'] for p in b.get('pins', []))})"
        )
        records.append(
            {
                "doc_id": f"board:{bid}",
                "kind": "board",
                "title": str(b["name"]),
                "board_scope": bid,
                "snippet": snippet,
                "metadata": {"board_id": bid, "logic_v": b.get("logic_v")},
            }
        )

    for acc in MICROBIT_ACCESSORIES:
        snippet = (
            f"{acc['name']} [{acc['id']}] — protocol={acc.get('protocol')}, "
            f"voltage={acc.get('voltage_min_v')}..{acc.get('voltage_max_v')}V, "
            f"requires_5v={acc.get('requires_5v')}, pins={acc.get('allowed_signal_pins')}, "
            f"dims={acc.get('dimensions_mm')} mm. {acc.get('power_note', '')} {acc.get('summary', '')}"
        )
        records.append(
            {
                "doc_id": f"part:{acc['id']}",
                "kind": "component",
                "title": str(acc["name"]),
                "board_scope": None,
                "snippet": snippet,
                "metadata": {"accessory_id": acc["id"], "category": acc.get("category")},
            }
        )

    for mid, mat in PRINT_MATERIALS.items():
        snippet = (
            f"Material {mat['name']} ({mid}, {mat['process']}): min_wall={mat['min_wall_mm']} mm, "
            f"max_overhang={mat['max_overhang_deg']} deg, shrinkage={mat['shrinkage_pct']}%, "
            f"HDT={mat['hdt_c']}C, snap_tol={mat['snap_tolerance_mm']} mm. {mat.get('notes', '')}"
        )
        records.append(
            {
                "doc_id": f"material:{mid}",
                "kind": "dfm_material",
                "title": str(mat["name"]),
                "board_scope": None,
                "snippet": snippet,
                "metadata": {"material_id": mid},
            }
        )

    for prid, pr in PRINTER_PROFILES.items():
        snippet = (
            f"Printer {pr['name']} ({prid}): bed {pr['bed_mm']} mm, "
            f"enclosed={pr.get('enclosed', False)}, nozzle {pr.get('default_nozzle_mm', 0.4)} mm."
        )
        records.append(
            {
                "doc_id": f"printer:{prid}",
                "kind": "printer",
                "title": str(pr["name"]),
                "board_scope": None,
                "snippet": snippet,
                "metadata": {"printer_id": prid},
            }
        )

    for p in projects or []:
        cad = p.get("cad_document") or {}
        if not cad.get("features"):
            continue
        pid = str(p.get("id") or "proj")
        atts = [a.get("accessory_id") for a in (p.get("attachments") or [])]
        snippet = (
            f"Saved enclosure template '{p.get('name', pid)}' for {p.get('board_id', 'microbit_v2')}: "
            f"parts={atts}, material={cad.get('material_id')}, features={len(cad.get('features') or [])}, "
            f"split_lid={cad.get('split_lid_enabled', False)}"
        )
        records.append(
            {
                "doc_id": f"project:{pid}",
                "kind": "enclosure_template",
                "title": str(p.get("name") or pid),
                "board_scope": str(p.get("board_id") or "microbit_v2"),
                "snippet": snippet,
                "metadata": {"project_id": pid},
            }
        )

    return records


class KnowledgePipelineProtocol(Protocol):
    """Protocol for Bronze -> Silver -> Gold hybrid RAG indexing and retrieval."""

    def initialize(self) -> None:
        """Create schema & HNSW index if applicable."""
        ...

    def reindex(self, projects: Optional[Sequence[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Idempotently upsert all knowledge records and return stats."""
        ...

    def retrieve_context(
        self,
        query: str,
        *,
        board_id: Optional[str] = None,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Retrieve top-k hybrid vector + lexical knowledge chunks."""
        ...


class InMemoryKnowledgeStore:
    """Thread-safe in-memory Gold vector store with cosine + lexical hybrid ranking."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._docs: Dict[str, Dict[str, Any]] = {}

    def initialize(self) -> None:
        """Auto-index built-in catalog & material specs on startup."""
        self.reindex()

    def close(self) -> None:
        """No-op for in-memory store."""
        return None

    def reindex(self, projects: Optional[Sequence[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Idempotently compute embeddings and upsert Gold knowledge records."""
        silver = build_silver_knowledge_records(projects)
        with self._lock:
            for rec in silver:
                emb = compute_feature_embedding(f"{rec['title']} {rec['snippet']}")
                self._docs[rec["doc_id"]] = {**rec, "embedding": emb}
            total = len(self._docs)
        return {"ok": True, "indexed": len(silver), "total_docs": total, "backend": "in_memory"}

    def retrieve_context(
        self,
        query: str,
        *,
        board_id: Optional[str] = None,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Rank chunks using 65% cosine similarity + 35% keyword overlap + optional board affinity."""
        with self._lock:
            docs = list(self._docs.values())
        if not docs:
            self.reindex()
            with self._lock:
                docs = list(self._docs.values())

        q_vec = compute_feature_embedding(query)
        q_tokens = set(re.findall(r"[a-z0-9_]{2,}", query.lower()))
        scored: List[tuple[float, Dict[str, Any]]] = []
        for d in docs:
            cos = _cosine_sim(q_vec, d["embedding"])
            hay_tokens = set(re.findall(r"[a-z0-9_]{2,}", f"{d['title']} {d['snippet']}".lower()))
            lex = len(q_tokens & hay_tokens) / max(1, len(q_tokens))
            board_boost = 0.08 if (board_id and d.get("board_scope") == board_id) else 0.0
            score = 0.65 * cos + 0.35 * lex + board_boost
            scored.append((score, d))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        out: List[Dict[str, Any]] = []
        for score, d in scored[: max(1, min(12, int(top_k)))]:
            out.append(
                {
                    "doc_id": d["doc_id"],
                    "kind": d["kind"],
                    "title": d["title"],
                    "snippet": d["snippet"],
                    "score": round(score, 4),
                }
            )
        return out


class PostgresKnowledgeStore:
    """PostgreSQL 18 + pgvector HNSW cosine Gold knowledge store with InMemory fallback."""

    def __init__(self, database_url: str, max_pool_size: int = 6) -> None:
        self._database_url = database_url
        self._pool = ConnectionPool(
            conninfo=database_url,
            min_size=1,
            max_size=max_pool_size,
            configure=lambda conn: register_vector(conn),
            kwargs={"row_factory": dict_row, "autocommit": False},
        )
        self._fallback = InMemoryKnowledgeStore()

    def initialize(self) -> None:
        """Create ``studio_knowledge_chunks`` with pgvector ``vector(64)`` HNSW index and RLS."""
        ddl = f"""
        CREATE EXTENSION IF NOT EXISTS vector;

        CREATE TABLE IF NOT EXISTS studio_knowledge_chunks (
            doc_id TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            title TEXT NOT NULL,
            board_scope TEXT NULL,
            snippet TEXT NOT NULL,
            metadata JSONB NOT NULL DEFAULT '{{}}'::jsonb,
            embedding vector({EMBED_DIM}) NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE INDEX IF NOT EXISTS idx_knowledge_hnsw_cos
            ON studio_knowledge_chunks USING hnsw (embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64);

        ALTER TABLE studio_knowledge_chunks ENABLE ROW LEVEL SECURITY;
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_policies
                WHERE tablename = 'studio_knowledge_chunks' AND policyname = 'studio_knowledge_local_all'
            ) THEN
                CREATE POLICY studio_knowledge_local_all ON studio_knowledge_chunks
                    FOR ALL USING (true) WITH CHECK (true);
            END IF;
        END $$;
        """
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(ddl)
            conn.commit()
        self.reindex()

    def close(self) -> None:
        try:
            self._pool.close()
        except Exception:
            pass

    def reindex(self, projects: Optional[Sequence[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Idempotently upsert Bronze -> Silver -> Gold records into pgvector."""
        self._fallback.reindex(projects)
        silver = build_silver_knowledge_records(projects)
        try:
            with self._pool.connection() as conn:
                with conn.cursor() as cur:
                    for rec in silver:
                        emb = compute_feature_embedding(f"{rec['title']} {rec['snippet']}")
                        cur.execute(
                            """
                            INSERT INTO studio_knowledge_chunks (doc_id, kind, title, board_scope, snippet, metadata, embedding, updated_at)
                            VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, NOW())
                            ON CONFLICT (doc_id) DO UPDATE SET
                                kind = EXCLUDED.kind,
                                title = EXCLUDED.title,
                                board_scope = EXCLUDED.board_scope,
                                snippet = EXCLUDED.snippet,
                                metadata = EXCLUDED.metadata,
                                embedding = EXCLUDED.embedding,
                                updated_at = NOW()
                            """,
                            (
                                rec["doc_id"],
                                rec["kind"],
                                rec["title"],
                                rec.get("board_scope"),
                                rec["snippet"],
                                json.dumps(rec.get("metadata") or {}),
                                emb,
                            ),
                        )
                    cur.execute("SELECT COUNT(*) AS cnt FROM studio_knowledge_chunks")
                    total = int((cur.fetchone() or {}).get("cnt") or len(silver))
                conn.commit()
            return {"ok": True, "indexed": len(silver), "total_docs": total, "backend": "pgvector_hnsw"}
        except Exception as exc:
            sys.stderr.write(f"[knowledge_pipeline] Postgres reindex warning: {exc}\n")
            return self._fallback.reindex(projects)

    def retrieve_context(
        self,
        query: str,
        *,
        board_id: Optional[str] = None,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Query top-k vector matches via pgvector HNSW cosine distance with lexical fallback."""
        k = max(1, min(12, int(top_k)))
        q_vec = compute_feature_embedding(query)
        try:
            with self._pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT doc_id, kind, title, board_scope, snippet,
                               (1.0 - (embedding <=> %s::vector)) AS score
                        FROM studio_knowledge_chunks
                        ORDER BY embedding <=> %s::vector ASC
                        LIMIT %s
                        """,
                        (q_vec, q_vec, k),
                    )
                    rows = cur.fetchall()
            if not rows:
                return self._fallback.retrieve_context(query, board_id=board_id, top_k=k)
            return [
                {
                    "doc_id": r["doc_id"],
                    "kind": r["kind"],
                    "title": r["title"],
                    "snippet": r["snippet"],
                    "score": round(float(r["score"] or 0.0), 4),
                }
                for r in rows
            ]
        except Exception as exc:
            sys.stderr.write(f"[knowledge_pipeline] Postgres retrieve warning: {exc}\n")
            return self._fallback.retrieve_context(query, board_id=board_id, top_k=k)


def sync_compatibility_graph(neo4j_store: Any) -> Dict[str, Any]:
    """Optionally mirror board-component compatibility edges into Neo4j 5 (non-blocking)."""
    edges_written = 0
    if neo4j_store is None or not getattr(neo4j_store, "driver", None):
        return {"ok": False, "edges_written": 0, "reason": "neo4j_unavailable"}
    try:
        with neo4j_store.driver.session() as session:
            for bid, board in BOARD_PROFILES.items():
                session.run(
                    "MERGE (b:HardwareBoard {id: $id}) SET b.name = $name, b.logic_v = $logic_v",
                    id=bid,
                    name=board["name"],
                    logic_v=float(board.get("logic_v", 3.3)),
                )
                for acc in MICROBIT_ACCESSORIES:
                    rel = (
                        "REQUIRES_LEVEL_SHIFTER"
                        if (acc.get("requires_5v") and float(board.get("logic_v", 3.3)) < 4.5)
                        else "COMPATIBLE_WITH"
                    )
                    session.run(
                        f"MERGE (a:Component {{id: $aid}}) SET a.name = $aname "
                        f"MERGE (b:HardwareBoard {{id: $bid}}) "
                        f"MERGE (a)-[:{rel}]->(b)",
                        aid=acc["id"],
                        aname=acc["name"],
                        bid=bid,
                    )
                    edges_written += 1
        return {"ok": True, "edges_written": edges_written}
    except Exception as exc:
        sys.stderr.write(f"[knowledge_pipeline] Neo4j sync warning: {exc}\n")
        return {"ok": False, "edges_written": edges_written, "reason": str(exc)}
