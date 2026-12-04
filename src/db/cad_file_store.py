"""PostgreSQL and in-memory persistent storage for imported Hardware Studio CAD STL meshes."""

from __future__ import annotations

import hashlib
import sys
import threading
import time
from datetime import datetime, timezone
from typing import Any, Optional, Protocol

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


class CadFileStoreProtocol(Protocol):
    """Unified interface for persisting uploaded and bundled CAD mesh binaries."""

    def initialize(self) -> None:
        """Create underlying storage schema if required."""
        ...

    def save_file(self, file_id: str, filename: str, data: bytes) -> dict[str, Any]:
        """Persist raw CAD bytes keyed by ``file_id``."""
        ...

    def load_file(self, file_id: str) -> Optional[bytes]:
        """Load raw CAD bytes by ``file_id``, returning ``None`` when absent."""
        ...

    def exists(self, file_id: str) -> bool:
        """Return ``True`` when ``file_id`` exists in persistent storage."""
        ...

    def close(self) -> None:
        """Release any pooled database resources."""
        ...


class InMemoryCadFileStore:
    """Thread-safe in-memory CAD mesh store for isolated unit tests and offline runs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._files: dict[str, dict[str, Any]] = {}

    def initialize(self) -> None:
        """No-op initialization for in-memory store."""
        return None

    def save_file(self, file_id: str, filename: str, data: bytes) -> dict[str, Any]:
        """Store CAD mesh bytes in memory keyed by ``file_id``."""
        digest = hashlib.sha256(data).hexdigest()
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._files[file_id] = {
                "file_id": file_id,
                "filename": filename,
                "sha256": digest,
                "bytes": bytes(data),
                "size": len(data),
                "created_at": now,
            }
        return {"file_id": file_id, "filename": filename, "sha256": digest, "size": len(data)}

    def load_file(self, file_id: str) -> Optional[bytes]:
        """Return stored CAD mesh bytes for ``file_id``, or ``None`` if missing."""
        with self._lock:
            row = self._files.get(file_id)
            return bytes(row["bytes"]) if row is not None else None

    def exists(self, file_id: str) -> bool:
        """Return ``True`` when ``file_id`` is stored in memory."""
        with self._lock:
            return file_id in self._files

    def close(self) -> None:
        """No-op close for in-memory store."""
        return None


class PostgresCadFileStore:
    """PostgreSQL ``BYTEA`` store ensuring uploaded CAD STLs survive container redeploys."""

    def __init__(self, database_url: str, *, max_retries: int = 3) -> None:
        self._database_url = database_url
        self._max_retries = max(1, int(max_retries))
        self._pool: Optional[ConnectionPool] = None

    def _ensure_pool(self) -> ConnectionPool:
        if self._pool is None:
            self._pool = ConnectionPool(
                self._database_url,
                min_size=1,
                max_size=4,
                kwargs={"row_factory": dict_row},
            )
        return self._pool

    def _with_retry(self, op_name: str, fn: Any) -> Any:
        last_exc: Optional[Exception] = None
        for attempt in range(self._max_retries):
            try:
                return fn()
            except Exception as exc:
                last_exc = exc
                sys.stderr.write(
                    f"[cad_file_store.{op_name}] Attempt {attempt + 1}/{self._max_retries} failed: {exc}\n"
                )
                if attempt < self._max_retries - 1:
                    time.sleep(0.2 * (2**attempt))
        assert last_exc is not None
        raise last_exc

    def initialize(self) -> None:
        """Create ``twinscan_cad_files`` table in PostgreSQL when absent."""
        def _op() -> None:
            with self._ensure_pool().connection() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS twinscan_cad_files (
                      file_id TEXT PRIMARY KEY,
                      filename TEXT NOT NULL,
                      sha256 TEXT NOT NULL,
                      bytes BYTEA NOT NULL,
                      created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                    )
                    """
                )
                conn.commit()

        self._with_retry("initialize", _op)

    def save_file(self, file_id: str, filename: str, data: bytes) -> dict[str, Any]:
        """Upsert CAD mesh binary into PostgreSQL ``twinscan_cad_files``."""
        digest = hashlib.sha256(data).hexdigest()

        def _op() -> dict[str, Any]:
            with self._ensure_pool().connection() as conn:
                conn.execute(
                    """
                    INSERT INTO twinscan_cad_files (file_id, filename, sha256, bytes)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (file_id) DO UPDATE SET
                      filename = EXCLUDED.filename,
                      sha256 = EXCLUDED.sha256,
                      bytes = EXCLUDED.bytes
                    """,
                    (file_id, filename[:120], digest, bytes(data)),
                )
                conn.commit()
            return {"file_id": file_id, "filename": filename[:120], "sha256": digest, "size": len(data)}

        return self._with_retry("save_file", _op)

    def load_file(self, file_id: str) -> Optional[bytes]:
        """Fetch raw CAD mesh bytes from PostgreSQL by ``file_id``."""
        def _op() -> Optional[bytes]:
            with self._ensure_pool().connection() as conn:
                row = conn.execute(
                    "SELECT bytes FROM twinscan_cad_files WHERE file_id = %s",
                    (file_id,),
                ).fetchone()
                if row is None or row.get("bytes") is None:
                    return None
                return bytes(row["bytes"])

        return self._with_retry("load_file", _op)

    def exists(self, file_id: str) -> bool:
        """Return ``True`` when ``file_id`` exists in ``twinscan_cad_files``."""
        def _op() -> bool:
            with self._ensure_pool().connection() as conn:
                row = conn.execute(
                    "SELECT 1 AS ok FROM twinscan_cad_files WHERE file_id = %s",
                    (file_id,),
                ).fetchone()
                return row is not None

        return bool(self._with_retry("exists", _op))

    def close(self) -> None:
        """Close the PostgreSQL connection pool."""
        if self._pool is not None:
            try:
                self._pool.close()
            except Exception as exc:
                sys.stderr.write(f"[cad_file_store.close] Warning: {exc}\n")
            finally:
                self._pool = None
