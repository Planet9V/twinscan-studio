"""FastAPI router for Cyber-Physical PolicyGate, JIT Leases, Audit Log & Hybrid RAG."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from src.ai.tool_registry import TwinScanToolRegistry
from src.data.knowledge_pipeline import (
    InMemoryKnowledgeStore,
    KnowledgePipelineProtocol,
    sync_compatibility_graph,
)
from src.db.audit_store import AuditStoreProtocol, InMemoryAuditStore
from src.security.policy_gate import PolicyGate

router = APIRouter(prefix="/api/policy", tags=["policy"])


def get_knowledge_store(request: Request) -> KnowledgePipelineProtocol:
    """Resolve the shared KnowledgePipeline instance on app.state."""
    ks = getattr(request.app.state, "knowledge_store", None)
    if ks is None:
        ks = InMemoryKnowledgeStore()
        ks.initialize()
        request.app.state.knowledge_store = ks
    return ks


def get_audit_store(request: Request) -> AuditStoreProtocol:
    """Resolve the shared AuditStore instance on app.state."""
    store = getattr(request.app.state, "audit_store", None)
    if store is None:
        store = InMemoryAuditStore()
        request.app.state.audit_store = store
    return store


def get_policy_gate(request: Request) -> PolicyGate:
    """Resolve the shared PolicyGate instance bound to app.state.audit_store."""
    gate = getattr(request.app.state, "policy_gate", None)
    if gate is None:
        gate = PolicyGate(get_audit_store(request))
        request.app.state.policy_gate = gate
    return gate


class CreateJitLeaseRequest(BaseModel):
    """Request to grant an ephemeral Zero-Standing-Privilege JIT lease."""

    actor: str = Field(default="human_operator", max_length=64)
    scope: str = Field(..., min_length=1, max_length=80)
    resource_id: Optional[str] = Field(default=None, max_length=80)
    reason: str = Field(..., min_length=3, max_length=240)
    ttl_seconds: int = Field(default=600, ge=60, le=3600)


@router.get("/tools")
async def list_registered_tools(request: Request) -> Dict[str, Any]:
    """List all unified Hardware, CSG CAD, and Robot MCP tool specifications."""
    reg = TwinScanToolRegistry(get_policy_gate(request))
    tools = reg.list_all_tools()
    return {"ok": True, "count": len(tools), "tools": tools}


@router.post("/leases")
async def grant_jit_lease(request: Request, payload: CreateJitLeaseRequest) -> Dict[str, Any]:
    """Grant a time-boxed JIT approval lease and record it in the hash-chained audit store."""
    store = get_audit_store(request)
    lease = store.create_lease(
        actor=payload.actor,
        scope=payload.scope,
        resource_id=payload.resource_id,
        reason=payload.reason,
        ttl_seconds=payload.ttl_seconds,
    )
    store.append_event(
        actor=payload.actor,
        tool_name=f"grant_lease:{payload.scope}",
        risk_tier="privileged_hw",
        decision="permit",
        summary=f"Granted JIT lease {lease['lease_id']} ({payload.ttl_seconds}s): {payload.reason}",
        project_id=payload.resource_id,
        lease_id=lease["lease_id"],
    )
    return {"ok": True, "lease": lease}


@router.get("/leases")
async def list_jit_leases(request: Request, active_only: bool = True) -> Dict[str, Any]:
    """List ephemeral JIT leases."""
    store = get_audit_store(request)
    leases = store.list_leases(active_only=active_only)
    return {"ok": True, "leases": leases}


@router.delete("/leases/{lease_id}")
async def revoke_jit_lease(request: Request, lease_id: str) -> Dict[str, Any]:
    """Revoke an active JIT lease immediately."""
    store = get_audit_store(request)
    revoked = store.revoke_lease(lease_id)
    if not revoked:
        raise HTTPException(status_code=404, detail="JIT lease not found.")
    store.append_event(
        actor="human_operator",
        tool_name="revoke_lease",
        risk_tier="privileged_hw",
        decision="permit",
        summary=f"Revoked JIT lease {lease_id}",
        lease_id=lease_id,
    )
    return {"ok": True, "revoked": lease_id}


@router.get("/audit")
async def list_audit_events(
    request: Request,
    limit: int = 50,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """List recent tamper-evident SHA-256 hash-chained audit events."""
    store = get_audit_store(request)
    events = store.list_events(limit=limit, project_id=project_id)
    return {"ok": True, "events": events}


@router.get("/audit/verify")
async def verify_audit_chain(request: Request) -> Dict[str, Any]:
    """Cryptographically verify the entire SHA-256 audit log chain."""
    store = get_audit_store(request)
    return store.verify_chain()


@router.get("/knowledge/search")
async def search_hybrid_knowledge(
    request: Request,
    q: str,
    board_id: Optional[str] = None,
    top_k: int = 5,
) -> Dict[str, Any]:
    """Retrieve top-k hardware/DFM/template context from the Hybrid pgvector RAG pipeline."""
    ks = get_knowledge_store(request)
    results = ks.retrieve_context(q, board_id=board_id, top_k=top_k)
    return {"ok": True, "query": q, "count": len(results), "results": results}


@router.post("/knowledge/reindex")
async def reindex_hybrid_knowledge(request: Request) -> Dict[str, Any]:
    """Idempotently reindex boards, components, materials, saved enclosures & optional Neo4j edges."""
    ks = get_knowledge_store(request)
    mb_store = getattr(request.app.state, "microbit_store", None)
    projects = mb_store.list_projects() if mb_store is not None and hasattr(mb_store, "list_projects") else []
    stats = ks.reindex(projects)
    runtime = getattr(request.app.state, "runtime", None)
    neo4j_store = getattr(runtime, "neo4j", None) if runtime is not None else None
    graph_stats = sync_compatibility_graph(neo4j_store)
    return {"ok": True, **stats, "neo4j": graph_stats}
