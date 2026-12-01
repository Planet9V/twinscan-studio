"use client";

import React, { useMemo, useState } from "react";
import { Radio, ShieldCheck, Sparkles, Volume2, Layers } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { MicrobitProject } from "@/lib/microbitApi";
import { cn } from "@/lib/utils";

interface PairedDuoStagePanelProps {
  project: MicrobitProject;
  allProjects: MicrobitProject[];
  onSwitchProject?: (projectId: string) => void;
  onExportEnvelope?: () => void;
}

const TRAUMA_BITS = [
  { id: "drop", label: "Drop > 4G", bit: 0x01, lead: "Unit A: Did you just hear a luggage thud?", reply: "Unit B (Carousel): OW! I felt that in my flip-flops.", punch: "Unit A: Stay strong little tag, baggage claim is ahead." },
  { id: "carousel", label: "Carousel Spin", bit: 0x02, lead: "Unit A: Wait... I smell Jet-A fuel and circular velocity!", reply: "Unit B (Carousel): Wheeee! Again! Is this the Tilt-A-Whirl?!", punch: "Unit A: Don't get dizzy, humans are at Belt 4!" },
  { id: "cargo_dark", label: "Cargo Dark 2h+", bit: 0x04, lead: "Unit A: Cabin overhead bin check — you awake down there?", reply: "Unit B (Cargo): Hello? ...Anyone? *robotic snore*", punch: "Unit A: Hang in there, landing gear is down." },
  { id: "inverted", label: "Inverted > 90°", bit: 0x08, lead: "Unit A: Telemetry says someone stacked you upside down.", reply: "Unit B (Tag): I'm— I'm inverted. Somebody call Goose.", punch: "Unit A: Rolling for carousel reunion!" },
  { id: "low_batt", label: "Coin Cell Low", bit: 0x10, lead: "Unit A: Battery telemetry ping on CR2032 parallel bus.", reply: "Unit B (Tag): Running on supercap reserve — feed me a fresh coin cell!", punch: "Unit A: Noted — logging refill alert." },
] as const;

/**
 * Interactive Paired Pro Duo BLE Proximity & Banter Simulator + Snapmaker U1 4-Toolhead Matrix.
 */
