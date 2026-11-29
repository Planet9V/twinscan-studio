"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  BatteryCharging,
  Box,
  CheckCircle2,
  Download,
  Eye,
  EyeOff,
  FileCode2,
  Flame,
  Layers,
  Loader2,
  Plus,
  Scissors,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  getMountingTemplateSvgUrl,
  type CadBooleanOp,
  type CadCollisionReport,
  type CadDfmReport,
  type CadDocument,
  type CadFeature,
  type CadFeatureKind,
  type PrintMaterialSpec,
  type PrinterProfileSpec,
  type PrototypeSummary,
} from "@/lib/microbitApi";
import { cn } from "@/lib/utils";

interface CadStudioPanelProps {
  projectId?: string;
  forcedTab?: "tree" | "material" | "io" | "pack";
  cadDoc: CadDocument;
  materials: PrintMaterialSpec[];
  printers: PrinterProfileSpec[];
  dfm: CadDfmReport | null;
  prototypeSummary?: PrototypeSummary | null;
  collisionReport?: CadCollisionReport | null;
  selectedFeatureId: string | null;
  showOverhangHeatmap?: boolean;
  busy: string | null;
  onSelectFeature: (id: string | null) => void;
  onUpdateCadDoc: (next: CadDocument) => void;
  onToggleOverhangHeatmap?: () => void;
  onCheckCollisions?: () => void;
  onAutoClearCollisions?: () => void;
  onBuildProCase: () => void;
  onImportMesh: (file: File, op: CadBooleanOp) => void;
  onAddPhotoFeature?: (payload: {
    name: string;
    image_b64: string;
    operation: CadBooleanOp;
    width_mm: number;
    length_mm: number;
    height_mm: number;
    invert: boolean;
  }) => void;
  onExportCad: (fmt: "3mf" | "stl" | "glb" | "step") => void;
  onExportPrototypeZip?: () => void;
}

