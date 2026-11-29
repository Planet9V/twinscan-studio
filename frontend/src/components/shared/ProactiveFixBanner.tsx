"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { VisualCriticReport } from "@/lib/microbitApi";

interface ProactiveFixBannerProps {
  report: VisualCriticReport | null;
  onTriggerFix: (fixAction: string) => void;
  onDismiss: () => void;
}

/** Shared Multimodal Visual & DFM Critic findings card with 1-click remediation buttons. */
export function ProactiveFixBanner({
  report,
  onTriggerFix,
  onDismiss,
}: ProactiveFixBannerProps): React.JSX.Element | null {
  if (!report) return null;

  return (
    <Card className="border-eigenia-sky/35 bg-eigenia-obsidian/95">
      <CardHeader className="flex flex-row items-center justify-between gap-2 px-3 py-2">
        <CardTitle className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-eigenia-sky">
          <Sparkles className="h-3.5 w-3.5" />
          AI Visual &amp; DFM Critic · {report.score_10}/10
        </CardTitle>
        <div className="flex items-center gap-1.5">
          <Badge variant={report.score_10 >= 8.5 ? "sky" : "amber"}>
            {report.provider}
          </Badge>
          <button
            type="button"
            onClick={onDismiss}
            className="font-mono text-[9px] text-eigenia-muted hover:text-white cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-2 px-3 pb-3 pt-0 text-[11px]">
        <p className="text-slate-300">{report.summary}</p>
        {report.findings.length === 0 ? (
          <div className="flex items-center gap-1.5 rounded border border-emerald-500/30 bg-emerald-950/30 px-2.5 py-1.5 text-emerald-300">
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
            <span>Zero electrical, DFM, or interference blockers detected.</span>
          </div>
        ) : (
          <div className="flex flex-col gap-1.5">
            {report.findings.map((f) => (
              <div
                key={f.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-white/10 bg-eigenia-shell px-2.5 py-1.5"
              >
                <div className="flex min-w-0 flex-1 items-start gap-1.5">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                  <div className="min-w-0">
                    <div className="font-semibold text-white">{f.title}</div>
                    <div className="text-[10px] text-eigenia-muted">{f.detail}</div>
                  </div>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  className="h-6 px-2 text-[10px]"
                  onClick={() => onTriggerFix(f.fix_action)}
                >
                  {f.fix_label}
                </Button>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
