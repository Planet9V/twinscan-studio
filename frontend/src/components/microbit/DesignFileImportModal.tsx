"use client";

import React, { useEffect, useState } from "react";
import {
  Box,
  CheckCircle2,
  Cpu,
  ExternalLink,
  FileCode2,
  FileText,
  Layers,
  Loader2,
  Upload,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  buildDesignBlueprint,
  parseDesignFile,
  parseDesignText,
  type BoardId,
  type BoardProfile,
  type DesignBlueprint,
  type MicrobitAccessorySpec,
  type MicrobitProject,
} from "@/lib/microbitApi";
import { cn } from "@/lib/utils";

interface DesignFileImportModalProps {
  open: boolean;
  initialBlueprint: DesignBlueprint | null;
  boards: BoardProfile[];
  onClose: () => void;
  onBuilt: (
    projects: MicrobitProject[],
    accessories: MicrobitAccessorySpec[],
    summary: string
  ) => void;
}

const SAMPLE_SNIPPET = `Baggage Claims Pro Duo
Build List: Unit A — Carry-On Pro (~$42 Prototype)
| Component | Exact Spec / Model | Qty | Est. Price | Where to Buy |
|---|---|---|---|---|
| MCU | Seeed XIAO ESP32S3 Pre-Soldered X004IJNBVP | 1 | $7.50 | Micro Center / DigiKey / Amazon |
| Audio Amp | MAX98357A 3.2W Class-D I2S mono breakout | 1 | $5.95 | Adafruit / Amazon |
| Speaker | 40 mm 4 Ω 3W full-range mini speaker (enclosed/cavity style) | 1 | $4.00 | Amazon / DigiKey |
| Handle Sensor | Interlink FSR 408 strip (100 mm, solder tabs) | 1 | $3.99 | Interlink / DigiKey |
| Motion Sensor | LSM6DS3 6-axis IMU I2C breakout | 1 | $6.00 | Amazon / SparkFun |
| Battery | 3.7V 1000 mAh Li-Po with JST-PH connector | 1 | $8.95 | Adafruit / Amazon |

Build List: Unit B — Baggage Tag Sidekick (~$16 Prototype)
| Component | Exact Spec / Model | Qty | Est. Price | Where to Buy |
|---|---|---|---|---|
| MCU | Seeed XIAO MG24 Sense (ultra-low-power BLE) | 1 | $9.16 | Micro Center / Seeed |
| Voice Module | WT588F02B-8S Voice Module | 1 | $2.50 | AliExpress / Amazon |
| Speaker | 20 mm 8 Ω 0.5W ultra-thin mylar speaker | 1 | $1.50 | Amazon / DigiKey |
| Power | 2x CR2032 coin-cell holder (UL 4200A M2 screw) | 1 | $2.00 | Amazon / DigiKey |
| Tag Hardware | Braided steel luggage-tag cable loop | 1 | $1.00 | Amazon |`;

