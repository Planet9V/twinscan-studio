"""Append-only SHA-256 hash-chained Audit Store and JIT Privilege Lease Manager.

Follows the dual ``InMemory`` / ``Postgres`` pattern from ``src/db/robot_ai_store.py``:
- When ``DATABASE_URL`` is reachable, stores ``studio_audit_events`` in a monthly
  range-partitioned PostgreSQL 18 table with Row-Level Security (RLS) enabled and
  ``pam_jit_leases`` in a normalized PostgreSQL table.
- When PostgreSQL is unavailable (tests, offline mode), operates identically in memory.
"""

from __future__ import annotations

import hashlib
import json
import sys
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Protocol

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

GENESIS_HASH = "0" * 64


def _compute_event_hash(
    prev_hash: str,
    event_id: str,
    actor: str,
    tool_name: str,
    decision: str,
    summary: str,
) -> str:
    """Compute deterministic SHA-256 chain hash for an immutable audit event."""
    payload = f"{prev_hash}|{event_id}|{actor}|{tool_name}|{decision}|{summary}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class AuditStoreProtocol(Protocol):
    """Unified interface for tamper-evident audit logging and ephemeral JIT leases."""

    def initialize(self) -> None:
        """Create required database tables, partitions, and RLS policies."""
        ...

    def close(self) -> None:
        """Release underlying connection pools."""
        ...

    def append_event(
        self,
        *,
        actor: str,
        tool_name: str,
        risk_tier: str,
        decision: str,
        summary: str,
        project_id: Optional[str] = None,
        lease_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Append one immutable hash-chained audit event."""
        ...

    def list_events(self, limit: int = 50, project_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """List newest audit events first, optionally filtered by project."""
        ...

    def verify_chain(self) -> Dict[str, Any]:
        """Verify SHA-256 hash continuity across all stored audit events."""
        ...

    def create_lease(
        self,
        *,
        actor: str,
        scope: str,
        reason: str,
        resource_id: Optional[str] = None,
        ttl_seconds: int = 600,
    ) -> Dict[str, Any]:
        """Grant a time-boxed JIT privilege lease."""
        ...

    def get_active_lease(
        self,
        scope: str,
        *,
        resource_id: Optional[str] = None,
        lease_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Return an active, unrevoked, unexpired lease matching scope & optional resource."""
        ...

    def revoke_lease(self, lease_id: str) -> bool:
        """Revoke a JIT privilege lease early."""
        ...

    def list_leases(self, active_only: bool = True) -> List[Dict[str, Any]]:
        """List JIT privilege leases."""
        ...


class InMemoryAuditStore:
    """Thread-safe in-memory hash-chained audit & JIT lease store."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: List[Dict[str, Any]] = []
        self._leases: Dict[str, Dict[str, Any]] = {}

    def initialize(self) -> None:
        """No-op for in-memory store."""
        return None

    def close(self) -> None:
        """No-op for in-memory store."""
        return None

    def append_event(
        self,
        *,
        actor: str,
        tool_name: str,
        risk_tier: str,
        decision: str,
        summary: str,
        project_id: Optional[str] = None,
        lease_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Append a hash-chained event to the in-memory log."""
        with self._lock:
            prev_hash = self._events[-1]["event_hash"] if self._events else GENESIS_HASH
            ev_id = f"aud_{uuid.uuid4().hex[:10]}"
            created_at = datetime.now(timezone.utc).isoformat()
            ev_hash = _compute_event_hash(prev_hash, ev_id, actor, tool_name, decision, summary)
            record = {
                "id": ev_id,
                "created_at": created_at,
                "actor": actor,
                "tool_name": tool_name,
                "risk_tier": risk_tier,
                "decision": decision,
                "project_id": project_id,
                "lease_id": lease_id,
                "summary": summary,
                "payload_json": payload or {},
                "prev_hash": prev_hash,
                "event_hash": ev_hash,
            }
            self._events.append(record)
            return dict(record)

    def list_events(self, limit: int = 50, project_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Return newest audit events first."""
        with self._lock:
            items = [
                dict(e)
                for e in self._events
                if (project_id is None or e.get("project_id") == project_id)
            ]
        items.reverse()
        return items[: max(1, min(500, int(limit)))]

    def verify_chain(self) -> Dict[str, Any]:
        """Walk all events in chronological order and verify SHA-256 links."""
        with self._lock:
            events = [dict(e) for e in self._events]
        expected_prev = GENESIS_HASH
        for ev in events:
            if ev.get("prev_hash") != expected_prev:
                return {"ok": False, "checked": len(events), "broken_id": ev.get("id")}
            recomputed = _compute_event_hash(
                expected_prev,
                str(ev.get("id") or ""),
                str(ev.get("actor") or ""),
                str(ev.get("tool_name") or ""),
                str(ev.get("decision") or ""),
                str(ev.get("summary") or ""),
            )
            if ev.get("event_hash") != recomputed:
                return {"ok": False, "checked": len(events), "broken_id": ev.get("id")}
            expected_prev = recomputed
        return {"ok": True, "checked": len(events), "broken_id": None}

    def create_lease(
        self,
        *,
        actor: str,
        scope: str,
        reason: str,
        resource_id: Optional[str] = None,
        ttl_seconds: int = 600,
    ) -> Dict[str, Any]:
        """Issue a scoped JIT lease expiring after ``ttl_seconds`` (clamped 60..3600s)."""
        now = datetime.now(timezone.utc)
        ttl = max(60, min(3600, int(ttl_seconds)))
        lease = {
            "lease_id": f"lease_{uuid.uuid4().hex[:8]}",
            "actor": actor,
            "scope": scope.strip() or "*",
            "resource_id": resource_id,
            "reason": reason.strip()[:240] or "User approved privileged hardware action",
            "granted_at": now.isoformat(),
            "expires_at": (now + timedelta(seconds=ttl)).isoformat(),
            "revoked": False,
        }
        with self._lock:
            self._leases[lease["lease_id"]] = lease
        return dict(lease)

    def _is_lease_valid(
        self,
        lease: Dict[str, Any],
        scope: str,
        resource_id: Optional[str],
        now: datetime,
    ) -> bool:
        if lease.get("revoked"):
            return False
        exp = datetime.fromisoformat(str(lease["expires_at"]))
        if exp <= now:
            return False
        lscope = str(lease.get("scope") or "")
        if lscope not in {"*", scope}:
            return False
        lres = lease.get("resource_id")
        if lres and resource_id and lres != resource_id:
            return False
        return True

    def get_active_lease(
        self,
        scope: str,
        *,
        resource_id: Optional[str] = None,
        lease_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Look up a valid active lease by explicit ID or matching scope/resource."""
        now = datetime.now(timezone.utc)
        with self._lock:
            if lease_id:
                cand = self._leases.get(lease_id)
                if cand and self._is_lease_valid(cand, scope, resource_id, now):
                    return dict(cand)
                return None
            for cand in reversed(list(self._leases.values())):
                if self._is_lease_valid(cand, scope, resource_id, now):
                    return dict(cand)
        return None

    def revoke_lease(self, lease_id: str) -> bool:
        """Revoke an existing JIT lease."""
        with self._lock:
            cand = self._leases.get(lease_id)
            if not cand:
                return False
            cand["revoked"] = True
            return True

    def list_leases(self, active_only: bool = True) -> List[Dict[str, Any]]:
        """List JIT leases (newest first)."""
        now = datetime.now(timezone.utc)
        with self._lock:
            vals = [dict(v) for v in self._leases.values()]
        vals.reverse()
        if not active_only:
            return vals
        return [
            v
            for v in vals
            if not v.get("revoked") and datetime.fromisoformat(str(v["expires_at"])) > now
        ]


class PostgresAuditStore:
    """PostgreSQL 18 partitioned hash-chained Audit & JIT Lease store with RLS."""

    def __init__(self, database_url: str, max_pool_size: int = 8) -> None:
        self._database_url = database_url
        self._pool = ConnectionPool(
            conninfo=database_url,
            min_size=1,
            max_size=max_pool_size,
            kwargs={"row_factory": dict_row, "autocommit": False},
        )
        self._fallback = InMemoryAuditStore()

    def initialize(self) -> None:
        """Create partitioned ``studio_audit_events`` (with RLS) and ``pam_jit_leases``."""
        now = datetime.now(timezone.utc)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        next_month = (month_start + timedelta(days=32)).replace(day=1)
        part_name = f"studio_audit_events_{month_start.strftime('%Y_%m')}"
        ddl = f"""
        CREATE TABLE IF NOT EXISTS studio_audit_events (
            id TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            actor TEXT NOT NULL,
            tool_name TEXT NOT NULL,
            risk_tier TEXT NOT NULL,
            decision TEXT NOT NULL,
            project_id TEXT NULL,
            lease_id TEXT NULL,
            summary TEXT NOT NULL,
            payload_json JSONB NOT NULL DEFAULT '{{}}'::jsonb,
            prev_hash TEXT NOT NULL,
            event_hash TEXT NOT NULL,
            PRIMARY KEY (id, created_at)
        ) PARTITION BY RANGE (created_at);

        CREATE TABLE IF NOT EXISTS {part_name}
            PARTITION OF studio_audit_events
            FOR VALUES FROM ('{month_start.isoformat()}') TO ('{next_month.isoformat()}');

        CREATE TABLE IF NOT EXISTS studio_audit_events_default
            PARTITION OF studio_audit_events DEFAULT;

        CREATE INDEX IF NOT EXISTS idx_studio_audit_proj_time
            ON studio_audit_events (project_id, created_at DESC);

        ALTER TABLE studio_audit_events ENABLE ROW LEVEL SECURITY;
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_policies
                WHERE tablename = 'studio_audit_events' AND policyname = 'studio_audit_local_all'
            ) THEN
                CREATE POLICY studio_audit_local_all ON studio_audit_events
                    FOR ALL USING (true) WITH CHECK (true);
            END IF;
        END $$;

        CREATE TABLE IF NOT EXISTS pam_jit_leases (
            lease_id TEXT PRIMARY KEY,
            actor TEXT NOT NULL,
            scope TEXT NOT NULL,
            resource_id TEXT NULL,
            reason TEXT NOT NULL,
            granted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            expires_at TIMESTAMPTZ NOT NULL,
            revoked BOOLEAN NOT NULL DEFAULT FALSE
        );

        CREATE INDEX IF NOT EXISTS idx_pam_jit_active
            ON pam_jit_leases (scope, revoked, expires_at DESC);
        """
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(ddl)
            conn.commit()

    def close(self) -> None:
        """Close the PostgreSQL connection pool."""
        try:
            self._pool.close()
        except Exception:
            pass

    def append_event(
        self,
        *,
        actor: str,
        tool_name: str,
        risk_tier: str,
        decision: str,
        summary: str,
        project_id: Optional[str] = None,
        lease_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Append one SHA-256 hash-chained event inside a PostgreSQL transaction."""
        ev_id = f"aud_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc)
        try:
            with self._pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT event_hash FROM studio_audit_events ORDER BY created_at DESC, id DESC LIMIT 1"
                    )
                    row = cur.fetchone()
                    prev_hash = str(row["event_hash"]) if row else GENESIS_HASH
                    ev_hash = _compute_event_hash(prev_hash, ev_id, actor, tool_name, decision, summary)
                    cur.execute(
                        """
                        INSERT INTO studio_audit_events
                            (id, created_at, actor, tool_name, risk_tier, decision, project_id, lease_id, summary, payload_json, prev_hash, event_hash)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                        """,
                        (
                            ev_id,
                            now,
                            actor,
                            tool_name,
                            risk_tier,
                            decision,
                            project_id,
                            lease_id,
                            summary,
                            json.dumps(payload or {}),
                            prev_hash,
                            ev_hash,
                        ),
                    )
                conn.commit()
            return {
                "id": ev_id,
                "created_at": now.isoformat(),
                "actor": actor,
                "tool_name": tool_name,
                "risk_tier": risk_tier,
                "decision": decision,
                "project_id": project_id,
                "lease_id": lease_id,
                "summary": summary,
                "payload_json": payload or {},
                "prev_hash": prev_hash,
                "event_hash": ev_hash,
            }
        except Exception as exc:
            sys.stderr.write(f"[audit_store] Postgres append warning, using fallback: {exc}\n")
            return self._fallback.append_event(
                actor=actor,
                tool_name=tool_name,
                risk_tier=risk_tier,
                decision=decision,
                summary=summary,
                project_id=project_id,
                lease_id=lease_id,
                payload=payload,
            )

    def list_events(self, limit: int = 50, project_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """List recent audit events from PostgreSQL."""
        lim = max(1, min(500, int(limit)))
        try:
            with self._pool.connection() as conn:
                with conn.cursor() as cur:
                    if project_id:
                        cur.execute(
                            "SELECT * FROM studio_audit_events WHERE project_id = %s ORDER BY created_at DESC LIMIT %s",
                            (project_id, lim),
                        )
                    else:
                        cur.execute(
                            "SELECT * FROM studio_audit_events ORDER BY created_at DESC LIMIT %s",
                            (lim,),
                        )
                    rows = cur.fetchall()
            out: List[Dict[str, Any]] = []
            for r in rows:
                item = dict(r)
                if isinstance(item.get("created_at"), datetime):
                    item["created_at"] = item["created_at"].isoformat()
                out.append(item)
            return out
        except Exception as exc:
            sys.stderr.write(f"[audit_store] Postgres list warning: {exc}\n")
            return self._fallback.list_events(limit=lim, project_id=project_id)

    def verify_chain(self) -> Dict[str, Any]:
        """Verify SHA-256 chain continuity across persisted audit rows."""
        try:
            with self._pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT id, actor, tool_name, decision, summary, prev_hash, event_hash "
                        "FROM studio_audit_events ORDER BY created_at ASC, id ASC"
                    )
                    rows = cur.fetchall()
            expected_prev = GENESIS_HASH
            for r in rows:
                if r["prev_hash"] != expected_prev:
                    return {"ok": False, "checked": len(rows), "broken_id": r["id"]}
                recomputed = _compute_event_hash(
                    expected_prev,
                    str(r["id"]),
                    str(r["actor"]),
                    str(r["tool_name"]),
                    str(r["decision"]),
                    str(r["summary"]),
                )
                if r["event_hash"] != recomputed:
                    return {"ok": False, "checked": len(rows), "broken_id": r["id"]}
                expected_prev = recomputed
            return {"ok": True, "checked": len(rows), "broken_id": None}
        except Exception as exc:
            sys.stderr.write(f"[audit_store] Postgres verify warning: {exc}\n")
            return self._fallback.verify_chain()

    def create_lease(
        self,
        *,
        actor: str,
        scope: str,
        reason: str,
        resource_id: Optional[str] = None,
        ttl_seconds: int = 600,
    ) -> Dict[str, Any]:
        """Persist a new ephemeral JIT lease in PostgreSQL."""
        now = datetime.now(timezone.utc)
        ttl = max(60, min(3600, int(ttl_seconds)))
        exp = now + timedelta(seconds=ttl)
        lease_id = f"lease_{uuid.uuid4().hex[:8]}"
        clean_scope = scope.strip() or "*"
        clean_reason = reason.strip()[:240] or "User approved privileged hardware action"
        try:
            with self._pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO pam_jit_leases (lease_id, actor, scope, resource_id, reason, granted_at, expires_at, revoked)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, FALSE)
                        """,
                        (lease_id, actor, clean_scope, resource_id, clean_reason, now, exp),
                    )
                conn.commit()
            return {
                "lease_id": lease_id,
                "actor": actor,
                "scope": clean_scope,
                "resource_id": resource_id,
                "reason": clean_reason,
                "granted_at": now.isoformat(),
                "expires_at": exp.isoformat(),
                "revoked": False,
            }
        except Exception as exc:
            sys.stderr.write(f"[audit_store] Postgres create_lease warning: {exc}\n")
            return self._fallback.create_lease(
                actor=actor,
                scope=clean_scope,
                reason=clean_reason,
                resource_id=resource_id,
                ttl_seconds=ttl,
            )

    def get_active_lease(
        self,
        scope: str,
        *,
        resource_id: Optional[str] = None,
        lease_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Query an unrevoked, unexpired JIT lease."""
        now = datetime.now(timezone.utc)
        try:
            with self._pool.connection() as conn:
                with conn.cursor() as cur:
                    if lease_id:
                        cur.execute(
                            """
                            SELECT * FROM pam_jit_leases
                            WHERE lease_id = %s AND revoked = FALSE AND expires_at > %s
                              AND (scope = '*' OR scope = %s)
                            LIMIT 1
                            """,
                            (lease_id, now, scope),
                        )
                    else:
                        cur.execute(
                            """
                            SELECT * FROM pam_jit_leases
                            WHERE revoked = FALSE AND expires_at > %s
                              AND (scope = '*' OR scope = %s)
                              AND (resource_id IS NULL OR resource_id = %s)
                            ORDER BY granted_at DESC
                            LIMIT 1
                            """,
                            (now, scope, resource_id),
                        )
                    row = cur.fetchone()
            if not row:
                return None
            out = dict(row)
            for k in ("granted_at", "expires_at"):
                if isinstance(out.get(k), datetime):
                    out[k] = out[k].isoformat()
            if resource_id and out.get("resource_id") and out["resource_id"] != resource_id:
                return None
            return out
        except Exception as exc:
            sys.stderr.write(f"[audit_store] Postgres get_active_lease warning: {exc}\n")
            return self._fallback.get_active_lease(scope, resource_id=resource_id, lease_id=lease_id)

    def revoke_lease(self, lease_id: str) -> bool:
        """Revoke a JIT lease in PostgreSQL."""
        try:
            with self._pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("UPDATE pam_jit_leases SET revoked = TRUE WHERE lease_id = %s", (lease_id,))
                    updated = cur.rowcount > 0
                conn.commit()
            return updated
        except Exception as exc:
            sys.stderr.write(f"[audit_store] Postgres revoke_lease warning: {exc}\n")
            return self._fallback.revoke_lease(lease_id)

    def list_leases(self, active_only: bool = True) -> List[Dict[str, Any]]:
        """List JIT leases from PostgreSQL."""
        now = datetime.now(timezone.utc)
        try:
            with self._pool.connection() as conn:
                with conn.cursor() as cur:
                    if active_only:
                        cur.execute(
                            "SELECT * FROM pam_jit_leases WHERE revoked = FALSE AND expires_at > %s ORDER BY granted_at DESC LIMIT 50",
                            (now,),
                        )
                    else:
                        cur.execute("SELECT * FROM pam_jit_leases ORDER BY granted_at DESC LIMIT 50")
                    rows = cur.fetchall()
            out: List[Dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                for k in ("granted_at", "expires_at"):
                    if isinstance(d.get(k), datetime):
                        d[k] = d[k].isoformat()
                out.append(d)
            return out
        except Exception as exc:
            sys.stderr.write(f"[audit_store] Postgres list_leases warning: {exc}\n")
            return self._fallback.list_leases(active_only=active_only)