export function CadStudioPanel({
  projectId,
  forcedTab,
  cadDoc,
  materials,
  printers,
  dfm,
  prototypeSummary = null,
  collisionReport = null,
  selectedFeatureId,
  showOverhangHeatmap = false,
  busy,
  onSelectFeature,
  onUpdateCadDoc,
  onToggleOverhangHeatmap,
  onCheckCollisions,
  onAutoClearCollisions,
  onBuildProCase,
  onImportMesh,
  onAddPhotoFeature,
  onExportCad,
  onExportPrototypeZip,
}: CadStudioPanelProps): React.JSX.Element {
  const [tab, setTab] = useState<"tree" | "material" | "io" | "pack">(forcedTab || "tree");

  useEffect(() => {
    if (forcedTab) {
      setTab(forcedTab);
    }
  }, [forcedTab]);
  const [importOp, setImportOp] = useState<CadBooleanOp>("join");
  const [photoOp, setPhotoOp] = useState<CadBooleanOp>("join");
  const [photoName, setPhotoName] = useState("Custom Logo Relief");
  const [photoW, setPhotoW] = useState(36);
  const [photoH, setPhotoH] = useState(4);
  const [checkedSteps, setCheckedSteps] = useState<Record<string, boolean>>({});
  const fileRef = useRef<HTMLInputElement | null>(null);
  const photoRef = useRef<HTMLInputElement | null>(null);

  const selectedFeature = cadDoc.features.find((f) => f.id === selectedFeatureId) || null;
  const activeMat = materials.find((m) => m.id === cadDoc.material_id) || materials[0];

  const addFeature = (kind: CadFeatureKind, operation: CadBooleanOp, name: string, sizeMm: [number, number, number], posMm: [number, number, number]) => {
    const feat: CadFeature = {
      id: `ft_${Math.random().toString(36).slice(2, 8)}`,
      name,
      kind,
      operation,
      enabled: true,
      size_mm: sizeMm,
      position_mm: posMm,
      rotation_deg: [0, 0, 0],
      wall_mm: 2.4,
      corner_radius_mm: 3.0,
      insert_size: "M3",
      slot_count: 5,
    };
    const next = { ...cadDoc, features: [...cadDoc.features, feat] };
    onUpdateCadDoc(next);
    onSelectFeature(feat.id);
  };

  const updateFeature = (id: string, patch: Partial<CadFeature>) => {
    const next = {
      ...cadDoc,
      features: cadDoc.features.map((f) => (f.id === id ? { ...f, ...patch } : f)),
    };
    onUpdateCadDoc(next);
  };

  const moveFeatureOrder = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= cadDoc.features.length) return;
    const copy = [...cadDoc.features];
    const [item] = copy.splice(idx, 1);
    copy.splice(target, 0, item);
    onUpdateCadDoc({ ...cadDoc, features: copy });
  };

  const removeFeature = (id: string) => {
    if (selectedFeatureId === id) onSelectFeature(null);
    onUpdateCadDoc({ ...cadDoc, features: cadDoc.features.filter((f) => f.id !== id) });
  };

  return (
    <div className="space-y-3 rounded-lg border border-white/10 bg-eigenia-obsidian p-3">
      {/* Studio Header + 1-Click Pro Case + DFM Status */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Box className="h-4 w-4 text-eigenia-orange" />
          <span className="font-mono text-xs font-bold uppercase tracking-wider text-white">
            Pro CSG Boolean CAD &amp; 3D-Print Studio
          </span>
          <Badge variant="sky">{activeMat?.name || cadDoc.material_id}</Badge>
          {dfm && (
            <Badge variant={dfm.status === "pass" ? "sky" : dfm.status === "warn" ? "amber" : "fault"}>
              {dfm.status === "pass" ? "DFM PASS" : dfm.status === "warn" ? "DFM WARN" : "DFM FAIL"}
            </Badge>
          )}
        </div>

        <Button
          size="sm"
          variant="default"
          disabled={busy !== null}
          onClick={onBuildProCase}
          className="font-mono text-[10px]"
        >
          {busy === "procase" ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Sparkles className="h-3.5 w-3.5" />
          )}
          Build Pro Hardware Case (Shell + M3 Bosses + Cutouts)
        </Button>
      </div>

      {/* Compact 4-Gate Engineering Readiness & Stale-Enclosure Impact Alerts */}
      {prototypeSummary && (
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-1.5 font-mono text-[10px]">
            {prototypeSummary.readiness.gates.map((g) => (
              <Badge
                key={g.id}
                variant={g.status === "pass" ? "sky" : g.status === "warn" ? "amber" : "fault"}
                title={g.detail}
              >
                {g.label}: {g.detail}
              </Badge>
            ))}
            <Badge variant="neutral">
              BOM ${prototypeSummary.bom.total_cost_usd.toFixed(2)} · {prototypeSummary.bom.total_mass_g}g
            </Badge>
          </div>
          {prototypeSummary.readiness.impact_alerts.map((al, i) => (
            <div
              key={`imp_${i}`}
              className="flex flex-wrap items-center justify-between gap-2 rounded border border-amber-500/40 bg-amber-950/40 px-2.5 py-1.5 font-mono text-[10px] text-amber-200"
            >
              <span className="flex items-center gap-1.5">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-400" />
                {al}
              </span>
              <Button size="sm" variant="sky" className="h-5 px-2 text-[10px]" onClick={onBuildProCase}>
                Re-Fit Pro Case
              </Button>
            </div>
          ))}
        </div>
      )}

      {/* 4 Clean Engineering Tabs */}
      <div className="grid grid-cols-2 gap-1 rounded-md border border-white/10 bg-eigenia-shell p-1 font-mono text-[10px] sm:grid-cols-4">
        {(
          [
            { id: "tree", label: `1. Feature Tree (${cadDoc.features.length})` },
            { id: "material", label: "2. Material & DFM" },
            { id: "io", label: "3. Import / Export" },
            { id: "pack", label: "4. BOM & Build Pack" },
          ] as const
        ).map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={cn(
              "rounded px-2 py-1.5 font-semibold transition cursor-pointer",
              tab === t.id ? "bg-eigenia-orange text-black" : "text-eigenia-muted hover:text-white"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB 1: CHRONOLOGICAL FEATURE TREE + BOOLEAN JOIN / CUT / INTERSECT */}
      {tab === "tree" && (
        <div className="space-y-2.5">
          {/* Boolean Creation Toolbar */}
          <div className="flex flex-wrap gap-1">
            <Button
              size="sm"
              variant="secondary"
              className="h-6 px-2 font-mono text-[10px]"
              onClick={() => addFeature("shell_enclosure", "join", "Hollow Shell", [84, 74, 30], [0, -10, 0])}
            >
              <Plus className="h-3 w-3 text-emerald-400" /> Shell
            </Button>
            <Button
              size="sm"
              variant="secondary"
              className="h-6 px-2 font-mono text-[10px]"
              onClick={() => addFeature("rounded_box", "join", "Join Solid Block", [24, 24, 14], [0, 26, 0])}
            >
              <Plus className="h-3 w-3 text-emerald-400" /> Join Block
            </Button>
            <Button
              size="sm"
              variant="secondary"
              className="h-6 px-2 font-mono text-[10px]"
              onClick={() => addFeature("l_bracket", "join", "Mounting Ear / L-Bracket", [22, 18, 16], [42, 0, 0])}
            >
              <Plus className="h-3 w-3 text-emerald-400" /> Join Bracket
            </Button>
            <Button
              size="sm"
              variant="secondary"
              className="h-6 px-2 font-mono text-[10px]"
              onClick={() => addFeature("heat_set_boss", "join", "M3 Heat-Set Boss", [7.4, 7.4, 7], [16, 16, 2.4])}
            >
              <Plus className="h-3 w-3 text-amber-400" /> M3 Insert Boss
            </Button>
            <Button
              size="sm"
              variant="outline"
              className="h-6 border-red-500/40 px-2 font-mono text-[10px] text-red-300 hover:bg-red-950/50"
              onClick={() => addFeature("rounded_box", "cut", "Cut Port / Slot", [14, 10, 8], [0, 27, 6])}
            >
              <Scissors className="h-3 w-3" /> Cut Slot
            </Button>
            <Button
              size="sm"
              variant="outline"
              className="h-6 border-red-500/40 px-2 font-mono text-[10px] text-red-300 hover:bg-red-950/50"
              onClick={() => addFeature("cylinder", "cut", "Cut Round Bore", [16.6, 16.6, 14], [0, -37, 10])}
            >
              <Scissors className="h-3 w-3" /> Cut Hole
            </Button>
            <Button
              size="sm"
              variant="outline"
              className="h-6 border-red-500/40 px-2 font-mono text-[10px] text-red-300 hover:bg-red-950/50"
              onClick={() => addFeature("vent_grille_array", "cut", "Cut Vent Grille", [28, 10, 12], [0, 27, 8])}
            >
              <Scissors className="h-3 w-3" /> Cut Vents
            </Button>
          </div>

          {/* Split-Body Base+Lid & Overhang Heatmap Controls */}
          <div className="flex flex-wrap items-center gap-2 rounded-md border border-white/10 bg-eigenia-shell px-2.5 py-1.5 font-mono text-[10px]">
            <button
              type="button"
              onClick={() => onUpdateCadDoc({ ...cadDoc, split_lid_enabled: !cadDoc.split_lid_enabled })}
              className={cn(
                "rounded border px-2 py-0.5 font-semibold transition cursor-pointer",
                cadDoc.split_lid_enabled
                  ? "border-eigenia-sky bg-eigenia-sky/20 text-eigenia-sky"
                  : "border-white/10 text-eigenia-muted hover:text-white"
              )}
            >
              Split-Lid: {cadDoc.split_lid_enabled ? "ON" : "OFF"}
            </button>
            {cadDoc.split_lid_enabled && (
              <>
                <label className="flex items-center gap-1 text-eigenia-muted">
                  <span>Split Z</span>
                  <input
                    type="number"
                    step={1}
                    value={cadDoc.split_z_mm ?? 22}
                    onChange={(e) => onUpdateCadDoc({ ...cadDoc, split_z_mm: Number(e.target.value) || 20 })}
                    className="h-5 w-12 rounded border border-white/15 bg-eigenia-obsidian px-1 text-[10px] text-white"
                  />
                  <span>mm</span>
                </label>
                <label className="flex items-center gap-1 text-eigenia-muted">
                  <span>Explode</span>
                  <input
                    type="range"
                    min={0}
                    max={50}
                    step={2}
                    value={cadDoc.lid_explode_mm ?? 0}
                    onChange={(e) => onUpdateCadDoc({ ...cadDoc, lid_explode_mm: Number(e.target.value) })}
                    className="w-16 accent-eigenia-orange"
                  />
                </label>
              </>
            )}
            {onToggleOverhangHeatmap && (
              <button
                type="button"
                onClick={onToggleOverhangHeatmap}
                className={cn(
                  "rounded border px-2 py-0.5 font-semibold transition cursor-pointer",
                  showOverhangHeatmap
                    ? "border-red-500 bg-red-500/20 text-red-300"
                    : "border-white/10 text-eigenia-muted hover:text-white"
                )}
              >
                Overhang Heatmap: {showOverhangHeatmap ? "ON" : "OFF"}
              </button>
            )}
            {onCheckCollisions && (
              <button
                type="button"
                disabled={busy === "collisions"}
                onClick={onCheckCollisions}
                className="rounded border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 font-semibold text-amber-300 transition hover:bg-amber-500/20 cursor-pointer"
              >
                {busy === "collisions" ? "Checking..." : "3D Collision Check"}
              </button>
            )}
          </div>

          {/* 3D Boolean Interference / Collision Result Banner */}
          {collisionReport && collisionReport.has_enclosure && (
            <div
              className={cn(
                "flex flex-wrap items-center justify-between gap-2 rounded-md border px-2.5 py-1.5 font-mono text-[10px]",
                collisionReport.ok
                  ? "border-emerald-500/30 bg-emerald-950/30 text-emerald-300"
                  : "border-rose-500/40 bg-rose-950/40 text-rose-200"
              )}
            >
              <div>
                {collisionReport.ok ? (
                  <span>
                    ✓ 0 Collisions ({collisionReport.clear_count} electronic parts clear enclosure walls)
                  </span>
                ) : (
                  <span>
                    ⚠ {collisionReport.collision_count} Collision(s) ({collisionReport.total_overlap_mm3} mm³):{" "}
                    {collisionReport.items
                      .filter((i) => i.collides)
                      .map((i) => i.name)
                      .join(", ")}
                  </span>
                )}
              </div>
              {!collisionReport.ok && onAutoClearCollisions && (
                <Button
                  size="sm"
                  variant="secondary"
                  className="h-6 bg-rose-600 px-2 font-mono text-[10px] text-white hover:bg-rose-500"
                  disabled={busy === "auto_clear"}
                  onClick={onAutoClearCollisions}
                >
                  {busy === "auto_clear" ? "Carving..." : "1-Click Auto-Clear"}
                </Button>
              )}
            </div>
          )}

          {/* Chronological Feature History List */}
          {cadDoc.features.length === 0 ? (
            <div className="rounded-lg border border-dashed border-white/15 bg-eigenia-shell p-4 text-center font-mono text-[11px] text-eigenia-muted">
              No CSG features yet. Click <b>Build Pro Hardware Case</b> above or add a <b>Shell</b>, <b>Join</b>, or <b>Cut</b> feature.
            </div>
          ) : (
            <div className="max-h-48 space-y-1 overflow-y-auto pr-1">
              {cadDoc.features.map((feat, idx) => {
                const isSel = feat.id === selectedFeatureId;
                return (
                  <div
                    key={feat.id}
                    onClick={() => onSelectFeature(isSel ? null : feat.id)}
                    className={cn(
                      "flex cursor-pointer items-center justify-between gap-2 rounded border px-2.5 py-1.5 font-mono text-[10px] transition",
                      isSel
                        ? "border-eigenia-orange bg-eigenia-orange/15 text-white"
                        : "border-white/10 bg-eigenia-shell text-slate-300 hover:border-white/25",
                      !feat.enabled && "opacity-45"
                    )}
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="text-eigenia-muted">{idx + 1}.</span>
                      <Badge
                        variant={
                          feat.operation === "join"
                            ? "sky"
                            : feat.operation === "cut"
                              ? "fault"
                              : "amber"
                        }
                      >
                        {feat.operation.toUpperCase()}
                      </Badge>
                      <span className="truncate font-semibold">{feat.name}</span>
                      <span className="hidden text-eigenia-muted sm:inline">
                        {feat.size_mm[0]}×{feat.size_mm[1]}×{feat.size_mm[2]}mm
                      </span>
                    </div>

                    <div className="flex shrink-0 items-center gap-1" onClick={(e) => e.stopPropagation()}>
                      <button
                        type="button"
                        onClick={() => moveFeatureOrder(idx, -1)}
                        className="rounded p-0.5 text-eigenia-muted hover:text-white"
                        title="Move earlier in timeline"
                      >
                        <ArrowUp className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => moveFeatureOrder(idx, 1)}
                        className="rounded p-0.5 text-eigenia-muted hover:text-white"
                        title="Move later in timeline"
                      >
                        <ArrowDown className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => updateFeature(feat.id, { enabled: !feat.enabled })}
                        className="rounded p-0.5 text-eigenia-muted hover:text-eigenia-sky"
                        title={feat.enabled ? "Suppress feature" : "Enable feature"}
                      >
                        {feat.enabled ? <Eye className="h-3 w-3" /> : <EyeOff className="h-3 w-3" />}
                      </button>
                      <button
                        type="button"
                        onClick={() => removeFeature(feat.id)}
                        className="rounded p-0.5 text-eigenia-muted hover:text-eigenia-fault"
                        title="Delete feature"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Selected Feature Parametric Editor */}
          {selectedFeature && (
            <div className="space-y-2 rounded-lg border border-eigenia-orange/40 bg-eigenia-shell p-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Input
                  value={selectedFeature.name}
                  onChange={(e) => updateFeature(selectedFeature.id, { name: e.target.value })}
                  className="h-7 max-w-[220px] font-mono text-xs"
                />
                <div className="flex items-center gap-1 font-mono text-[10px]">
                  {(["join", "cut", "intersect"] as CadBooleanOp[]).map((op) => (
                    <button
                      key={op}
                      type="button"
                      onClick={() => updateFeature(selectedFeature.id, { operation: op })}
                      className={cn(
                        "rounded border px-2 py-0.5 uppercase transition",
                        selectedFeature.operation === op
                          ? op === "cut"
                            ? "border-red-500 bg-red-500/20 text-red-300"
                            : "border-eigenia-sky bg-eigenia-sky/20 text-eigenia-sky"
                          : "border-white/10 text-eigenia-muted"
                      )}
                    >
                      {op}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-3 gap-2 font-mono text-[10px] sm:grid-cols-6">
                {[
                  { label: "W (mm)", arr: "size_mm" as const, i: 0 },
                  { label: "L (mm)", arr: "size_mm" as const, i: 1 },
                  { label: "H (mm)", arr: "size_mm" as const, i: 2 },
                  { label: "X (mm)", arr: "position_mm" as const, i: 0 },
                  { label: "Y (mm)", arr: "position_mm" as const, i: 1 },
                  { label: "Z (mm)", arr: "position_mm" as const, i: 2 },
                ].map((f) => (
                  <label key={f.label} className="space-y-0.5 text-eigenia-muted">
                    <span>{f.label}</span>
                    <Input
                      type="number"
                      step={0.5}
                      value={selectedFeature[f.arr][f.i]}
                      onChange={(e) => {
                        const copy = [...selectedFeature[f.arr]] as [number, number, number];
                        copy[f.i] = Number(e.target.value) || 0;
                        updateFeature(selectedFeature.id, { [f.arr]: copy });
                      }}
                      className="h-7 font-mono text-xs"
                    />
                  </label>
                ))}
              </div>

              <div className="grid grid-cols-3 gap-2 font-mono text-[10px] sm:grid-cols-6">
                {[
                  { label: "Rot X°", i: 0 },
                  { label: "Rot Y°", i: 1 },
                  { label: "Rot Z°", i: 2 },
                ].map((r) => (
                  <label key={r.label} className="space-y-0.5 text-eigenia-muted">
                    <span>{r.label}</span>
                    <Input
                      type="number"
                      step={15}
                      value={selectedFeature.rotation_deg[r.i]}
                      onChange={(e) => {
                        const copy = [...selectedFeature.rotation_deg] as [number, number, number];
                        copy[r.i] = Number(e.target.value) || 0;
                        updateFeature(selectedFeature.id, { rotation_deg: copy });
                      }}
                      className="h-7 font-mono text-xs"
                    />
                  </label>
                ))}
                {selectedFeature.kind === "shell_enclosure" && (
                  <label className="space-y-0.5 text-eigenia-muted">
                    <span>Wall (mm)</span>
                    <Input
                      type="number"
                      step={0.2}
                      value={selectedFeature.wall_mm ?? 2.4}
                      onChange={(e) => updateFeature(selectedFeature.id, { wall_mm: Number(e.target.value) || 2.4 })}
                      className="h-7 font-mono text-xs"
                    />
                  </label>
                )}
                {selectedFeature.kind === "vent_grille_array" && (
                  <label className="space-y-0.5 text-eigenia-muted">
                    <span>Slots</span>
                    <Input
                      type="number"
                      value={selectedFeature.slot_count ?? 5}
                      onChange={(e) => updateFeature(selectedFeature.id, { slot_count: Number(e.target.value) || 5 })}
                      className="h-7 font-mono text-xs"
                    />
                  </label>
                )}
                {selectedFeature.kind === "heat_set_boss" && (
                  <label className="space-y-0.5 text-eigenia-muted">
                    <span>Insert</span>
                    <select
                      value={selectedFeature.insert_size || "M3"}
                      onChange={(e) => updateFeature(selectedFeature.id, { insert_size: e.target.value })}
                      className="h-7 w-full rounded border border-white/15 bg-eigenia-obsidian px-1.5 font-mono text-xs text-white"
                    >
                      <option value="M2">M2 (Ø3.2)</option>
                      <option value="M2.5">M2.5 (Ø3.6)</option>
                      <option value="M3">M3 (Ø4.0)</option>
                    </select>
                  </label>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 2: ENGINEERING 3D-PRINTING MATERIALS & DFM ANALYSIS */}
      {tab === "material" && (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
            {materials.map((m) => {
              const active = cadDoc.material_id === m.id;
              return (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => onUpdateCadDoc({ ...cadDoc, material_id: m.id })}
                  className={cn(
                    "rounded-lg border p-2 text-left font-mono transition cursor-pointer",
                    active
                      ? "border-eigenia-orange bg-eigenia-orange/15"
                      : "border-white/10 bg-eigenia-shell hover:border-white/25"
                  )}
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ backgroundColor: m.color_hex }} />
                    <span className="text-[9px] text-eigenia-sky">{m.process}</span>
                  </div>
                  <div className="mt-1 truncate text-[10px] font-bold text-white">{m.name}</div>
                  <div className="mt-0.5 text-[9px] text-eigenia-muted">
                    HDT {m.hdt_c}°C · ${m.cost_usd_per_kg}/kg
                  </div>
                </button>
              );
            })}
          </div>

          {activeMat && (
            <div className="rounded-lg border border-white/10 bg-eigenia-shell p-2.5 font-mono text-[10px] text-slate-300">
              <div className="flex flex-wrap items-center gap-2 text-white">
                <Flame className="h-3.5 w-3.5 text-eigenia-orange" />
                <span>Nozzle {activeMat.nozzle_temp_c || "UV"}°C / Bed {activeMat.bed_temp_c}°C</span>
                <span>· Shrinkage {activeMat.shrinkage_pct}%</span>
                <span>· Min Wall {activeMat.min_wall_mm} mm</span>
                <span>· Max Overhang {activeMat.max_overhang_deg}°</span>
              </div>
              <p className="mt-1 text-eigenia-muted">{activeMat.notes}</p>
            </div>
          )}

          {/* Printer, Nozzle, Infill & Shrinkage Compensation */}
          <div className="grid grid-cols-2 gap-2 font-mono text-[10px] sm:grid-cols-4">
            <label className="space-y-1 text-eigenia-muted">
              <span>Target 3D Printer</span>
              <select
                value={cadDoc.printer_id}
                onChange={(e) => onUpdateCadDoc({ ...cadDoc, printer_id: e.target.value })}
                className="h-7 w-full rounded border border-white/15 bg-eigenia-shell px-2 text-xs text-white"
              >
                {printers.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.bed_mm[0]}×{p.bed_mm[1]})
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1 text-eigenia-muted">
              <span>Nozzle (mm)</span>
              <select
                value={cadDoc.nozzle_mm}
                onChange={(e) => onUpdateCadDoc({ ...cadDoc, nozzle_mm: Number(e.target.value) })}
                className="h-7 w-full rounded border border-white/15 bg-eigenia-shell px-2 text-xs text-white"
              >
                <option value={0.2}>0.2 mm (Fine)</option>
                <option value={0.4}>0.4 mm (Standard)</option>
                <option value={0.6}>0.6 mm (Strong/CF)</option>
                <option value={0.8}>0.8 mm (Draft)</option>
              </select>
            </label>
            <label className="space-y-1 text-eigenia-muted">
              <span>Infill ({cadDoc.infill_pct}%)</span>
              <input
                type="range"
                min={15}
                max={100}
                step={5}
                value={cadDoc.infill_pct}
                onChange={(e) => onUpdateCadDoc({ ...cadDoc, infill_pct: Number(e.target.value) })}
                className="mt-1.5 w-full accent-eigenia-orange"
              />
            </label>
            <label className="flex flex-col justify-between text-eigenia-muted">
              <span>Shrinkage Scaling</span>
              <button
                type="button"
                onClick={() => onUpdateCadDoc({ ...cadDoc, apply_shrinkage: !cadDoc.apply_shrinkage })}
                className={cn(
                  "h-7 rounded border px-2 text-[10px] font-semibold transition",
                  cadDoc.apply_shrinkage
                    ? "border-eigenia-sky bg-eigenia-sky/20 text-eigenia-sky"
                    : "border-white/10 bg-eigenia-shell text-eigenia-muted"
                )}
              >
                {cadDoc.apply_shrinkage ? `ON (+${activeMat?.shrinkage_pct ?? 0.3}%)` : "OFF (1:1 Nominal)"}
              </button>
            </label>
          </div>

          {/* Live DFM Printability Report */}
          {dfm && (
            <div className="space-y-1.5 rounded-lg border border-white/10 bg-eigenia-shell p-2.5 font-mono text-[10px]">
              <div className="flex flex-wrap items-center gap-2 text-eigenia-sky">
                <Badge variant={dfm.is_watertight ? "sky" : "amber"}>
                  {dfm.is_watertight ? "MANIFOLD WATERTIGHT" : "OPEN MESH"}
                </Badge>
                <span>{dfm.mass_g}g</span>
                <span>· ${dfm.estimated_cost_usd.toFixed(2)}</span>
                <span>· ~{dfm.estimated_print_min} min</span>
                <span>· Overhangs: {dfm.overhang_pct}%</span>
                <span>
                  · {dfm.bounding_box_mm[0]}×{dfm.bounding_box_mm[1]}×{dfm.bounding_box_mm[2]} mm
                </span>
              </div>
              {dfm.errors.map((e, i) => (
                <div key={`e_${i}`} className="flex items-start gap-1.5 text-red-300">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>{e}</span>
                </div>
              ))}
              {dfm.warnings.map((w, i) => (
                <div key={`w_${i}`} className="flex items-start gap-1.5 text-amber-300">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>{w}</span>
                </div>
              ))}
              {dfm.errors.length === 0 && dfm.warnings.length === 0 && (
                <div className="flex items-center gap-1.5 text-emerald-300">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>All DFM printability, thermal, wall-thickness, and bed-fit checks passed!</span>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* TAB 3: IMPORT EXTERNAL .STL/.OBJ/.GLB & EXPORT .3MF/.STL/.GLB */}
      {tab === "io" && (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="space-y-2 rounded-lg border border-white/10 bg-eigenia-shell p-3">
            <div className="flex items-center gap-1.5 font-mono text-[11px] font-bold text-white">
              <Upload className="h-3.5 w-3.5 text-eigenia-sky" /> Import External 3D Mesh (.STL / .OBJ / .GLB)
            </div>
            <p className="text-[11px] text-eigenia-muted">
              Import any existing enclosure, bracket, or Thingiverse/Printables `.stl` directly into the Feature Tree, then <b>JOIN</b>, <b>CUT</b>, or <b>INTERSECT</b> it with your hardware cutouts!
            </p>
            <div className="flex flex-wrap items-center gap-1.5">
              <select
                value={importOp}
                onChange={(e) => setImportOp(e.target.value as CadBooleanOp)}
                className="h-7 rounded border border-white/15 bg-eigenia-obsidian px-2 font-mono text-[10px] text-white"
              >
                <option value="join">Boolean: JOIN (+)</option>
                <option value="cut">Boolean: CUT (−)</option>
                <option value="intersect">Boolean: INTERSECT (∩)</option>
              </select>
              <input
                ref={fileRef}
                type="file"
                accept=".stl,.obj,.glb,.gltf,.ply"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) onImportMesh(f, importOp);
                  e.target.value = "";
                }}
              />
              <Button
                size="sm"
                variant="sky"
                disabled={busy !== null}
                onClick={() => fileRef.current?.click()}
                className="h-7 font-mono text-[10px]"
              >
                {busy === "import" ? <Loader2 className="h-3 w-3 animate-spin" /> : <Upload className="h-3 w-3" />}
                Upload .STL / .OBJ / .GLB
              </Button>
            </div>
          </div>

          <div className="space-y-2 rounded-lg border border-white/10 bg-eigenia-shell p-3">
            <div className="flex items-center gap-1.5 font-mono text-[11px] font-bold text-white">
              <Layers className="h-3.5 w-3.5 text-eigenia-orange" /> Export Watertight Manufacturing Solid
            </div>
            <p className="text-[11px] text-eigenia-muted">
              Export your evaluated CSG solid directly for Bambu Studio, PrusaSlicer, or Cura (<b>.3MF</b> preserves exact watertight topology &amp; units).
            </p>
            <div className="flex flex-wrap gap-1.5">
              <Button
                size="sm"
                variant="default"
                disabled={busy !== null || cadDoc.features.length === 0}
                onClick={() => onExportCad("3mf")}
                className="h-7 font-mono text-[10px]"
              >
                <Download className="h-3 w-3" /> Export .3MF (Best)
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={busy !== null || cadDoc.features.length === 0}
                onClick={() => onExportCad("stl")}
                className="h-7 font-mono text-[10px]"
              >
                <Download className="h-3 w-3" /> Export .STL
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={busy !== null || cadDoc.features.length === 0}
                onClick={() => onExportCad("glb")}
                className="h-7 font-mono text-[10px]"
              >
                <Download className="h-3 w-3" /> Export .GLB
              </Button>
              <Button
                size="sm"
                variant="sky"
                disabled={busy !== null || cadDoc.features.length === 0}
                onClick={() => onExportCad("step")}
                className="h-7 font-mono text-[10px]"
              >
                <Download className="h-3 w-3" /> .STEP (CNC/CAD)
              </Button>
            </div>
          </div>

          {/* Photo -> 3D Emboss (JOIN) or Deboss (CUT) Feature */}
          {onAddPhotoFeature && (
            <div className="space-y-2 rounded-lg border border-white/10 bg-eigenia-shell p-3 sm:col-span-2">
              <div className="flex items-center gap-1.5 font-mono text-[11px] font-bold text-white">
                <Sparkles className="h-3.5 w-3.5 text-eigenia-orange" /> Photo → 3D Emboss (JOIN) / Deboss (CUT)
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <Input
                  value={photoName}
                  onChange={(e) => setPhotoName(e.target.value)}
                  className="h-7 max-w-[160px] font-mono text-xs"
                  placeholder="Logo name"
                />
                <select
                  value={photoOp}
                  onChange={(e) => setPhotoOp(e.target.value as CadBooleanOp)}
                  className="h-7 rounded border border-white/15 bg-eigenia-obsidian px-2 font-mono text-[10px] text-white"
                >
                  <option value="join">Emboss (JOIN +)</option>
                  <option value="cut">Deboss / Engrave (CUT −)</option>
                </select>
                <Input
                  type="number"
                  value={photoW}
                  onChange={(e) => setPhotoW(Number(e.target.value) || 36)}
                  className="h-7 w-14 font-mono text-xs"
                  title="Width mm"
                />
                <span className="font-mono text-[10px] text-eigenia-muted">mm ×</span>
                <Input
                  type="number"
                  value={photoH}
                  onChange={(e) => setPhotoH(Number(e.target.value) || 4)}
                  className="h-7 w-14 font-mono text-xs"
                  title="Relief depth mm"
                />
                <span className="font-mono text-[10px] text-eigenia-muted">mm depth</span>
                <input
                  ref={photoRef}
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (!f) return;
                    const reader = new FileReader();
                    reader.onload = () => {
                      const b64 = typeof reader.result === "string" ? reader.result : "";
                      if (b64) {
                        onAddPhotoFeature({
                          name: photoName.trim() || f.name,
                          image_b64: b64,
                          operation: photoOp,
                          width_mm: photoW,
                          length_mm: photoW,
                          height_mm: photoH,
                          invert: false,
                        });
                      }
                    };
                    reader.readAsDataURL(f);
                    e.target.value = "";
                  }}
                />
                <Button
                  size="sm"
                  variant="sky"
                  disabled={busy !== null}
                  onClick={() => photoRef.current?.click()}
                  className="h-7 font-mono text-[10px]"
                >
                  <Upload className="h-3 w-3" /> Upload Photo → 3D
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 4: UNIFIED BOM, POWER BUDGET, 3D WIRE CUT LIST & 1-CLICK MAKER BUILD PACK (.ZIP) */}
      {tab === "pack" && (
        <div className="space-y-3">
          {!prototypeSummary ? (
            <div className="rounded-lg border border-dashed border-white/15 bg-eigenia-shell p-4 text-center font-mono text-xs text-eigenia-muted">
              Loading engineering BOM, power budget, and wire cut list...
            </div>
          ) : (
            <>
              {/* Top Action Bar: 1-Click Complete Maker Release Pack (.ZIP) + 1:1 Fit Template (.SVG) */}
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-eigenia-sky/40 bg-eigenia-sky/10 p-2.5">
                <div className="font-mono text-[10px]">
                  <div className="font-bold text-white">
                    Complete Open-Source Hardware Prototype Pack (.ZIP)
                  </div>
                  <div className="text-eigenia-muted">
                    Includes .3MF + .STL + .STEP + 1:1 SVG + firmware + bom.csv + wire_cut_list.csv + ASSEMBLY_AND_BRINGUP.md
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  {projectId && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => window.open(getMountingTemplateSvgUrl(projectId), "_blank", "noopener,noreferrer")}
                      className="font-mono text-[10px] cursor-pointer"
                    >
                      <FileCode2 className="h-3.5 w-3.5 text-eigenia-sky" />
                      1:1 Fit Template (.SVG)
                    </Button>
                  )}
                  {onExportPrototypeZip && (
                    <Button
                      size="sm"
                      variant="default"
                      disabled={busy !== null}
                      onClick={onExportPrototypeZip}
                      className="font-mono text-[10px] cursor-pointer"
                    >
                      {busy === "zip" ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Download className="h-3.5 w-3.5" />
                      )}
                      Download Build Pack (.ZIP)
                    </Button>
                  )}
                </div>
              </div>

              {/* Power Budget + 125% PSU Headroom + Battery Runtime */}
              <div className="space-y-1.5 rounded-lg border border-white/10 bg-eigenia-shell p-2.5 font-mono text-[10px]">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-white">
                    Power Budget · Normal {prototypeSummary.power_budget.total_normal_ma} mA · Peak{" "}
                    {prototypeSummary.power_budget.total_peak_ma} mA
                  </span>
                  <Badge variant={prototypeSummary.power_budget.status === "pass" ? "sky" : "amber"}>
                    PSU ≥ {prototypeSummary.power_budget.recommended_psu_ma} mA (125%)
                  </Badge>
                </div>
                {(prototypeSummary.power_budget.battery_mah || 0) > 0 && (
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-emerald-500/30 bg-emerald-950/30 px-2 py-1 text-emerald-200">
                    <span className="flex items-center gap-1.5">
                      <BatteryCharging className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                      <span className="font-semibold">
                        {prototypeSummary.power_budget.battery_pack_name || "Battery Pack"} (
                        {prototypeSummary.power_budget.battery_mah} mAh)
                      </span>
                    </span>
                    <span>
                      Est. Runtime:{" "}
                      <b>
                        {prototypeSummary.power_budget.estimated_runtime_typical_hr != null
                          ? `${prototypeSummary.power_budget.estimated_runtime_typical_hr} hr`
                          : "—"}
                      </b>{" "}
                      typical ·{" "}
                      <b>
                        {prototypeSummary.power_budget.estimated_runtime_peak_hr != null
                          ? `${prototypeSummary.power_budget.estimated_runtime_peak_hr} hr`
                          : "—"}
                      </b>{" "}
                      peak
                    </span>
                  </div>
                )}
                {prototypeSummary.power_budget.warnings.map((w, i) => (
                  <div key={`pw_${i}`} className="flex items-start gap-1.5 text-amber-300">
                    <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />
                    <span>{w}</span>
                  </div>
                ))}
              </div>

              {/* Unified BOM (Electronics + Brass Inserts + Screws + Filament) */}
              <div className="overflow-x-auto rounded-lg border border-white/10 bg-eigenia-shell">
                <table className="w-full text-left font-mono text-[10px]">
                  <thead className="border-b border-white/10 text-eigenia-muted">
                    <tr>
                      <th className="px-2 py-1.5">ID</th>
                      <th className="px-2 py-1.5">Part</th>
                      <th className="px-2 py-1.5">Qty</th>
                      <th className="px-2 py-1.5">Mass</th>
                      <th className="px-2 py-1.5 text-right">Cost</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 text-slate-200">
                    {prototypeSummary.bom.items.map((it) => (
                      <tr key={it.item_id}>
                        <td className="px-2 py-1 text-eigenia-sky">{it.item_id}</td>
                        <td className="px-2 py-1">
                          <div className="font-semibold text-white">{it.name}</div>
                          <div className="text-[9px] text-eigenia-muted">{it.spec}</div>
                        </td>
                        <td className="px-2 py-1">{it.qty}</td>
                        <td className="px-2 py-1">{it.mass_g}g</td>
                        <td className="px-2 py-1 text-right">${it.total_cost_usd.toFixed(2)}</td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot className="border-t border-white/15 font-bold text-white">
                    <tr>
                      <td colSpan={3} className="px-2 py-1.5">
                        Total Prototype ({prototypeSummary.bom.item_count} line items)
                      </td>
                      <td className="px-2 py-1.5">{prototypeSummary.bom.total_mass_g}g</td>
                      <td className="px-2 py-1.5 text-right text-eigenia-orange">
                        ${prototypeSummary.bom.total_cost_usd.toFixed(2)}
                      </td>
                    </tr>
                  </tfoot>
                </table>
              </div>

              {/* 3D Wire Cut List */}
              {prototypeSummary.wire_cut_list.length > 0 && (
                <div className="space-y-1 rounded-lg border border-white/10 bg-eigenia-shell p-2.5 font-mono text-[10px]">
                  <div className="font-bold text-white">
                    3D Wire Cut List ({prototypeSummary.wire_cut_list.length} leads · +25% slack)
                  </div>
                  <div className="max-h-32 space-y-1 overflow-y-auto pr-1">
                    {prototypeSummary.wire_cut_list.map((w) => (
                      <div key={w.wire_id} className="flex flex-wrap items-center justify-between gap-2 text-slate-300">
                        <span className="flex items-center gap-1.5">
                          <span className="inline-block h-2 w-2 rounded-full" style={{ backgroundColor: w.color }} />
                          <b className="text-white">{w.wire_id}</b> {w.from} → {w.to}
                        </span>
                        <span className="text-eigenia-sky">
                          {w.length_mm} mm · {w.awg}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Interactive Cold-Test -> Hot-Test Bring-Up Checklist */}
              <div className="space-y-1.5 rounded-lg border border-white/10 bg-eigenia-shell p-2.5 font-mono text-[10px]">
                <div className="font-bold text-white">Assembly &amp; Bring-Up Safety Checklist</div>
                {prototypeSummary.bringup_checklist.map((st) => {
                  const done = Boolean(checkedSteps[st.id]);
                  return (
                    <label key={st.id} className="flex cursor-pointer items-start gap-2 text-slate-300">
                      <input
                        type="checkbox"
                        checked={done}
                        onChange={() => setCheckedSteps((prev) => ({ ...prev, [st.id]: !prev[st.id] }))}
                        className="mt-0.5 accent-eigenia-orange"
                      />
                      <span className={cn(done && "line-through opacity-55")}>
                        <b className="text-eigenia-sky">[{st.phase}]</b> {st.text}
                      </span>
                    </label>
                  );
                })}
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