/** Interactive modal to upload or paste a full multi-unit hardware design spec & build all units on canvas. */
export function DesignFileImportModal({
  open,
  initialBlueprint,
  boards,
  onClose,
  onBuilt,
}: DesignFileImportModalProps): React.JSX.Element | null {
  const [step, setStep] = useState<"input" | "preview">("input");
  const [filename, setFilename] = useState("product_design.md");
  const [rawText, setRawText] = useState("");
  const [buildEnclosures, setBuildEnclosures] = useState(true);
  const [generateFirmware, setGenerateFirmware] = useState(true);
  const [enrichWeb, setEnrichWeb] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [blueprint, setBlueprint] = useState<DesignBlueprint | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    if (initialBlueprint) {
      setBlueprint(initialBlueprint);
      setStep("preview");
    } else {
      setBlueprint(null);
      setStep("input");
    }
  }, [open, initialBlueprint]);

  if (!open) return null;

  const handleFilePick = async (file: File) => {
    setBusy(`Parsing ${file.name}...`);
    setError(null);
    setFilename(file.name);
    try {
      const txt = await file.text();
      setRawText(txt.slice(0, 120000));
      const res = await parseDesignFile(file, { enrich_web: enrichWeb });
      setBlueprint(res.blueprint);
      setStep("preview");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed parsing design file.");
    } finally {
      setBusy(null);
    }
  };

  const handleParseText = async () => {
    if (!rawText.trim()) {
      setError("Paste a design spec or upload a .md / .txt / .csv / .json file first.");
      return;
    }
    setBusy("Parsing hardware units, dimensions & SKU economics...");
    setError(null);
    try {
      const res = await parseDesignText({
        filename,
        content: rawText,
        enrich_web: enrichWeb,
      });
      setBlueprint(res.blueprint);
      setStep("preview");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed parsing design specification.");
    } finally {
      setBusy(null);
    }
  };

  const handleBuildAll = async () => {
    if (!blueprint) return;
    setBusy("Creating linked units, ERC wiring, Snapmaker U1 enclosures & firmware...");
    setError(null);
    try {
      const res = await buildDesignBlueprint({
        blueprint,
        build_enclosures: buildEnclosures,
        generate_firmware: generateFirmware,
      });
      onBuilt(res.created_projects, res.accessories, res.summary);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed building design units.");
    } finally {
      setBusy(null);
    }
  };

  const updateUnitField = (
    idx: number,
    patch: Partial<DesignBlueprint["units"][number]>
  ) => {
    if (!blueprint) return;
    const nextUnits = blueprint.units.map((u, i) => (i === idx ? { ...u, ...patch } : u));
    setBlueprint({ ...blueprint, units: nextUnits });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-cyan-500/30 bg-slate-950 shadow-2xl">
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <Layers className="h-5 w-5 text-cyan-400" />
            <div>
              <h2 className="text-sm font-semibold text-white">
                Full Design File Importer &amp; Multi-Unit Auto-Assembler
              </h2>
              <p className="text-[11px] text-slate-400">
                Upload `.md`, `.txt`, `.csv`, or `.json` — or paste your complete multi-unit BOM, enclosures &amp; business plan
              </p>
            </div>
          </div>
          <Button variant="ghost" size="sm" onClick={onClose} className="cursor-pointer text-slate-400 hover:text-white">
            <X className="h-4 w-4" />
          </Button>
        </div>

        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-5">
          {error && (
            <div className="rounded-lg border border-red-500/40 bg-red-950/40 px-3 py-2 text-xs text-red-200">
              {error}
            </div>
          )}

          {step === "input" ? (
            <div className="space-y-4">
              <label className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-cyan-500/40 bg-slate-900/60 px-4 py-5 text-center transition hover:border-cyan-400 hover:bg-cyan-950/20">
                <Upload className="h-6 w-6 text-cyan-400" />
                <div className="text-xs font-medium text-white">
                  Drop or click to upload a full design file (.md, .txt, .csv, .json)
                </div>
                <div className="text-[11px] text-slate-400">
                  Supports multi-unit build lists, Markdown pipe tables, pasted sheets &amp; unit economics
                </div>
                <input
                  type="file"
                  accept=".md,.txt,.csv,.json,text/markdown,text/plain,text/csv,application/json"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) void handleFilePick(f);
                  }}
                />
              </label>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <label className="text-[11px] font-medium text-slate-300">
                    Or paste your full product design / build lists directly
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      setFilename("baggage_claims_pro_duo.md");
                      setRawText(SAMPLE_SNIPPET);
                    }}
                    className="text-[11px] font-medium text-cyan-400 hover:underline cursor-pointer"
                  >
                    Load Baggage Claims Pro Duo Example
                  </button>
                </div>
                <textarea
                  value={rawText}
                  onChange={(e) => setRawText(e.target.value)}
                  rows={10}
                  placeholder="Paste Build List: Unit A ..., Build List: Unit B ..., Business Plan SKU table, or hardware concept notes..."
                  className="w-full rounded-xl border border-white/15 bg-slate-900 p-3 font-mono text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-1 gap-2 rounded-xl border border-white/10 bg-slate-900/50 p-3 text-xs text-slate-300 sm:grid-cols-3">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={buildEnclosures}
                    onChange={(e) => setBuildEnclosures(e.target.checked)}
                    className="accent-cyan-500"
                  />
                  <span>Auto-build Snapmaker U1 3D Cases</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={generateFirmware}
                    onChange={(e) => setGenerateFirmware(e.target.checked)}
                    className="accent-cyan-500"
                  />
                  <span>Generate Starter Firmware (.ino)</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={enrichWeb}
                    onChange={(e) => setEnrichWeb(e.target.checked)}
                    className="accent-cyan-500"
                  />
                  <span>Research Unknown Parts via Web</span>
                </label>
              </div>
            </div>
          ) : (
            blueprint && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-cyan-500/30 bg-cyan-950/20 p-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-cyan-400" />
                      <span className="text-sm font-semibold text-white">{blueprint.family_name}</span>
                      <Badge variant="sky" className="text-[10px]">
                        {blueprint.units.length} Unit(s)
                      </Badge>
                    </div>
                    {blueprint.inter_device_link && (
                      <p className="mt-1 text-[11px] text-cyan-200">{blueprint.inter_device_link}</p>
                    )}
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setStep("input")}
                    className="h-7 text-[11px] cursor-pointer"
                  >
                    Edit Source Spec
                  </Button>
                </div>

                {blueprint.units.map((u, uIdx) => (
                  <div
                    key={`${u.unit_label}_${uIdx}`}
                    className="space-y-2.5 rounded-xl border border-white/10 bg-slate-900/70 p-3.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex min-w-0 flex-1 items-center gap-2">
                        <Badge variant="neutral" className="shrink-0 text-[10px]">
                          {u.unit_label}
                        </Badge>
                        <Input
                          value={u.name}
                          onChange={(e) => updateUnitField(uIdx, { name: e.target.value })}
                          className="h-7 bg-slate-950 text-xs font-semibold"
                        />
                      </div>
                      <div className="flex items-center gap-2">
                        <Cpu className="h-3.5 w-3.5 text-amber-400" />
                        <select
                          aria-label={`Board for ${u.unit_label}`}
                          value={u.board_id}
                          onChange={(e) => updateUnitField(uIdx, { board_id: e.target.value as BoardId })}
                          className="h-7 rounded border border-white/15 bg-slate-950 px-2 text-[11px] text-slate-100"
                        >
                          {boards.map((b) => (
                            <option key={b.id} value={b.id}>
                              {b.name}
                            </option>
                          ))}
                        </select>
                        <Badge variant="sky" className="text-[10px]">
                          ~${u.est_prototype_cost_usd.toFixed(2)}
                        </Badge>
                      </div>
                    </div>

                    <div className="overflow-x-auto rounded-lg border border-white/10">
                      <table className="w-full text-left text-[11px]">
                        <thead className="bg-slate-950/90 text-[10px] uppercase text-slate-400">
                          <tr>
                            <th className="px-2.5 py-1.5">Part / Role</th>
                            <th className="px-2.5 py-1.5">Dimensions (mm)</th>
                            <th className="px-2.5 py-1.5">Bus / Pin</th>
                            <th className="px-2.5 py-1.5">Est. Price</th>
                            <th className="px-2.5 py-1.5">Source</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-white/5 text-slate-200">
                          {u.parts.map((p, pIdx) => (
                            <tr key={`${p.key}_${pIdx}`}>
                              <td className="px-2.5 py-1.5 font-medium">
                                {p.name}
                                {p.spec && (
                                  <div className="text-[10px] font-normal text-slate-400">{p.spec}</div>
                                )}
                              </td>
                              <td className="px-2.5 py-1.5 font-mono text-[10px] text-cyan-300">
                                {p.dimensions_mm.join("×")} mm
                              </td>
                              <td className="px-2.5 py-1.5 font-mono text-[10px]">
                                {p.protocol} ({p.default_pin || "D0"}
                                {p.secondary_pin ? `/${p.secondary_pin}` : ""})
                              </td>
                              <td className="px-2.5 py-1.5 font-mono text-[10px]">
                                ${Number(p.unit_cost_usd || 0).toFixed(2)}
                              </td>
                              <td className="px-2.5 py-1.5 text-[10px] text-slate-400">
                                {p.vendor || "Catalog"}
                                {p.vendor_url && (
                                  <a
                                    href={p.vendor_url}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="ml-1 inline-flex items-center text-cyan-400 hover:underline"
                                  >
                                    <ExternalLink className="h-2.5 w-2.5" />
                                  </a>
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>

                    {u.enclosure_features && u.enclosure_features.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5 pt-0.5 text-[10px]">
                        <Box className="h-3 w-3 text-emerald-400" />
                        <span className="text-slate-400">Snapmaker U1 Case Features:</span>
                        {u.enclosure_features.map((feat) => (
                          <Badge key={feat} variant="neutral" className="text-[9px]">
                            {feat}
                          </Badge>
                        ))}
                      </div>
                    )}
                  </div>
                ))}

                {blueprint.economics && blueprint.economics.length > 0 && (
                  <div className="space-y-1.5 rounded-xl border border-emerald-500/30 bg-emerald-950/15 p-3">
                    <div className="text-xs font-semibold text-emerald-300">
                      Parsed Unit Economics &amp; SKU Ladder ({blueprint.economics.length} SKUs)
                    </div>
                    <div className="grid grid-cols-1 gap-1.5 text-[11px] sm:grid-cols-3">
                      {blueprint.economics.map((row, idx) => (
                        <div key={`${row.sku}_${idx}`} className="rounded-lg border border-white/10 bg-slate-950/70 p-2">
                          <div className="font-semibold text-white">{row.sku}</div>
                          <div className="font-mono text-[10px] text-emerald-300">
                            Retail {row.target_retail} · COGS {row.est_cogs} · {row.gross_margin}
                          </div>
                          <div className="text-[10px] text-slate-400">{row.strategic_role}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )
          )}
        </div>

        <div className="flex items-center justify-between border-t border-white/10 px-5 py-3">
          <div className="flex items-center gap-2 text-[11px] text-slate-400">
            {busy ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin text-cyan-400" />
                <span className="text-cyan-200">{busy}</span>
              </>
            ) : (
              <>
                <FileCode2 className="h-3.5 w-3.5 text-slate-500" />
                <span>ERC wiring, 1:1 mm 3D cases &amp; Arduino firmware generated automatically</span>
              </>
            )}
          </div>
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" onClick={onClose} className="cursor-pointer">
              Cancel
            </Button>
            {step === "input" ? (
              <Button
                size="sm"
                disabled={Boolean(busy) || !rawText.trim()}
                onClick={() => void handleParseText()}
                className="bg-cyan-600 text-white hover:bg-cyan-500 cursor-pointer"
              >
                Parse Design Spec
              </Button>
            ) : (
              <Button
                size="sm"
                disabled={Boolean(busy) || !blueprint}
                onClick={() => void handleBuildAll()}
                className="gap-1.5 bg-emerald-600 text-white hover:bg-emerald-500 cursor-pointer"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Build {blueprint?.units.length || 1} Unit(s) on Canvas
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