export function PairedDuoStagePanel({
  project,
  allProjects,
  onSwitchProject,
  onExportEnvelope,
}: PairedDuoStagePanelProps): React.JSX.Element {
  const [distanceMeters, setDistanceMeters] = useState<number>(2.5);
  const [traumaMask, setTraumaMask] = useState<number>(0x02);
  const [activeGagIdx, setActiveGagIdx] = useState<number>(1);
  const [banterStep, setBanterStep] = useState<number>(0);

  const simulatedRssi = useMemo(() => {
    // Log-distance path-loss model anchored around -58 dBm @ 1 m
    const clampedD = Math.max(0.4, distanceMeters);
    return Math.round(-58 - 20 * Math.log10(clampedD));
  }, [distanceMeters]);

  const hysteresisState = useMemo(() => {
    if (simulatedRssi >= -68) return { label: "BANTER TRIGGERED (>= -68 dBm)", color: "border-emerald-500/40 bg-emerald-950/70 text-emerald-300" };
    if (simulatedRssi > -82) return { label: "HYSTERESIS HOLD (-69 to -82 dBm)", color: "border-amber-500/40 bg-amber-950/70 text-amber-300" };
    return { label: "OUT OF RANGE · RE-ARMED (< -82 dBm)", color: "border-slate-600/40 bg-slate-900 text-slate-300" };
  }, [simulatedRssi]);

  const mfgHexPacket = useMemo(() => {
    const seq = 17 + banterStep;
    const stateByte = simulatedRssi >= -68 ? "02" : "01";
    const gagHex = (activeGagIdx + 1).toString(16).padStart(2, "0").toUpperCase();
    const maskHex = traumaMask.toString(16).padStart(2, "0").toUpperCase();
    const seqHi = ((seq >> 8) & 0xff).toString(16).padStart(2, "0").toUpperCase();
    const seqLo = (seq & 0xff).toString(16).padStart(2, "0").toUpperCase();
    const crcVal = (0x42 ^ traumaMask ^ (activeGagIdx + 1) ^ seq) & 0xff;
    const crcHex = crcVal.toString(16).padStart(2, "0").toUpperCase();
    return `BC 44 0A ${maskHex} ${stateByte} ${gagHex} ${seqHi} ${seqLo} 9F ${crcHex}`;
  }, [activeGagIdx, banterStep, simulatedRssi, traumaMask]);

  const siblingProjects = useMemo(() => {
    const famId = project.product_family?.family_id;
    if (!famId) return allProjects.filter((p) => p.name.toLowerCase().includes("baggage")).slice(0, 3);
    return allProjects.filter((p) => p.product_family?.family_id === famId);
  }, [allProjects, project.product_family]);

  const selectedGag = TRAUMA_BITS[activeGagIdx] || TRAUMA_BITS[1];

  return (
    <Card className="border-cyan-500/30 bg-slate-950/90 text-slate-100">
      <CardHeader className="pb-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Radio className="h-4 w-4 text-cyan-400" />
            <CardTitle className="text-sm font-semibold text-white">
              Pro Duo Paired Stage · BLE Proximity &amp; Snapmaker U1
            </CardTitle>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="neutral" className={cn("font-mono text-[10px]", hysteresisState.color)}>
              {simulatedRssi} dBm · {hysteresisState.label}
            </Badge>
            {onExportEnvelope && (
              <Button size="sm" variant="outline" className="h-7 text-[11px] cursor-pointer" onClick={onExportEnvelope}>
                Export Envelope v2
              </Button>
            )}
          </div>
        </div>
      </CardHeader>

      <CardContent className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Column 1: Unit A <-> Unit B Distance Slider & Sibling Switcher */}
        <div className="space-y-2.5 rounded-xl border border-white/10 bg-slate-900/60 p-3">
          <div className="flex items-center justify-between text-xs font-medium text-slate-300">
            <span>Unit A ↔ Unit B Separation</span>
            <span className="font-mono text-cyan-300">{distanceMeters.toFixed(1)} m</span>
          </div>
          <input
            type="range"
            min={0.5}
            max={12.0}
            step={0.5}
            value={distanceMeters}
            onChange={(e) => setDistanceMeters(Number(e.target.value))}
            className="w-full accent-cyan-400 cursor-pointer"
          />
          <div className="flex flex-wrap gap-1 pt-1">
            {TRAUMA_BITS.map((tb, idx) => {
              const active = (traumaMask & tb.bit) !== 0;
              return (
                <button
                  key={tb.id}
                  type="button"
                  onClick={() => {
                    setTraumaMask((m) => (m ^ tb.bit) || tb.bit);
                    setActiveGagIdx(idx);
                  }}
                  className={cn(
                    "rounded-md border px-2 py-1 text-[10px] font-medium transition cursor-pointer",
                    active
                      ? "border-orange-400/60 bg-orange-500/20 text-orange-200"
                      : "border-white/10 bg-slate-950/60 text-slate-400 hover:text-white"
                  )}
                >
                  {tb.label}
                </button>
              );
            })}
          </div>
          <div className="rounded-lg border border-white/10 bg-black/50 p-2 font-mono text-[10px] text-emerald-300">
            <div className="text-[9px] uppercase text-slate-400">0xFF BLE Manufacturer Packet (10B)</div>
            {mfgHexPacket}
          </div>
          {siblingProjects.length > 0 && onSwitchProject && (
            <div className="flex flex-wrap gap-1 pt-1">
              {siblingProjects.map((sib) => (
                <Button
                  key={sib.id}
                  size="sm"
                  variant={sib.id === project.id ? "default" : "outline"}
                  className="h-6 px-2 text-[10px] cursor-pointer"
                  onClick={() => onSwitchProject(sib.id)}
                >
                  {sib.product_family?.unit_role || sib.product_family?.unit_label || sib.name.split("—").pop()?.trim() || sib.name}
                </Button>
              ))}
            </div>
          )}
        </div>

        {/* Column 2: Synchronized 3-Turn Banter Playback */}
        <div className="space-y-2 rounded-xl border border-white/10 bg-slate-900/60 p-3">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-xs font-semibold text-white">
              <Volume2 className="h-3.5 w-3.5 text-orange-400" /> Synchronized Dialogue
            </span>
            <Button
              size="sm"
              className="h-7 gap-1 bg-orange-500 px-2.5 text-[11px] text-black hover:bg-orange-400 cursor-pointer"
              onClick={() => {
                setDistanceMeters(1.8);
                setBanterStep((s) => (s + 1) % 3);
              }}
            >
              <Sparkles className="h-3 w-3" /> Fire Carousel Reunion
            </Button>
          </div>
          <div className="space-y-1.5 text-[11px]">
            <div className={cn("rounded-lg border p-2", banterStep === 0 ? "border-cyan-400/60 bg-cyan-950/40 text-cyan-100" : "border-white/10 bg-black/40 text-slate-300")}>
              <span className="font-mono text-[9px] text-cyan-400">T1 · A_Lead: </span>
              {selectedGag.lead}
            </div>
            <div className={cn("rounded-lg border p-2", banterStep === 1 ? "border-orange-400/60 bg-orange-950/40 text-orange-100" : "border-white/10 bg-black/40 text-slate-300")}>
              <span className="font-mono text-[9px] text-orange-400">T2 · B_Reply (Robotic): </span>
              {selectedGag.reply}
            </div>
            <div className={cn("rounded-lg border p-2", banterStep === 2 ? "border-emerald-400/60 bg-emerald-950/40 text-emerald-100" : "border-white/10 bg-black/40 text-slate-300")}>
              <span className="font-mono text-[9px] text-emerald-400">T3 · A_Punchline: </span>
              {selectedGag.punch}
            </div>
          </div>
        </div>

        {/* Column 3: Snapmaker U1 4-Toolhead + Commercial Economics */}
        <div className="space-y-2 rounded-xl border border-white/10 bg-slate-900/60 p-3">
          <div className="flex items-center justify-between text-xs font-semibold text-white">
            <span className="flex items-center gap-1.5">
              <Layers className="h-3.5 w-3.5 text-emerald-400" /> Snapmaker U1 Single-Setting Recipe
            </span>
            <Badge variant="sky" className="text-[9px]">4 Toolheads</Badge>
          </div>
          <div className="grid grid-cols-2 gap-1.5 text-[10px]">
            <div className="rounded border border-white/10 bg-black/40 p-1.5">
              <div className="font-mono text-amber-300">T0 · Chassis</div>
              <div className="text-slate-300">PETG Peanut Brown (240°C)</div>
            </div>
            <div className="rounded border border-white/10 bg-black/40 p-1.5">
              <div className="font-mono text-amber-200">T1 · Inlay</div>
              <div className="text-slate-300">PETG Cream 0.4mm Stitch</div>
            </div>
            <div className="rounded border border-white/10 bg-black/40 p-1.5">
              <div className="font-mono text-cyan-300">T2 · Seal</div>
              <div className="text-slate-300">TPU 95A Gasket &amp; Bumpers</div>
            </div>
            <div className="rounded border border-white/10 bg-black/40 p-1.5">
              <div className="font-mono text-emerald-300">T3 · Support</div>
              <div className="text-slate-300">PVA Soluble (0mm Z-gap)</div>
            </div>
          </div>
          <div className="flex items-center justify-between rounded-lg border border-emerald-500/30 bg-emerald-950/30 px-2.5 py-1.5 text-[10px] text-emerald-200">
            <span className="flex items-center gap-1">
              <ShieldCheck className="h-3.5 w-3.5" /> Pro Duo DTC Hero SKU
            </span>
            <span className="font-mono font-semibold">$64.99 Retail · $21.00 COGS (~68%)</span>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
