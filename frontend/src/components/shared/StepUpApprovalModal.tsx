"use client";

import React, { useState } from "react";
import { LockKeyhole, ShieldAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import type { PendingApprovalRequest } from "@/lib/microbitApi";

interface StepUpApprovalModalProps {
  request: PendingApprovalRequest | null;
  onApprove: (reason: string) => void;
  onDeny: () => void;
}

/** Zero-Standing-Privilege step-up approval dialog for privileged hardware/USB/SSH actions. */
export function StepUpApprovalModal({
  request,
  onApprove,
  onDeny,
}: StepUpApprovalModalProps): React.JSX.Element | null {
  const [reason, setReason] = useState("Verified 3D layout & ERC checks for physical deployment");
  if (!request) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="step-up-approval-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
    >
      <Card className="w-full max-w-md border-amber-500/40 bg-eigenia-shell shadow-2xl">
        <CardHeader className="flex flex-row items-center justify-between gap-2 pb-2">
          <CardTitle
            id="step-up-approval-title"
            className="flex items-center gap-2 text-sm font-semibold text-amber-300"
          >
            <ShieldAlert className="h-4 w-4" />
            Step-Up JIT Approval Required
          </CardTitle>
          <Badge variant="amber">{request.risk_tier.toUpperCase()}</Badge>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 text-xs text-slate-200">
          <div className="rounded-md border border-white/10 bg-eigenia-obsidian p-2.5 font-mono text-[11px]">
            <div className="flex items-center justify-between text-eigenia-sky">
              <span>Scope: {request.scope}</span>
              <span>TTL: {Math.round((request.ttl_seconds || 600) / 60)} min</span>
            </div>
            <p className="mt-1 text-slate-300">{request.reason}</p>
          </div>
          <label className="flex flex-col gap-1">
            <span className="font-mono text-[10px] uppercase tracking-wider text-eigenia-muted">
              Audit Log Justification
            </span>
            <Input
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Reason for granting temporary hardware privilege..."
              className="h-8 text-xs"
            />
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" size="sm" onClick={onDeny}>
              Deny Action
            </Button>
            <Button size="sm" onClick={() => onApprove(reason)}>
              <LockKeyhole className="h-3.5 w-3.5" />
              Grant JIT Lease &amp; Execute
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
