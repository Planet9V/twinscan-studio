"""Cyber-Physical PolicyGate & Prompt-Injection Airlock for TwinScan Studio.

Enforces deterministic privilege, electrical, and mechanical guardrails across
human CLI commands, OpenRouter AI tool calls, and OpenClaw MCP invocations:
- Risk tiers: ``read`` | ``mutate_sim`` | ``privileged_hw``
- Decisions: ``permit`` | ``warn`` | ``step_up`` | ``deny``
- Ephemeral Zero-Standing-Privilege (ZSP) JIT leases for hardware deploy/flashing/SSH.
- Every evaluation is appended to the SHA-256 hash-chained ``AuditStoreProtocol``.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Literal, Optional

from src.db.audit_store import AuditStoreProtocol, InMemoryAuditStore

RiskTier = Literal["read", "mutate_sim", "privileged_hw"]
PolicyDecision = Literal["permit", "warn", "step_up", "deny"]


def wrap_untrusted_text(label: str, text: str, max_chars: int = 4000) -> str:
    """Wrap untrusted user/datasheet text in XML delimiters and strip closing-tag spoofing."""
    clean_label = re.sub(r"[^a-zA-Z0-9_-]", "_", label.strip()) or "untrusted"
    body = str(text or "")[:max_chars]
    # Neutralize any attempt to close the wrapper delimiter early
    body = re.sub(rf"</\s*{re.escape(clean_label)}\s*>", f"[/{clean_label}]", body, flags=re.IGNORECASE)
    return f"<{clean_label}>\n{body}\n</{clean_label}>"


class PolicyGate:
    """Deterministic PolicyGate governing both Human and AI Agent tool execution."""

    def __init__(self, audit_store: Optional[AuditStoreProtocol] = None) -> None:
        self.audit_store: AuditStoreProtocol = audit_store or InMemoryAuditStore()

    def evaluate(
        self,
        tool_name: str,
        risk_tier: RiskTier,
        *,
        actor: str = "ai_copilot",
        project_id: Optional[str] = None,
        resource_id: Optional[str] = None,
        lease_id: Optional[str] = None,
        electrical_verdict: Optional[Dict[str, Any]] = None,
        estop_active: bool = False,
        args_summary: str = "",
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Evaluate whether a tool invocation is allowed, warned, denied, or needs step-up approval."""
        decision: PolicyDecision = "permit"
        reasons = []
        active_lease: Optional[Dict[str, Any]] = None
        requires_approval = False

        # 1. Absolute physical E-STOP precedence
        if estop_active and risk_tier == "privileged_hw" and tool_name != "stop_robot_estop":
            decision = "deny"
            reasons.append("Global E-STOP is active; privileged hardware actuation is blocked.")

        # 2. Deterministic electrical ERC check (PERMIT/WARN/DENY from interface_rules)
        elif electrical_verdict is not None and not bool(electrical_verdict.get("allowed", True)):
            decision = "deny"
            reasons.extend(list(electrical_verdict.get("reasons") or ["Electrical ERC rule denied this connection."]))

        # 3. Privileged physical hardware / SSH / USB deploy actions require an active JIT Lease
        elif risk_tier == "privileged_hw":
            active_lease = self.audit_store.get_active_lease(
                tool_name,
                resource_id=resource_id,
                lease_id=lease_id,
            )
            if active_lease is None:
                decision = "step_up"
                requires_approval = True
                reasons.append(
                    f"Privileged hardware action '{tool_name}' requires an ephemeral JIT Approval Lease."
                )
            else:
                decision = "permit"
                reasons.append(f"Authorized via active JIT lease {active_lease['lease_id']}.")

        # 4. Electrical safety warnings (allowed with explicit note)
        elif electrical_verdict is not None and str(electrical_verdict.get("decision") or "").lower() == "warn":
            decision = "warn"
            reasons.extend(list(electrical_verdict.get("reasons") or []))

        summary = "; ".join(reasons) if reasons else f"{tool_name} ({risk_tier}) permitted"
        if args_summary:
            summary = f"{args_summary} — {summary}"

        audit_event = self.audit_store.append_event(
            actor=actor,
            tool_name=tool_name,
            risk_tier=risk_tier,
            decision=decision,
            summary=summary[:300],
            project_id=project_id,
            lease_id=active_lease["lease_id"] if active_lease else lease_id,
            payload=payload or {},
        )

        return {
            "allowed": decision in {"permit", "warn"},
            "decision": decision,
            "risk_tier": risk_tier,
            "requires_approval": requires_approval,
            "reasons": reasons,
            "suggested_scope": tool_name,
            "suggested_ttl_seconds": 600,
            "lease": active_lease,
            "audit_event_id": audit_event["id"],
            "event_hash": audit_event["event_hash"],
        }
