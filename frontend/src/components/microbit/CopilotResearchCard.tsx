"use client";

import React, { useState } from "react";
import { Check, Code2, Copy, Cpu, ExternalLink, Globe, Plus, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { HardwareResearchReport, ResearchedComponentSpec } from "@/lib/microbitApi";

interface CopilotResearchCardProps {
  report: HardwareResearchReport | null;
  addingKey: string | null;
  onAddComponent: (comp: ResearchedComponentSpec) => void;
  onLoadCode: (code: string, filename?: string) => void;
  onDismiss: () => void;
}

/**
 * Inline live internet research card showing Perplexity/Web findings, discovered
 * 1:1 mm canvas component specs (+ Add & Wire), board code examples, and citations.
 */
export function CopilotResearchCard({
  report,
  addingKey,
  onAddComponent,
  onLoadCode,
  onDismiss,
}: CopilotResearchCardProps): React.JSX.Element | null {
  const [copied, setCopied] = useState(false);

  if (!report) return null;

  const handleCopyCode = async () => {
    const code = report.code_example?.code;
    if (!code) return;
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      // clipboard denied
    }
  };

  return (
    <div className="space-y-2.5 rounded-xl border border-cyan-500/35 bg-slate-900/95 p-3 text-xs text-slate-100 shadow-lg">
      {/* Header */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <Globe className="h-3.5 w-3.5 text-cyan-400" />
          <span className="font-semibold text-cyan-200">Web Research</span>
          <Badge variant="sky" className="font-mono text-[9px]">
            {report.provider}:{report.model_used}
          </Badge>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          title="Dismiss research card"
          className="rounded p-0.5 text-slate-400 hover:bg-white/10 hover:text-white cursor-pointer"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* Summary & Schematic Notes */}
      <p className="text-[11px] leading-relaxed text-slate-200">{report.summary}</p>
      {report.schematic_notes?.length > 0 && (
        <ul className="space-y-0.5 rounded-lg border border-white/10 bg-slate-950/70 px-2.5 py-2 font-mono text-[10px] text-cyan-100">
          {report.schematic_notes.slice(0, 4).map((note, idx) => (
            <li key={`rn_${idx}`}>• {note}</li>
          ))}
        </ul>
      )}

      {/* Discovered Modules Ready for Canvas */}
      {report.discovered_components?.length > 0 && (
        <div className="space-y-1.5">
          <div className="flex items-center gap-1 font-mono text-[10px] font-semibold uppercase tracking-wider text-amber-300">
            <Cpu className="h-3 w-3" /> Discovered Canvas Modules ({report.discovered_components.length})
          </div>
          {report.discovered_components.map((comp) => {
            const busyHere = addingKey === comp.name;
            return (
              <div
                key={comp.name}
                className="flex flex-col gap-1.5 rounded-lg border border-emerald-500/30 bg-slate-950/90 p-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-white">{comp.name}</span>
                  <Button
                    type="button"
                    size="sm"
                    disabled={Boolean(addingKey)}
                    onClick={() => onAddComponent(comp)}
                    className="h-6 gap-1 bg-emerald-600 px-2 text-[10px] text-white hover:bg-emerald-500 cursor-pointer"
                  >
                    <Plus className="h-3 w-3" />
                    {busyHere ? "Wiring..." : "Add & Wire to Canvas"}
                  </Button>
                </div>
                <div className="flex flex-wrap gap-1 font-mono text-[9px]">
                  <Badge variant="neutral">
                    {comp.dimensions_mm?.join("×")} mm
                  </Badge>
                  <Badge variant="sky">{comp.protocol}</Badge>
                  <Badge variant="neutral">{comp.voltage_v}V · {comp.current_ma}mA</Badge>
                  {comp.i2c_address && <Badge variant="amber">{comp.i2c_address}</Badge>}
                  {comp.recommended_pin && <Badge variant="default">Pin {comp.recommended_pin}</Badge>}
                </div>
                {comp.summary && <p className="text-[10px] text-slate-400">{comp.summary}</p>}
              </div>
            );
          })}
        </div>
      )}

      {/* Board-Matched Code Example */}
      {report.code_example?.code && (
        <div className="space-y-1 rounded-lg border border-white/10 bg-black/70 p-2">
          <div className="flex flex-wrap items-center justify-between gap-1.5">
            <span className="flex items-center gap-1 font-mono text-[10px] text-emerald-300">
              <Code2 className="h-3 w-3" />
              {report.code_example.language} · {report.code_example.filename}
            </span>
            <div className="flex items-center gap-1">
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => void handleCopyCode()}
                className="h-6 gap-1 px-2 text-[10px] text-slate-300 hover:text-white cursor-pointer"
              >
                {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                {copied ? "Copied" : "Copy"}
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => onLoadCode(report.code_example.code, report.code_example.filename)}
                className="h-6 px-2 text-[10px] border-cyan-500/40 text-cyan-200 cursor-pointer"
              >
                Load into Code Editor
              </Button>
            </div>
          </div>
          <pre className="max-h-28 overflow-y-auto whitespace-pre-wrap font-mono text-[10px] leading-snug text-emerald-200/90">
            {report.code_example.code}
          </pre>
        </div>
      )}

      {/* Source Citations */}
      {report.citations?.length > 0 && (
        <div className="flex flex-wrap gap-1.5 pt-0.5">
          {report.citations.slice(0, 5).map((c) => (
            <a
              key={c.url}
              href={c.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex max-w-full items-center gap-1 truncate rounded-full border border-white/15 bg-slate-950 px-2 py-0.5 text-[10px] text-cyan-300 hover:border-cyan-400 hover:text-white"
              title={c.snippet || c.url}
            >
              <ExternalLink className="h-2.5 w-2.5 shrink-0" />
              <span className="truncate max-w-[180px]">{c.title || c.url}</span>
            </a>
          ))}
        </div>
      )}
    </div>
  );
}
