const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface PolicyToolSpec {
  name: string;
  domain: string;
  risk_tier: "read" | "mutate_sim" | "privileged_hw";
  description: string;
}

export interface JitLease {
  lease_id: string;
  actor: string;
  scope: string;
  resource_id?: string | null;
  reason: string;
  granted_at: string;
  expires_at: string;
  revoked: boolean;
}

export interface AuditEvent {
  id: string;
  created_at: string;
  actor: string;
  tool_name: string;
  risk_tier: string;
  decision: string;
  project_id?: string | null;
  lease_id?: string | null;
  summary: string;
  event_hash: string;
}

async function policyReq<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    cache: "no-store",
  });
  if (!res.ok) {
    const msg = await res.text();
    throw new Error(msg || `HTTP ${res.status}`);
  }
  return (await res.json()) as T;
}

export async function grantJitLease(payload: {
  actor?: string;
  scope: string;
  resource_id?: string | null;
  reason: string;
  ttl_seconds?: number;
}): Promise<{ ok: boolean; lease: JitLease }> {
  return policyReq("/api/policy/leases", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function revokeJitLease(leaseId: string): Promise<{ ok: boolean; revoked: string }> {
  return policyReq(`/api/policy/leases/${encodeURIComponent(leaseId)}`, {
    method: "DELETE",
  });
}

export async function listAuditEvents(limit = 30, projectId?: string): Promise<{ ok: boolean; events: AuditEvent[] }> {
  const q = new URLSearchParams({ limit: String(limit) });
  if (projectId) q.set("project_id", projectId);
  return policyReq(`/api/policy/audit?${q.toString()}`);
}

export async function verifyAuditChain(): Promise<{ ok: boolean; checked: number; broken_id: string | null }> {
  return policyReq("/api/policy/audit/verify");
}
