"use client";

import React from "react";
import { ShieldCheck, Undo2, Wrench } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { CopilotToolStep } from "@/lib/microbitApi";

interface AgentTraceCardProps {
  steps: CopilotToolStep[];
  canUndo?: boolean;
  onUndo?: () => void;
  onClear?: () => void;
}

const DECISION_VARIANT: Record<CopilotToolStep["decision"], "sky" | "amber" | "fault" | "neutral"> = {
  permit: "sky",
  warn: "amber",
  step_up: "amber",
  deny: "fault",
};

/** Reusable PolicyGate + ToolRegistry execution timeline card with 1-click Undo. */
export function AgentTraceCard({
  steps,
  canUndo = false,
  onUndo,
  onClear,
}: AgentTraceCardProps): React.JSX.Element | null {
  if (!steps.length) return null;

  return (
    <Card className="border-white/10 bg-eigenia-obsidian/95">
      <CardHeader className="flex flex-row items-center justify-between gap-2 px-3 py-2">
        <CardTitle className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-eigenia-sky">
          <Wrench className="h-3 w-3" />
          Tool &amp; PolicyGate Trace ({steps.length})
        </CardTitle>
        <div className="flex items-center gap-1">
          {canUndo && onUndo && (
            <Button size="sm" variant="outline" className="h-5 px-1.5 text-[10px]" onClick={onUndo}>
              <Undo2 className="h-2.5 w-2.5" /> Undo
            </Button>
          )}
          {onClear && (
            <button
              type="button"
              onClick={onClear}
              className="font-mono text-[9px] text-eigenia-muted hover:text-white cursor-pointer"
            >
              Hide
            </button>
          )}
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-1.5 px-3 pb-2.5 pt-0">
        {steps.map((s, idx) => (
          <div
            key={`${s.tool}_${idx}`}
            className="flex flex-col gap-0.5 rounded border border-white/10 bg-eigenia-shell px-2 py-1.5 text-[10px]"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 font-mono font-semibold text-white">
                <ShieldCheck className="h-3 w-3 text-eigenia-sky" />
                <span>{s.tool}</span>
              </div>
              <div className="flex items-center gap-1">
                <Badge variant={DECISION_VARIANT[s.decision] || "neutral"}>
                  {s.decision.toUpperCase()}
                </Badge>
                <span className="font-mono text-[9px] text-eigenia-muted">{s.duration_ms}ms</span>
              </div>
            </div>
            <p className="text-[10px] leading-snug text-slate-300">{s.summary}</p>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
