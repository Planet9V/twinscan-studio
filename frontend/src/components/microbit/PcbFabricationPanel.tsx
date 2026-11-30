"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Cpu, Download, Layers, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useStudioModules } from "@/context/StudioModuleContext";
import {
  fetchProjectPcbLayout,
  getProjectGerbersZipUrl,
  getProjectKicadPcbUrl,
  type CarrierPcbLayout,
} from "@/lib/microbitApi";
import { cn } from "@/lib/utils";

interface PcbFabricationPanelProps {
  projectId: string;
  revisionKey: number;
}

export function PcbFabricationPanel({ projectId, revisionKey }: PcbFabricationPanelProps): React.JSX.Element {
  const { isSubmoduleActive, toggleSubmodule } = useStudioModules();
  const pcbEnabled = isSubmoduleActive("pcb_fabrication");

  const [layout, setLayout] = useState<CarrierPcbLayout | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hoverNet, setHoverNet] = useState<string | null>(null);
  const [layers, setLayers] = useState({
    top: true,
    bottom: true,
    silk: true,
    drills: true,
    outline: true,
  });

  const loadLayout = useCallback(async () => {
    if (!pcbEnabled) return;
    setBusy(true);
    setError(null);
    try {
      const data = await fetchProjectPcbLayout(projectId);
      setLayout(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to compute carrier PCB layout");
    } finally {
      setBusy(false);
    }
  }, [pcbEnabled, projectId]);

  useEffect(() => {
    void loadLayout();
  }, [loadLayout, revisionKey]);

  if (!pcbEnabled) {
    return (
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-dashed border-eigenia-sky/35 bg-eigenia-obsidian/50 p-3">
        <div className="space-y-0.5">
          <div className="font-mono text-xs font-bold text-white">
            Carrier PCB &amp; RS-274X Gerber Submodule (Inactive)
          </div>
          <p className="text-[11px] text-eigenia-muted">
            Activate to auto-route a 2-layer carrier PCB aligned with your enclosure and export JLCPCB Gerbers + KiCad `.kicad_pcb`.
          </p>
        </div>
        <Button
          type="button"
          size="sm"
          onClick={() => void toggleSubmodule("hardware_cad", "pcb_fabrication", true)}
          className="gap-1.5 font-mono text-[11px]"
        >
          <Layers className="h-3.5 w-3.5" />
          Activate PCB Fabrication
        </Button>
      </div>
    );
  }

  const w = layout?.board.width_mm ?? 60;
  const h = layout?.board.height_mm ?? 50;
  const drcStatus = layout?.drc.status ?? "PASS";

  return (
    <Card className="mt-3 border-emerald-500/30 bg-slate-950/85">
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-2">
        <div className="flex flex-wrap items-center gap-2">
          <Cpu className="h-4 w-4 text-emerald-400" />
          <CardTitle className="font-mono text-xs uppercase tracking-wider text-white">
            2-Layer Carrier PCB Layout &amp; Fabrication (FR-4 1.6mm)
          </CardTitle>
          <Badge variant={drcStatus === "PASS" ? "sky" : drcStatus === "WARN" ? "amber" : "fault"}>
            DRC: {drcStatus}
          </Badge>
          {layout && (
            <Badge variant="neutral" className="font-mono text-[10px]">
              {w}×{h} mm · {layout.drc.stats.traces} traces · {layout.drc.stats.vias} vias
            </Badge>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <Button size="sm" variant="ghost" onClick={() => void loadLayout()} disabled={busy} className="h-7 px-2 text-xs">
            <RefreshCw className={cn("h-3.5 w-3.5", busy && "animate-spin")} />
          </Button>
          <Button size="sm" variant="sky" asChild className="h-7 gap-1 font-mono text-[10px]">
            <a href={getProjectGerbersZipUrl(projectId)} download>
              <Download className="h-3 w-3" /> Gerbers .ZIP (JLCPCB)
            </a>
          </Button>
          <Button size="sm" variant="outline" asChild className="h-7 gap-1 font-mono text-[10px]">
            <a href={getProjectKicadPcbUrl(projectId)} download>
              <Download className="h-3 w-3" /> .kicad_pcb
            </a>
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-3">
        {error && (
          <div className="rounded border border-eigenia-fault/40 bg-eigenia-fault/15 px-2.5 py-1.5 font-mono text-[11px] text-eigenia-fault">
            {error}
          </div>
        )}

        {/* Layer Visibility Toggles */}
        <div className="flex flex-wrap items-center gap-1.5">
          {(
            [
              { key: "top", label: "F.Cu Top", color: "bg-rose-500" },
              { key: "bottom", label: "B.Cu Bottom", color: "bg-sky-400" },
              { key: "silk", label: "Silkscreen", color: "bg-slate-200" },
              { key: "drills", label: "Drills & Vias", color: "bg-amber-400" },
              { key: "outline", label: "Edge.Cuts", color: "bg-emerald-400" },
            ] as const
          ).map((item) => {
            const on = layers[item.key];
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => setLayers((prev) => ({ ...prev, [item.key]: !prev[item.key] }))}
                className={cn(
                  "inline-flex cursor-pointer items-center gap-1.5 rounded border px-2 py-0.5 font-mono text-[10px] transition",
                  on ? "border-white/25 bg-white/10 text-white" : "border-white/10 bg-black/20 text-slate-500"
                )}
              >
                <span className={cn("h-2 w-2 rounded-full", on ? item.color : "bg-slate-700")} />
                {item.label}
              </button>
            );
          })}
          {hoverNet && (
            <Badge variant="amber" className="ml-auto font-mono text-[10px]">
              Net: {hoverNet}
            </Badge>
          )}
        </div>

        {/* Interactive 2D Gerber SVG Preview */}
        {layout && (
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
            <div className="overflow-hidden rounded-xl border border-white/10 bg-[#07150d] p-2 lg:col-span-8">
              <svg
                viewBox={`-4 -4 ${w + 8} ${h + 8}`}
                className="h-56 w-full"
                role="img"
                aria-label="2-Layer Carrier PCB Preview"
              >
                {/* FR-4 Solder Mask Substrate */}
                <rect x={0} y={0} width={w} height={h} rx={1.5} fill="#0c3a22" />

                {/* Bottom Copper Traces (B.Cu) */}
                {layers.bottom &&
                  layout.traces
                    .filter((t) => t.layer === "B.Cu")
                    .map((t, i) => (
                      <line
                        key={`b-${i}`}
                        x1={t.x1_mm}
                        y1={t.y1_mm}
                        x2={t.x2_mm}
                        y2={t.y2_mm}
                        stroke={hoverNet === t.net ? "#fef08a" : "#38bdf8"}
                        strokeOpacity={hoverNet && hoverNet !== t.net ? 0.25 : 0.85}
                        strokeWidth={t.width_mm}
                        strokeLinecap="round"
                        onMouseEnter={() => setHoverNet(t.net)}
                        onMouseLeave={() => setHoverNet(null)}
                      />
                    ))}

                {/* Top Copper Traces (F.Cu) */}
                {layers.top &&
                  layout.traces
                    .filter((t) => t.layer === "F.Cu")
                    .map((t, i) => (
                      <line
                        key={`f-${i}`}
                        x1={t.x1_mm}
                        y1={t.y1_mm}
                        x2={t.x2_mm}
                        y2={t.y2_mm}
                        stroke={hoverNet === t.net ? "#fef08a" : "#fb7185"}
                        strokeOpacity={hoverNet && hoverNet !== t.net ? 0.25 : 0.92}
                        strokeWidth={t.width_mm}
                        strokeLinecap="round"
                        onMouseEnter={() => setHoverNet(t.net)}
                        onMouseLeave={() => setHoverNet(null)}
                      />
                    ))}

                {/* Silkscreen Footprint Outlines + Refs */}
                {layers.silk &&
                  layout.footprints.map((fp) => (
                    <g key={fp.ref}>
                      <rect
                        x={fp.x_mm - fp.width_mm / 2}
                        y={fp.y_mm - fp.height_mm / 2}
                        width={fp.width_mm}
                        height={fp.height_mm}
                        fill="none"
                        stroke="#e2e8f0"
                        strokeOpacity={0.7}
                        strokeWidth={0.22}
                      />
                      <text
                        x={fp.x_mm}
                        y={fp.y_mm - fp.height_mm / 2 - 0.8}
                        textAnchor="middle"
                        fontSize={2.1}
                        fill="#f8fafc"
                        fontFamily="monospace"
                      >
                        {fp.ref}
                      </text>
                    </g>
                  ))}

                {/* Component Pads */}
                {(layers.top || layers.bottom) &&
                  layout.footprints.flatMap((fp) =>
                    fp.pads.map((pad) => (
                      <g
                        key={`${fp.ref}-${pad.num}`}
                        onMouseEnter={() => setHoverNet(pad.net)}
                        onMouseLeave={() => setHoverNet(null)}
                      >
                        {pad.shape === "rect" ? (
                          <rect
                            x={pad.x_mm - pad.size_mm / 2}
                            y={pad.y_mm - pad.size_mm / 2}
                            width={pad.size_mm}
                            height={pad.size_mm}
                            fill={hoverNet === pad.net ? "#fef08a" : "#eab308"}
                          />
                        ) : (
                          <circle
                            cx={pad.x_mm}
                            cy={pad.y_mm}
                            r={pad.size_mm / 2}
                            fill={hoverNet === pad.net ? "#fef08a" : "#eab308"}
                          />
                        )}
                        {layers.drills && (
                          <circle cx={pad.x_mm} cy={pad.y_mm} r={pad.drill_mm / 2} fill="#07150d" />
                        )}
                      </g>
                    ))
                  )}

                {/* Vias & M3 Mounting Holes */}
                {layers.drills && (
                  <>
                    {layout.vias.map((via, idx) => (
                      <g key={`via-${idx}`}>
                        <circle cx={via.x_mm} cy={via.y_mm} r={via.size_mm / 2} fill="#f59e0b" />
                        <circle cx={via.x_mm} cy={via.y_mm} r={via.drill_mm / 2} fill="#07150d" />
                      </g>
                    ))}
                    {layout.mounting_holes.map((mh) => (
                      <g key={mh.id}>
                        <circle cx={mh.x_mm} cy={mh.y_mm} r={mh.pad_mm / 2} fill="#94a3b8" fillOpacity={0.35} />
                        <circle cx={mh.x_mm} cy={mh.y_mm} r={mh.drill_mm / 2} fill="#07150d" />
                      </g>
                    ))}
                  </>
                )}

                {/* Edge.Cuts Outline */}
                {layers.outline && (
                  <rect x={0} y={0} width={w} height={h} fill="none" stroke="#34d399" strokeWidth={0.35} />
                )}
              </svg>
            </div>

            {/* DRC Rule Breakdown */}
            <div className="space-y-1.5 rounded-xl border border-white/10 bg-eigenia-obsidian/70 p-2.5 lg:col-span-4">
              <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-eigenia-sky">
                Design Rule Check (JLCPCB 2-Layer)
              </div>
              {layout.drc.rules.map((r) => (
                <div key={r.rule} className="flex items-center justify-between border-b border-white/5 py-1 font-mono text-[10px]">
                  <span className="text-slate-300">{r.rule}</span>
                  <div className="flex items-center gap-1.5">
                    <span className="text-eigenia-muted">{r.measured}</span>
                    <Badge variant={r.status === "PASS" ? "sky" : r.status === "WARN" ? "amber" : "fault"} className="text-[9px]">
                      {r.status}
                    </Badge>
                  </div>
                </div>
              ))}
              <div className="pt-1 font-mono text-[10px] text-eigenia-muted">
                Also bundled in Maker Release .ZIP (<code className="text-white">PCB_Fabrication/</code>).
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
