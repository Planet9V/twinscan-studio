"use client";

import React from "react";
import { Layers, Sparkles, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { STUDIO_MODULES, STUDIO_PRESETS } from "@/config/studioModules";
import { useStudioModules } from "@/context/StudioModuleContext";
import { cn } from "@/lib/utils";

export function ModuleActivatorDrawer(): React.JSX.Element | null {
  const {
    drawerOpen,
    setDrawerOpen,
    activePreset,
    activeModules,
    isModuleActive,
    isSubmoduleActive,
    toggleModule,
    toggleSubmodule,
    applyPreset,
  } = useStudioModules();

  if (!drawerOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="Studio Modules and Presets"
    >
      <div className="flex max-h-[88vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-white/15 bg-eigenia-shell shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-eigenia-orange" />
              <h2 className="font-mono text-sm font-bold tracking-wide text-white">
                STUDIO MODULES &amp; SUBMODULES
              </h2>
              <Badge variant="sky">{activeModules.length}/5 Modules Active</Badge>
            </div>
            <p className="text-xs text-eigenia-muted">
              Activate only the capabilities you need. Unused routes stay out of your menus, heavy panels lazy-load, and robot polling pauses when Robot Ops / Spatial are off.
            </p>
          </div>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => setDrawerOpen(false)}
            aria-label="Close modules drawer"
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          {/* 1-Click Workspace Presets */}
          <div className="space-y-2">
            <div className="flex items-center gap-1.5 font-mono text-[11px] font-semibold uppercase tracking-wider text-eigenia-sky">
              <Sparkles className="h-3.5 w-3.5" />
              1-Click Workspace Profiles
            </div>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
              {STUDIO_PRESETS.map((preset) => {
                const selected = activePreset === preset.id;
                return (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => void applyPreset(preset.id)}
                    className={cn(
                      "flex flex-col items-start gap-1 rounded-xl border p-3 text-left transition-all cursor-pointer",
                      selected
                        ? "border-eigenia-orange bg-eigenia-orange/15 shadow-[0_0_16px_rgba(224,90,16,0.2)]"
                        : "border-white/10 bg-eigenia-obsidian/70 hover:border-eigenia-sky/50"
                    )}
                  >
                    <span className="font-mono text-xs font-bold text-white">{preset.label}</span>
                    <span className="text-[11px] leading-snug text-eigenia-muted">{preset.description}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Per-Module + Submodule Matrix */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {STUDIO_MODULES.map((mod) => {
              const active = isModuleActive(mod.id);
              return (
                <div
                  key={mod.id}
                  className={cn(
                    "flex flex-col justify-between gap-3 rounded-xl border p-4 transition-colors",
                    active
                      ? "border-eigenia-sky/40 bg-eigenia-obsidian/80"
                      : "border-white/10 bg-eigenia-obsidian/35 opacity-80"
                  )}
                >
                  <div className="space-y-2">
                    <div className="flex items-start justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-bold text-white">{mod.title}</span>
                          <Badge variant={active ? "sky" : "neutral"} className="text-[10px]">
                            {mod.hardwareNote}
                          </Badge>
                        </div>
                        <p className="text-xs text-slate-200">{mod.tagline}</p>
                        <p className="text-[11px] text-eigenia-muted">{mod.howItWorks}</p>
                      </div>
                      <Switch
                        checked={active}
                        disabled={Boolean(mod.locked)}
                        onCheckedChange={(checked) => void toggleModule(mod.id, checked)}
                        aria-label={`Toggle ${mod.title}`}
                      />
                    </div>

                    {/* Submodules */}
                    <div className="space-y-1.5 border-t border-white/10 pt-2.5">
                      <div className="font-mono text-[10px] uppercase tracking-wider text-eigenia-muted">
                        Submodules ({mod.submodules.filter((s) => isSubmoduleActive(s.id)).length}/{mod.submodules.length})
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {mod.submodules.map((sub) => {
                          const subActive = isSubmoduleActive(sub.id);
                          const isMandatory = ["mission", "config", "wiki"].includes(sub.id);
                          return (
                            <button
                              key={sub.id}
                              type="button"
                              disabled={isMandatory}
                              onClick={() => void toggleSubmodule(mod.id, sub.id, !subActive)}
                              title={sub.description}
                              className={cn(
                                "inline-flex items-center gap-1.5 rounded-md border px-2 py-1 font-mono text-[10px] transition-colors",
                                isMandatory ? "cursor-default" : "cursor-pointer",
                                subActive
                                  ? "border-eigenia-sky/50 bg-eigenia-sky/15 text-white"
                                  : "border-white/10 bg-black/20 text-eigenia-muted hover:border-white/30"
                              )}
                            >
                              <span
                                className={cn(
                                  "h-1.5 w-1.5 rounded-full",
                                  subActive ? "bg-emerald-400" : "bg-slate-600"
                                )}
                              />
                              <span>{sub.label}</span>
                              {sub.kind === "feature" && (
                                <span className="text-[9px] text-eigenia-amber">feature</span>
                              )}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between border-t border-white/10 px-5 py-3">
          <span className="font-mono text-[11px] text-eigenia-muted">
            Profile saved locally &amp; synced to <code className="text-eigenia-sky">/api/studio/modules</code>
          </span>
          <Button type="button" size="sm" onClick={() => setDrawerOpen(false)}>
            Done
          </Button>
        </div>
      </div>
    </div>
  );
}
