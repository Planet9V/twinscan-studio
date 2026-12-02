"""PostgreSQL-first Shipwright credential reader with 30-second TTL cache.

Reads provider credentials (``openrouter``, ``perplexity``, ``twinscan``) directly
from Shipwright's PostgreSQL ``credentials`` table first, falling back to TwinScan's
``app_settings`` repository and optional environment variables. Eliminates the need
to duplicate API keys or shared secrets in deployment environment variables.
"""

from __future__ import annotations

import os
import sys
import threading
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

MANAGED_PROVIDERS: Tuple[str, ...] = ("openrouter", "perplexity", "twinscan")

_CREDENTIAL_FALLBACKS: Dict[Tuple[str, str], Tuple[Tuple[str, ...], str]] = {
    ("twinscan", "sharedSecret"): (
        ("shipwright_shared_secret", "twinscan_shared_secret"),
        "SHIPWRIGHT_SHARED_SECRET",
    ),
    ("openrouter", "apiKey"): (
        ("openrouter_api_key",),
        "OPENROUTER_API_KEY",
    ),
    ("perplexity", "apiKey"): (
        ("perplexity_api_key",),
        "PERPLEXITY_API_KEY",
    ),
}

_PLACEHOLDER_VALUES = frozenset(
    {
        "your_openrouter_api_key_here",
        "your_perplexity_api_key_here",
        "changeme",
    }
)

_CREDENTIALS_SQL = (
    "SELECT provider, field, value FROM credentials "
    "WHERE provider IN ('openrouter', 'perplexity', 'twinscan')"
)


def _clean_secret(value: Any) -> Optional[str]:
    """Normalize a credential value, returning ``None`` for blank or placeholder strings."""
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in _PLACEHOLDER_VALUES:
        return None
    return text


def _rows_to_map(rows: Iterable[Any]) -> Dict[Tuple[str, str], str]:
    """Convert raw DB rows (dicts or 3-tuples) into a ``(provider, field) -> value`` dict."""
    out: Dict[Tuple[str, str], str] = {}
    for row in rows:
        if isinstance(row, dict):
            prov = str(row.get("provider") or "").strip()
            fld = str(row.get("field") or "").strip()
            val = _clean_secret(row.get("value"))
        elif isinstance(row, (tuple, list)) and len(row) >= 3:
            prov = str(row[0] or "").strip()
            fld = str(row[1] or "").strip()
            val = _clean_secret(row[2])
        else:
            continue
        if prov and fld and val is not None:
            out[(prov, fld)] = val
    return out


