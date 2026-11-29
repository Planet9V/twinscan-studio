"use client";

import React from "react";
import {
  Box,
  Cable,
  ChevronRight,
  Cpu,
  Package,
  PlayCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { PrototypeSummary } from "@/lib/microbitApi";
import { cn } from "@/lib/utils";

export type StudioStageId = "concept" | "wire" | "simulate" | "cad" | "pack";
export type StudioViewMode = "physical" | "schematic" | "structure" | "plate";
export type BottomWorkbenchTab = "cad" | "sim" | "code" | "pack";

interface StageConfig {
  id: StudioStageId;
  step: number;
  label: string;
  viewMode: StudioViewMode;
  workbenchTab: BottomWorkbenchTab;
  icon: React.ComponentType<{ className?: string }>;
}

const STAGES: StageConfig[] = [
  {
    id: "concept",
    step: 1,
    label: "1. Concept & Parts",
    viewMode: "physical",
    workbenchTab: "cad",
    icon: Cpu,
  },
  {
    id: "wire",
    step: 2,
    label: "2. Wire & Verify",
    viewMode: "schematic",
    workbenchTab: "code",
    icon: Cable,
  },
  {
    id: "simulate",
    step: 3,
    label: "3. Simulate & Code",
    viewMode: "physical",
    workbenchTab: "sim",
    icon: PlayCircle,
  },
  {
    id: "cad",
    step: 4,
    label: "4. 3D CAD & Fit",
    viewMode: "structure",
    workbenchTab: "cad",
    icon: Box,
  },
  {
    id: "pack",
    step: 5,
    label: "5. Print & Build Pack",
    viewMode: "plate",
    workbenchTab: "pack",
    icon: Package,
  },
];

export interface StudioStageRailProps {
  activeStage: StudioStageId;
  attachmentsCount: number;
  wiringOk: boolean;
  simRulesCount: number;
  cadFeaturesCount: number;
  prototypeSummary: PrototypeSummary | null;
  onSelectStage: (stage: {
    id: StudioStageId;
    viewMode: StudioViewMode;
    workbenchTab: BottomWorkbenchTab;
  }) => void;
}

type ReadinessDot = "green" | "amber" | "neutral";

/**
 * Glassmorphic 5-Stage Guided Pipeline Rail synchronizing Viewport Mode and Bottom Workbench Tab.
 */
export function StudioStageRail({
  activeStage,
  attachmentsCount,
  wiringOk,
  simRulesCount,
  cadFeaturesCount,
  prototypeSummary,
  onSelectStage,
}: StudioStageRailProps): React.JSX.Element {
  const getDotStatus = (id: StudioStageId): ReadinessDot => {
    switch (id) {
      case "concept":
        return attachmentsCount > 0 ? "green" : "amber";
      case "wire":
        if (attachmentsCount === 0) return "neutral";
        return wiringOk ? "green" : "amber";
      case "simulate":
        return simRulesCount > 0 ? "green" : "neutral";
      case "cad":
        return cadFeaturesCount > 0 ? "green" : "neutral";
      case "pack": {
        const overall = prototypeSummary?.readiness?.overall;
        if (overall === "pass") return "green";
        if (overall === "warn" || overall === "fail") return "amber";
        return "neutral";
      }
    }
  };

  const dotClass = (status: ReadinessDot): string => {
    if (status === "green") return "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.75)]";
    if (status === "amber") return "bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.7)]";
    return "bg-slate-500";
  };

  const overallReadiness = prototypeSummary?.readiness?.overall;

  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-slate-950/75 px-3 py-2 backdrop-blur-md">
      <div className="flex flex-wrap items-center gap-1">
        {STAGES.map((stage, idx) => {
          const Icon = stage.icon;
          const isActive = activeStage === stage.id;
          const status = getDotStatus(stage.id);
          return (
            <React.Fragment key={stage.id}>
              <button
                type="button"
                onClick={() =>
                  onSelectStage({
                    id: stage.id,
                    viewMode: stage.viewMode,
                    workbenchTab: stage.workbenchTab,
                  })
                }
                className={cn(
                  "group flex items-center gap-2 rounded-lg border px-2.5 py-1.5 font-mono text-[11px] font-medium transition-all duration-200 cursor-pointer",
                  isActive
                    ? "border-cyan-400/70 bg-cyan-500/15 text-white shadow-sm"
                    : "border-white/5 bg-slate-900/60 text-slate-300 hover:border-white/20 hover:bg-slate-900 hover:text-white"
                )}
              >
                <span className={cn("h-2 w-2 shrink-0 rounded-full transition-all duration-200", dotClass(status))} />
                <Icon
                  className={cn(
                    "h-3.5 w-3.5 shrink-0 transition-colors duration-200",
                    isActive ? "text-cyan-300" : "text-slate-400 group-hover:text-cyan-300"
                  )}
                />
                <span className="whitespace-nowrap">{stage.label}</span>
              </button>
              {idx < STAGES.length - 1 && (
                <ChevronRight className="hidden h-3.5 w-3.5 shrink-0 text-slate-600 lg:block" />
              )}
            </React.Fragment>
          );
        })}
      </div>

      <div className="flex items-center gap-1.5 font-mono text-[10px]">
        <Badge
          variant={
            overallReadiness === "pass"
              ? "sky"
              : overallReadiness === "warn"
                ? "amber"
                : overallReadiness === "fail"
                  ? "fault"
                  : "neutral"
          }
        >
          {overallReadiness === "pass"
            ? "READY TO BUILD"
            : overallReadiness === "warn"
              ? "NEEDS REVIEW"
              : overallReadiness === "fail"
                ? "ACTION REQUIRED"
                : "PIPELINE"}
        </Badge>
      </div>
    </div>
  );
}