class ShipwrightCredentialReader:
    """Thread-safe reader for Shipwright's PostgreSQL ``credentials`` table with TTL cache.

    Resolution precedence for ``get(provider, field, repo=...)``:
    1. Shipwright PostgreSQL ``credentials`` table (cached for ``ttl_seconds``, default 30s).
    2. TwinScan ``app_settings`` via ``repo.get_settings_raw()`` when available.
    3. Optional environment variable fallback (e.g. ``SHIPWRIGHT_SHARED_SECRET``).
    """

    def __init__(
        self,
        *,
        ttl_seconds: float = 30.0,
        database_url: Optional[str] = None,
        query_fn: Optional[Callable[[], List[Dict[str, Any]]]] = None,
        clock_fn: Callable[[], float] = time.monotonic,
        max_retries: int = 3,
    ) -> None:
        """Initialize the credential reader.

        Args:
            ttl_seconds: Cache lifetime in seconds before re-querying PostgreSQL.
            database_url: Optional explicit PostgreSQL connection string override.
            query_fn: Optional zero-arg callable returning credential rows for tests.
            clock_fn: Monotonic clock function for deterministic TTL testing.
            max_retries: Maximum retry attempts on transient database errors.
        """
        self._ttl_seconds = max(0.0, float(ttl_seconds))
        self._explicit_database_url = database_url
        self._query_fn = query_fn
        self._clock_fn = clock_fn
        self._max_retries = max(1, int(max_retries))
        self._lock = threading.Lock()
        self._cache: Dict[Tuple[str, str], str] = {}
        self._cache_loaded_at: Optional[float] = None
        self._cache_source_id: Optional[str] = None
        self._attached_repo: Any = None
        self._own_pool: Optional[ConnectionPool] = None
        self._own_pool_url: Optional[str] = None

    def attach_repository(self, repo: Any) -> None:
        """Attach the active TwinScan repository so callers reuse its Postgres pool.

        Args:
            repo: Active ``PostgresTwinRepository``, ``InMemoryTwinRepository``, or ``None``.
        """
        with self._lock:
            self._attached_repo = repo
            self._cache = {}
            self._cache_loaded_at = None
            self._cache_source_id = None

    def invalidate(self) -> None:
        """Immediately clear the in-memory credential cache (e.g. on JWT auth miss)."""
        with self._lock:
            self._cache = {}
            self._cache_loaded_at = None
            self._cache_source_id = None

    def close(self) -> None:
        """Close any internally opened PostgreSQL connection pool cleanly."""
        with self._lock:
            if self._own_pool is not None:
                try:
                    self._own_pool.close()
                except Exception as exc:
                    sys.stderr.write(f"[shipwright.credentials] Pool close warning: {exc}\n")
                self._own_pool = None
                self._own_pool_url = None

    def _resolve_database_url(self) -> str:
        if self._explicit_database_url is not None:
            return str(self._explicit_database_url).strip()
        return str(
            os.environ.get("SHIPWRIGHT_DATABASE_URL")
            or os.environ.get("DATABASE_URL")
            or ""
        ).strip()

    def _ensure_own_pool(self, db_url: str) -> ConnectionPool:
        with self._lock:
            if self._own_pool is not None and self._own_pool_url == db_url:
                return self._own_pool
            if self._own_pool is not None:
                try:
                    self._own_pool.close()
                except Exception:
                    pass
                self._own_pool = None
            self._own_pool = ConnectionPool(
                conninfo=db_url,
                min_size=0,
                max_size=2,
                kwargs={"row_factory": dict_row},
                open=True,
            )
            self._own_pool_url = db_url
            return self._own_pool

    def _query_pool(self, pool: Any) -> Dict[Tuple[str, str], str]:
        """Execute the credentials query against a ``psycopg_pool.ConnectionPool``."""
        last_exc: Optional[Exception] = None
        for attempt in range(self._max_retries):
            try:
                with pool.connection() as conn:
                    with conn.cursor(row_factory=dict_row) as cur:
                        cur.execute(_CREDENTIALS_SQL)
                        rows = cur.fetchall()
                return _rows_to_map(rows)
            except psycopg.errors.UndefinedTable:
                # Standalone TwinScan database without Shipwright's credentials table.
                return {}
            except Exception as exc:
                last_exc = exc
                sys.stderr.write(
                    f"[shipwright.credentials] Postgres query attempt "
                    f"{attempt + 1}/{self._max_retries} failed: {exc}\n"
                )
        if last_exc is not None:
            sys.stderr.write(f"[shipwright.credentials] Giving up after retries: {last_exc}\n")
        return {}

    def _fetch_postgres_credentials(self, repo: Any) -> Tuple[str, Dict[Tuple[str, str], str]]:
        """Fetch raw ``(provider, field) -> value`` mapping from Postgres or test hook."""
        if self._query_fn is not None:
            try:
                return ("query_fn", _rows_to_map(self._query_fn()))
            except Exception as exc:
                sys.stderr.write(f"[shipwright.credentials] query_fn failed: {exc}\n")
                return ("query_fn", {})

        active_repo = repo if repo is not None else self._attached_repo

        # Optional in-memory / mock test repository hook
        if active_repo is not None and hasattr(active_repo, "list_shipwright_credentials"):
            try:
                rows = active_repo.list_shipwright_credentials()
                return (f"repo_hook:{id(active_repo)}", _rows_to_map(rows))
            except Exception as exc:
                sys.stderr.write(f"[shipwright.credentials] Repo credentials hook failed: {exc}\n")
                return (f"repo_hook:{id(active_repo)}", {})

        # Explicit SHIPWRIGHT_DATABASE_URL takes precedence when targeting a separate DB
        explicit_sw_url = str(
            self._explicit_database_url
            if self._explicit_database_url is not None
            else os.environ.get("SHIPWRIGHT_DATABASE_URL", "")
        ).strip()
        if explicit_sw_url:
            try:
                pool = self._ensure_own_pool(explicit_sw_url)
                return (f"url:{explicit_sw_url}", self._query_pool(pool))
            except Exception as exc:
                sys.stderr.write(f"[shipwright.credentials] Direct pool failed: {exc}\n")
                return (f"url:{explicit_sw_url}", {})

        # Reuse active PostgresTwinRepository connection pool when available
        if active_repo is not None:
            ensure_pool = getattr(active_repo, "_ensure_pool", None)
            if callable(ensure_pool):
                try:
                    pool = ensure_pool()
                    return (f"repo_pool:{id(active_repo)}", self._query_pool(pool))
                except Exception as exc:
                    sys.stderr.write(f"[shipwright.credentials] Repo pool query failed: {exc}\n")
                    return (f"repo_pool:{id(active_repo)}", {})
            # Explicitly provided InMemoryTwinRepository without pool: skip external DB
            return (f"inmem:{id(active_repo)}", {})

        # Fallback to DATABASE_URL when no repo is attached
        db_url = self._resolve_database_url()
        if not db_url:
            return ("none", {})
        try:
            pool = self._ensure_own_pool(db_url)
            return (f"url:{db_url}", self._query_pool(pool))
        except Exception as exc:
            sys.stderr.write(f"[shipwright.credentials] DATABASE_URL query failed: {exc}\n")
            return (f"url:{db_url}", {})

    def _source_key(self, repo: Any) -> str:
        if self._query_fn is not None:
            return "query_fn"
        active_repo = repo if repo is not None else self._attached_repo
        if active_repo is not None and hasattr(active_repo, "list_shipwright_credentials"):
            return f"repo_hook:{id(active_repo)}"
        explicit_sw_url = str(
            self._explicit_database_url
            if self._explicit_database_url is not None
            else os.environ.get("SHIPWRIGHT_DATABASE_URL", "")
        ).strip()
        if explicit_sw_url:
            return f"url:{explicit_sw_url}"
        if active_repo is not None:
            if callable(getattr(active_repo, "_ensure_pool", None)):
                return f"repo_pool:{id(active_repo)}"
            return f"inmem:{id(active_repo)}"
        db_url = self._resolve_database_url()
        return f"url:{db_url}" if db_url else "none"

    def get_all_from_postgres(self, *, repo: Any = None) -> Dict[Tuple[str, str], str]:
        """Return cached or freshly loaded Shipwright Postgres credentials.

        Args:
            repo: Optional TwinScan repository whose Postgres pool should be reused.

        Returns:
            Dictionary mapping ``(provider, field)`` tuples to non-empty secret strings.
        """
        now = self._clock_fn()
        source_key = self._source_key(repo)
        with self._lock:
            if (
                self._cache_loaded_at is not None
                and self._cache_source_id == source_key
                and (now - self._cache_loaded_at) < self._ttl_seconds
            ):
                return dict(self._cache)

        fetched_source, mapping = self._fetch_postgres_credentials(repo)
        loaded_at = self._clock_fn()
        with self._lock:
            self._cache = dict(mapping)
            self._cache_loaded_at = loaded_at
            self._cache_source_id = fetched_source
            return dict(self._cache)

    def get(
        self,
        provider: str,
        field: str,
        *,
        repo: Any = None,
        fallback_env: Optional[str] = None,
        app_setting_key: Optional[str] = None,
    ) -> Optional[str]:
        """Resolve a single credential with Postgres -> ``app_settings`` -> env precedence.

        Args:
            provider: Provider identifier (e.g. ``'twinscan'``, ``'openrouter'``, ``'perplexity'``).
            field: Credential field name (e.g. ``'sharedSecret'``, ``'apiKey'``).
            repo: Optional TwinScan repository for pooled Postgres and ``app_settings`` lookup.
            fallback_env: Optional explicit environment variable name override.
            app_setting_key: Optional explicit TwinScan ``app_settings`` key override.

        Returns:
            Resolved non-empty credential string, or ``None`` if unset everywhere.
        """
        clean_provider = str(provider or "").strip()
        clean_field = str(field or "").strip()
        if not clean_provider or not clean_field:
            return None

        # 1. Shipwright PostgreSQL credentials table FIRST
        pg_creds = self.get_all_from_postgres(repo=repo)
        pg_val = _clean_secret(pg_creds.get((clean_provider, clean_field)))
        if pg_val is not None:
            return pg_val

        default_setting_keys, default_env = _CREDENTIAL_FALLBACKS.get(
            (clean_provider, clean_field),
            ((), ""),
        )

        # 2. TwinScan app_settings fallback
        active_repo = repo if repo is not None else self._attached_repo
        if active_repo is not None:
            getter = getattr(active_repo, "get_settings_raw", None) or getattr(active_repo, "get_raw_settings", None)
            if callable(getter):
                try:
                    raw_settings = getter() or {}
                    candidate_keys = (app_setting_key,) if app_setting_key else default_setting_keys
                    for key in candidate_keys:
                        if not key:
                            continue
                        val = _clean_secret(raw_settings.get(key))
                        if val is not None:
                            return val
                except Exception as exc:
                    sys.stderr.write(f"[shipwright.credentials] app_settings read failed: {exc}\n")

        # 3. Optional environment variable fallback
        env_name = fallback_env if fallback_env is not None else default_env
        if env_name:
            env_val = _clean_secret(os.environ.get(env_name))
            if env_val is not None:
                return env_val

        return None


_DEFAULT_READER = ShipwrightCredentialReader()


def get_default_credential_reader() -> ShipwrightCredentialReader:
    """Return the process-wide ``ShipwrightCredentialReader`` singleton."""
    return _DEFAULT_READER


def attach_credential_repository(repo: Any) -> None:
    """Attach the active TwinScan repository to the default credential reader.

    Args:
        repo: Active TwinScan repository instance (or ``None`` to detach).
    """
    _DEFAULT_READER.attach_repository(repo)


def invalidate_shipwright_credentials_cache() -> None:
    """Invalidate the cached Shipwright PostgreSQL credentials."""
    _DEFAULT_READER.invalidate()


def get_shipwright_credential(
    provider: str,
    field: str,
    repo: Any = None,
) -> Optional[str]:
    """Resolve a Shipwright credential (Postgres ``credentials`` -> ``app_settings`` -> env).

    Args:
        provider: Provider identifier (``'openrouter'``, ``'perplexity'``, ``'twinscan'``).
        field: Field name (``'apiKey'``, ``'sharedSecret'``).
        repo: Optional TwinScan repository for pooled DB and ``app_settings`` lookup.

    Returns:
        Resolved credential value string, or ``None`` when unconfigured.
    """
    return _DEFAULT_READER.get(provider, field, repo=repo)
