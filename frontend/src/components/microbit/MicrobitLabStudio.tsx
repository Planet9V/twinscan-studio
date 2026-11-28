"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bot,
  Cable,
  CheckCircle2,
  Code2,
  Cpu,
  GripVertical,
  HelpCircle,
  Loader2,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
  Play,
  Plus,
  Redo2,
  RefreshCw,
  Save,
  Scissors,
  Send,
  Sparkles,
  Trash2,
  Undo2,
  Volume2,
  VolumeX,
  Wand2,
  Zap,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Microbit3DCanvas,
  type Microbit3DHandle,
  type RenderMaterialMode,
} from "@/components/microbit/Microbit3DCanvas";
import { ComponentToolbar } from "@/components/microbit/ComponentToolbar";
import { ElectronicSchematicView } from "@/components/microbit/ElectronicSchematicView";
import { CadStudioPanel } from "@/components/microbit/CadStudioPanel";
import { VirtualSensorWorkbench } from "@/components/microbit/VirtualSensorWorkbench";
import {
  addPhotoCadFeature,
  autoClearCadCollisions,
  autoFitProjectEnclosure,
  chatWithMicrobitCopilot,
  createCustomComponent,
  createMicrobitProject,
  createPhoto3DShape,
  deleteCustomComponent,
  deployMicrobitCode,
  evaluateProjectCad,
  exportProjectCadFile,
  exportProjectEnclosureStl,
  exportPrototypePackZip,
  generateMicrobitCode,
  generateProHardwareCase,
  getCadCollisions,
  getCadMaterialsCatalog,
  getCadPreviewGlbUrl,
  getMicrobitCatalog,
  getMicrobitHardwareStatus,
  getPrototypeSummary,
  importCadMeshFile,
  listMicrobitProjects,
  readMicrobitSensors,
  runMicrobitSelfTest,
  updateMicrobitProject,
  type BoardId,
  type CadBooleanOp,
  type CadCollisionReport,
  type CadDfmReport,
  type CadDocument,
  type Custom3DShape,
  type CustomShapeKind,
  type EnclosureConfig,
  type MicrobitAccessorySpec,
  type MicrobitAttachment,
  type MicrobitCatalog,
  type MicrobitHardwareStatus,
  type MicrobitLiveSensors,
  type MicrobitProject,
  type MicrobitTrigger,
  type PrintMaterialSpec,
  type PrinterProfileSpec,
  type PrototypeSummary,
  type StlExportStats,
} from "@/lib/microbitApi";
import { cn } from "@/lib/utils";

function playBrowserSoundEffect(effect: string): void {
  if (typeof window === "undefined" || !effect || effect === "none") return;
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    const now = ctx.currentTime;
    gain.gain.setValueAtTime(0.18, now);

    if (effect === "slide") {
      osc.type = "triangle";
      osc.frequency.setValueAtTime(340, now);
      osc.frequency.exponentialRampToValueAtTime(1180, now + 0.32);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.36);
      osc.start(now);
      osc.stop(now + 0.38);
    } else if (effect === "chime") {
      osc.type = "sine";
      osc.frequency.setValueAtTime(523.25, now);
      osc.frequency.setValueAtTime(659.25, now + 0.11);
      osc.frequency.setValueAtTime(783.99, now + 0.22);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.45);
      osc.start(now);
      osc.stop(now + 0.46);
    } else if (effect === "giggle") {
      osc.type = "sine";
      osc.frequency.setValueAtTime(620, now);
      osc.frequency.setValueAtTime(840, now + 0.08);
      osc.frequency.setValueAtTime(660, now + 0.16);
      osc.frequency.setValueAtTime(920, now + 0.24);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.38);
      osc.start(now);
      osc.stop(now + 0.4);
    } else if (effect === "spring") {
      osc.type = "sawtooth";
      osc.frequency.setValueAtTime(220, now);
      osc.frequency.linearRampToValueAtTime(740, now + 0.28);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.32);
      osc.start(now);
      osc.stop(now + 0.34);
    } else if (effect === "sad") {
      osc.type = "triangle";
      osc.frequency.setValueAtTime(440, now);
      osc.frequency.exponentialRampToValueAtTime(210, now + 0.35);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.4);
      osc.start(now);
      osc.stop(now + 0.42);
    }
  } catch {
    // AudioContext blocked until user gesture
  }
}

function speakBrowserText(text: string): void {
  if (typeof window === "undefined" || !text.trim() || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 1.05;
    u.pitch = 1.25;
    window.speechSynthesis.speak(u);
  } catch {
    // ignore speech synth errors
  }
}

const QUICK_PROMPTS = [
  "On lift say 'Weeee!' with a surprised face and slide sound",
  "On left button play a chime and sweep the servo to 180 degrees",
  "Build a 2.4mm snap-fit 3D-printable enclosure around my parts with vents",
  "Add Hiwonder ultrasonic and a 40x20x12mm L-bracket mount",
];

export function MicrobitLabStudio(): React.JSX.Element {
  const canvasRef = useRef<Microbit3DHandle | null>(null);

  const [catalog, setCatalog] = useState<MicrobitCatalog | null>(null);
  const [projects, setProjects] = useState<MicrobitProject[]>([]);
  const [project, setProject] = useState<MicrobitProject | null>(null);
  const [hwStatus, setHwStatus] = useState<MicrobitHardwareStatus | null>(null);
  const [selectedPinId, setSelectedPinId] = useState<string>("P0");
  const [codeDraft, setCodeDraft] = useState<string>("");

  // Virtual 3D Twin Simulator live state
  const [simLedIcon, setSimLedIcon] = useState<string>("HAPPY");
  const [simServoAngle, setSimServoAngle] = useState<number>(90);
  const [simNeopixelHex, setSimNeopixelHex] = useState<string>("#22d3ee");
  const [simAudioOn, setSimAudioOn] = useState<boolean>(true);
  const [simLastEvent, setSimLastEvent] = useState<string>(
    "Click Button A, Button B, Gold Logo on the 3D board, or any trigger below!"
  );

  // Right panel mode: AI Co-Pilot Chat vs MicroPython Code
  const [rightTab, setRightTab] = useState<"chat" | "code">("chat");
  const [chatInput, setChatInput] = useState<string>("");
  const [chatBusy, setChatBusy] = useState<boolean>(false);

  const [liveSensors, setLiveSensors] = useState<MicrobitLiveSensors | null>(null);
  const [liveTilt, setLiveTilt] = useState(false);

  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [consoleLog, setConsoleLog] = useState<string>(
    "Ready. Chat with the AI Co-Pilot, test in the 3D Twin, then Deploy & Run on your real micro:bit!"
  );

  const [newProjOpen, setNewProjOpen] = useState(false);
  const [newProjName, setNewProjName] = useState("Smart Desk Prototype");
  const [dragOverCanvas, setDragOverCanvas] = useState(false);
  const [infoAccId, setInfoAccId] = useState<string | null>(null);

  // 4-View Full-Bleed CAD & Print Plate Studio State
  const [viewMode, setViewMode] = useState<"physical" | "schematic" | "structure" | "plate">("physical");
  const [renderMode, setRenderMode] = useState<RenderMaterialMode>("solid");
  const [snapMm, setSnapMm] = useState<number>(2.54);
  const [sectionAxis, setSectionAxis] = useState<"none" | "x" | "y" | "z">("none");
  const [sectionPosMm, setSectionPosMm] = useState<number>(18);
  const [showOverhangHeatmap, setShowOverhangHeatmap] = useState<boolean>(false);
  const [leftOpen, setLeftOpen] = useState<boolean>(true);
  const [rightOpen, setRightOpen] = useState<boolean>(true);
  const [undoStack, setUndoStack] = useState<Array<{ attachments: MicrobitAttachment[]; cad_document?: CadDocument }>>([]);
  const [redoStack, setRedoStack] = useState<Array<{ attachments: MicrobitAttachment[]; cad_document?: CadDocument }>>([]);
  const [selectedAttachmentId, setSelectedAttachmentId] = useState<string | null>(null);
  const [showWires, setShowWires] = useState<boolean>(true);
  const [stlStats, setStlStats] = useState<StlExportStats | null>(null);

  // Pro CSG Boolean CAD Studio State
  const [cadMaterials, setCadMaterials] = useState<PrintMaterialSpec[]>([]);
  const [cadPrinters, setCadPrinters] = useState<PrinterProfileSpec[]>([]);
  const [cadDfm, setCadDfm] = useState<CadDfmReport | null>(null);
  const [prototypeSummary, setPrototypeSummary] = useState<PrototypeSummary | null>(null);
  const [collisionReport, setCollisionReport] = useState<CadCollisionReport | null>(null);
  const [selectedCadFeatureId, setSelectedCadFeatureId] = useState<string | null>(null);
  const [cadRev, setCadRev] = useState<number>(1);
  const cadDebounceRef = useRef<number | null>(null);

  const hydrate = useCallback(async (selectId?: string) => {
    try {
      const [cat, projRes, hw, cadCat] = await Promise.all([
        getMicrobitCatalog(),
        listMicrobitProjects(),
        getMicrobitHardwareStatus(),
        getCadMaterialsCatalog().catch(() => ({ ok: true, materials: [], printers: [] })),
      ]);
      setCatalog(cat);
      setProjects(projRes.projects || []);
      setHwStatus(hw);
      setCadMaterials(cadCat.materials || []);
      setCadPrinters(cadCat.printers || []);
      const chosen =
        (selectId ? projRes.projects.find((p) => p.id === selectId) : null) ||
        projRes.projects[0] ||
        null;
      if (chosen) {
        setProject(chosen);
        setCodeDraft(chosen.code);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to initialize micro:bit Lab.");
    }
  }, []);

  useEffect(() => {
    void hydrate();
  }, [hydrate]);

  // Keep live Engineering BOM, Power Budget, Readiness Gates & Impact Alerts synced
  useEffect(() => {
    if (!project?.id) return;
    let active = true;
    void getPrototypeSummary(project.id)
      .then((res) => {
        if (!active) return;
        setPrototypeSummary(res);
        if (res.dfm) setCadDfm(res.dfm);
      })
      .catch(() => {
        // non-fatal
      });
    return () => {
      active = false;
    };
  }, [project?.id, project?.updated_at, cadRev]);

  useEffect(() => {
    if (!liveTilt) return;
    let active = true;
    const poll = async () => {
      try {
        const res = await readMicrobitSensors();
        if (active && res.ok) setLiveSensors(res.sensors);
      } catch {
        // ignore transient poll hiccup
      }
    };
    void poll();
    const timer = window.setInterval(() => void poll(), 1800);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [liveTilt]);

  // Execute a trigger live in the 3D Digital Twin Canvas!
  const handleVirtualTrigger = useCallback(
    (trigger: MicrobitTrigger) => {
      if (trigger === "lift" || trigger === "shake" || trigger === "tilt_left" || trigger === "tilt_right") {
        canvasRef.current?.playMotionPulse(trigger);
      }
      const rule = (project?.sim_rules || []).find((r) => r.trigger === trigger);
      if (!rule) {
        setSimLastEvent(`Triggered '${trigger}' (no rule set yet — ask the AI Co-Pilot to add one!)`);
        return;
      }
      if (rule.led_icon) setSimLedIcon(rule.led_icon);
      if (typeof rule.servo_angle === "number") setSimServoAngle(rule.servo_angle);
      if (rule.neopixel_hex) setSimNeopixelHex(rule.neopixel_hex);
      if (simAudioOn) {
        if (rule.sound_effect && rule.sound_effect !== "none") {
          playBrowserSoundEffect(rule.sound_effect);
        }
        if (rule.speak_text) {
          speakBrowserText(rule.speak_text);
        }
      }
      const parts = [
        `[${trigger.toUpperCase()}]`,
        `LED: ${rule.led_icon}`,
        rule.speak_text ? `Say: "${rule.speak_text}"` : null,
        rule.sound_effect && rule.sound_effect !== "none" ? `Sound: ${rule.sound_effect}` : null,
        typeof rule.servo_angle === "number" ? `Servo: ${rule.servo_angle}°` : null,
        rule.neopixel_hex ? `NeoPixel: ${rule.neopixel_hex}` : null,
      ].filter(Boolean);
      setSimLastEvent(parts.join(" · "));
    },
    [project?.sim_rules, simAudioOn]
  );

  const handleMoveAttachment = useCallback(
    async (attId: string, positionMm: [number, number, number], rotationDeg: [number, number, number]) => {
      if (!project) return;
      const nextAtts = project.attachments.map((a) =>
        a.id === attId ? { ...a, position_mm: positionMm, rotation_deg: rotationDeg } : a
      );
      setProject({ ...project, attachments: nextAtts });
      try {
        const res = await updateMicrobitProject(project.id, { attachments: nextAtts });
        setProject(res.project);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to save part placement.");
      }
    },
    [project]
  );

  const handleUpdateEnclosure = useCallback(
    async (next: EnclosureConfig) => {
      if (!project) return;
      setProject({ ...project, enclosure_config: next });
      try {
        const res = await updateMicrobitProject(project.id, { enclosure_config: next });
        setProject(res.project);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to update enclosure.");
      }
    },
    [project]
  );

  const pushUndoSnapshot = useCallback((proj: MicrobitProject) => {
    setUndoStack((prev) => [
      ...prev.slice(-39),
      {
        attachments: JSON.parse(JSON.stringify(proj.attachments || [])),
        cad_document: proj.cad_document ? JSON.parse(JSON.stringify(proj.cad_document)) : undefined,
      },
    ]);
    setRedoStack([]);
  }, []);

  const handleUndo = useCallback(async () => {
    if (!project || undoStack.length === 0) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((s) => s.slice(0, -1));
    setRedoStack((r) => [
      ...r,
      {
        attachments: JSON.parse(JSON.stringify(project.attachments || [])),
        cad_document: project.cad_document ? JSON.parse(JSON.stringify(project.cad_document)) : undefined,
      },
    ]);
    const res = await updateMicrobitProject(project.id, {
      attachments: prev.attachments,
      cad_document: prev.cad_document,
    });
    setProject(res.project);
    setCadRev((v) => v + 1);
    setNotice("Undid last design change.");
  }, [project, undoStack]);

  const handleRedo = useCallback(async () => {
    if (!project || redoStack.length === 0) return;
    const next = redoStack[redoStack.length - 1];
    setRedoStack((r) => r.slice(0, -1));
    setUndoStack((u) => [
      ...u,
      {
        attachments: JSON.parse(JSON.stringify(project.attachments || [])),
        cad_document: project.cad_document ? JSON.parse(JSON.stringify(project.cad_document)) : undefined,
      },
    ]);
    const res = await updateMicrobitProject(project.id, {
      attachments: next.attachments,
      cad_document: next.cad_document,
    });
    setProject(res.project);
    setCadRev((v) => v + 1);
    setNotice("Redid design change.");
  }, [project, redoStack]);

  // Keyboard shortcuts: Cmd/Ctrl+Z (Undo), Cmd/Ctrl+Shift+Z (Redo)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") {
        const tag = (e.target as HTMLElement | null)?.tagName?.toLowerCase();
        if (tag === "input" || tag === "textarea") return;
        e.preventDefault();
        if (e.shiftKey) void handleRedo();
        else void handleUndo();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [handleUndo, handleRedo]);

  const handleAddPhotoCadFeature = useCallback(
    async (payload: {
      name: string;
      image_b64: string;
      operation: CadBooleanOp;
      width_mm: number;
      length_mm: number;
      height_mm: number;
      invert: boolean;
    }) => {
      if (!project) return;
      pushUndoSnapshot(project);
      setBusy("photo");
      setError(null);
      try {
        const res = await addPhotoCadFeature(project.id, payload);
        setProject(res.project);
        setSelectedCadFeatureId(res.feature.id);
        setCadRev((v) => v + 1);
        setViewMode("structure");
        setNotice(`Added Photo → 3D ${payload.operation.toUpperCase()} feature: ${res.feature.name}`);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Photo-to-3D feature failed.");
      } finally {
        setBusy(null);
      }
    },
    [project, pushUndoSnapshot]
  );

  const handleUpdateCadDoc = useCallback(
    (nextDoc: CadDocument) => {
      if (!project) return;
      pushUndoSnapshot(project);
      setProject({ ...project, cad_document: nextDoc });
      if (cadDebounceRef.current) window.clearTimeout(cadDebounceRef.current);
      const pid = project.id;
      cadDebounceRef.current = window.setTimeout(() => {
        void updateMicrobitProject(pid, { cad_document: nextDoc })
          .then(async (res) => {
            setProject(res.project);
            setCadRev((r) => r + 1);
            const ev = await evaluateProjectCad(pid);
            setCadDfm(ev.dfm);
          })
          .catch((err) => {
            setError(err instanceof Error ? err.message : "Failed updating CAD document.");
          });
      }, 250);
    },
    [project]
  );

  const handleBuildProCase = useCallback(async () => {
    if (!project) return;
    setBusy("procase");
    setError(null);
    try {
      const res = await generateProHardwareCase(project.id);
      setProject(res.project);
      setCadDfm(res.dfm);
      setCadRev((r) => r + 1);
      setViewMode("structure");
      setRenderMode("translucent");
      setNotice(
        `Built Pro CSG Hardware Case (${res.project.cad_document?.features.length || 0} boolean features, ${res.dfm.mass_g}g, $${res.dfm.estimated_cost_usd.toFixed(2)}).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Pro Case generation failed.");
    } finally {
      setBusy(null);
    }
  }, [project]);

  const handleImportCadMesh = useCallback(
    async (file: File, op: CadBooleanOp) => {
      if (!project) return;
      setBusy("import");
      setError(null);
      try {
        const res = await importCadMeshFile(project.id, file, op);
        setProject(res.project);
        setSelectedCadFeatureId(res.feature.id);
        setCadRev((r) => r + 1);
        const ev = await evaluateProjectCad(project.id);
        setCadDfm(ev.dfm);
        setViewMode("structure");
        setNotice(`Imported ${file.name} into CSG Feature Tree (${op.toUpperCase()}).`);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Mesh import failed.");
      } finally {
        setBusy(null);
      }
    },
    [project]
  );

  const handleExportCad = useCallback(
    async (fmt: "3mf" | "stl" | "glb") => {
      if (!project) return;
      setBusy("stl");
      setError(null);
      try {
        const { blob, filename } = await exportProjectCadFile(project.id, fmt);
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        a.click();
        URL.revokeObjectURL(url);
        setNotice(`Exported watertight ${fmt.toUpperCase()}: ${filename}`);
      } catch (err) {
        setError(err instanceof Error ? err.message : `Export ${fmt.toUpperCase()} failed.`);
      } finally {
        setBusy(null);
      }
    },
    [project]
  );

  const handleExportPrototypeZip = useCallback(async () => {
    if (!project) return;
    setBusy("zip");
    setError(null);
    try {
      const { blob, filename } = await exportPrototypePackZip(project.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      setNotice(`Downloaded Complete Maker Prototype Pack: ${filename}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Prototype Pack ZIP export failed.");
    } finally {
      setBusy(null);
    }
  }, [project]);

  const handleCheckCollisions = useCallback(async () => {
    if (!project) return;
    setBusy("collisions");
    setError(null);
    try {
      const rep = await getCadCollisions(project.id);
      setCollisionReport(rep);
      setNotice(
        rep.ok
          ? `0 collisions detected across ${rep.clear_count} electronic parts!`
          : `Detected ${rep.collision_count} collision(s) (${rep.total_overlap_mm3} mm³) — click 1-Click Auto-Clear!`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Collision check failed.");
    } finally {
      setBusy(null);
    }
  }, [project]);

  const handleAutoClearCollisions = useCallback(async () => {
    if (!project) return;
    setBusy("auto_clear");
    setError(null);
    try {
      const res = await autoClearCadCollisions(project.id);
      setProject(res.project);
      setCadDfm(res.dfm);
      setCollisionReport(res.after);
      setCadRev((r) => r + 1);
      setNotice(
        res.added_cuts.length > 0
          ? `Auto-Cleared ${res.added_cuts.length} colliding part(s) with material-tolerance clearance pockets!`
          : "All electronic parts already clear the enclosure."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Auto-clear failed.");
    } finally {
      setBusy(null);
    }
  }, [project]);

  const handleMoveCadFeature = useCallback(
    (featureId: string, posMm: [number, number, number]) => {
      if (!project?.cad_document) return;
      const nextDoc: CadDocument = {
        ...project.cad_document,
        features: project.cad_document.features.map((f) =>
          f.id === featureId ? { ...f, position_mm: posMm } : f
        ),
      };
      void handleUpdateCadDoc(nextDoc);
    },
    [project, handleUpdateCadDoc]
  );

  const handleCreateCustomPart = useCallback(
    async (payload: {
      name: string;
      category: string;
      dimensions_mm: [number, number, number];
      voltage_v: number;
      current_ma: number;
      unit_cost_usd: number;
      protocol: string;
      color_hex: string;
    }) => {
      setError(null);
      try {
        const res = await createCustomComponent(payload);
        setCatalog((prev) => (prev ? { ...prev, accessories: res.accessories } : prev));
        setNotice(`Created custom component '${res.component.name}' (${res.component.dimensions_mm?.join("×")} mm)!`);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed creating custom part.");
      }
    },
    []
  );

  const handleDeleteCustomPart = useCallback(async (partId: string) => {
    setError(null);
    try {
      const res = await deleteCustomComponent(partId);
      setCatalog((prev) => (prev ? { ...prev, accessories: res.accessories } : prev));
      setNotice("Deleted custom component from library.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed deleting custom part.");
    }
  }, []);

  const handleAutoFitEnclosure = useCallback(async () => {
    if (!project) return;
    setBusy("autofit");
    setError(null);
    try {
      const res = await autoFitProjectEnclosure(project.id);
      setProject(res.project);
      setViewMode("structure");
      setRenderMode("translucent");
      setNotice(
        `Auto-fitted enclosure (${res.enclosure_config.width_mm}×${res.enclosure_config.length_mm}×${res.enclosure_config.height_mm} mm) around your physical layout.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Auto-fit failed.");
    } finally {
      setBusy(null);
    }
  }, [project]);

  const handleExportStl = useCallback(async () => {
    if (!project) return;
    setBusy("stl");
    setError(null);
    try {
      const { blob, filename, stats } = await exportProjectEnclosureStl(project.id);
      if (stats) setStlStats(stats);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      setNotice(`Exported 3D-printer STL: ${filename}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "STL export failed.");
    } finally {
      setBusy(null);
    }
  }, [project]);

  const handleAddCustomShape = useCallback(
    async (kind: CustomShapeKind, sizeMm: [number, number, number], label: string) => {
      if (!project) return;
      const nextShape: Custom3DShape = {
        id: `shp_${Math.random().toString(36).slice(2, 8)}`,
        name: label,
        kind,
        size_mm: sizeMm,
        position_mm: [0, 36, 0],
        rotation_deg: [0, 0, 0],
        color_hex: "#f97316",
      };
      const nextShapes = [...(project.custom_shapes || []), nextShape];
      setProject({ ...project, custom_shapes: nextShapes });
      try {
        const res = await updateMicrobitProject(project.id, { custom_shapes: nextShapes });
        setProject(res.project);
        setNotice(`Added 3D shape: ${label} (${sizeMm.join("×")} mm)`);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to add 3D shape.");
      }
    },
    [project]
  );

  const handleRemoveCustomShape = useCallback(
    async (shapeId: string) => {
      if (!project) return;
      const nextShapes = (project.custom_shapes || []).filter((s) => s.id !== shapeId);
      setProject({ ...project, custom_shapes: nextShapes });
      try {
        const res = await updateMicrobitProject(project.id, { custom_shapes: nextShapes });
        setProject(res.project);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to remove 3D shape.");
      }
    },
    [project]
  );

  const handleCreatePhotoShape = useCallback(
    async (payload: {
      name: string;
      image_b64: string;
      width_mm: number;
      length_mm: number;
      height_mm: number;
      invert: boolean;
    }) => {
      if (!project) return;
      setBusy("photo");
      setError(null);
      try {
        const res = await createPhoto3DShape(project.id, payload);
        setProject(res.project);
        setViewMode("structure");
        setNotice(`Generated 3D-printable photo shape: ${res.shape.name}`);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Photo-to-3D shape failed.");
      } finally {
        setBusy(null);
      }
    },
    [project]
  );

  const handleSendChat = async (textOverride?: string) => {
    const msg = (textOverride ?? chatInput).trim();
    if (!msg || !project || chatBusy) return;
    setChatInput("");
    setChatBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await chatWithMicrobitCopilot(project.id, msg, {
        view_mode: viewMode,
        render_mode: renderMode,
        selected_attachment_id: selectedAttachmentId,
      });
      setProject(res.project);
      setCodeDraft(res.project.code);
      setNotice(
        msg.startsWith("/")
          ? `CLI executed: ${msg}`
          : "AI Co-Pilot updated your 3D Twin, schematic wiring, CAD & code!"
      );
      if (res.client_action === "export_stl") {
        void handleExportStl();
      } else if (res.client_action === "deploy") {
        void handleDeploy();
      } else if (res.client_action === "refresh_cad") {
        setCadRev((r) => r + 1);
        void evaluateProjectCad(project.id).then((ev) => setCadDfm(ev.dfm)).catch(() => {});
        void getPrototypeSummary(project.id).then((ps) => setPrototypeSummary(ps)).catch(() => {});
      } else if (res.client_action === "download_pack") {
        void handleExportPrototypeZip();
      }
      // Auto-preview the newest rule in 3D if present
      const latestRule = res.project.sim_rules?.[res.project.sim_rules.length - 1];
      if (latestRule?.led_icon) setSimLedIcon(latestRule.led_icon);
      if (typeof latestRule?.servo_angle === "number") setSimServoAngle(latestRule.servo_angle);
      if (latestRule?.neopixel_hex) setSimNeopixelHex(latestRule.neopixel_hex);
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI Co-Pilot chat failed.");
    } finally {
      setChatBusy(false);
    }
  };

  const handleAttachAccessory = async (acc: MicrobitAccessorySpec) => {
    if (!project) return;
    const activeBoardId: BoardId = project.board_id || "microbit_v2";
    const boardDef = acc.default_pins_by_board?.[activeBoardId];
    const used = new Set(project.wiring.used_pins);
    const freePin =
      boardDef?.pin || acc.allowed_signal_pins.find((p) => !used.has(p)) || acc.default_pin;
    const secPin = boardDef?.secondary_pin !== undefined ? boardDef.secondary_pin : acc.secondary_pin;
    const next: MicrobitAttachment[] = [
      ...project.attachments,
      {
        id: `att_${Date.now().toString(36)}`,
        accessory_id: acc.id,
        label: acc.name,
        pin: freePin,
        secondary_pin: secPin,
      },
    ];
    try {
      const res = await updateMicrobitProject(project.id, { attachments: next });
      setProject(res.project);
      setSelectedPinId(freePin);
      setNotice(`Attached ${acc.name} on ${freePin} — check 3D jumper wires & safety notes!`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed attaching part.");
    }
  };

  const handleSwitchBoard = async (nextBoard: BoardId) => {
    if (!project || project.board_id === nextBoard) return;
    try {
      const res = await updateMicrobitProject(project.id, { board_id: nextBoard });
      setProject(res.project);
      const firstPin = catalog?.boards?.[nextBoard]?.pins?.[0]?.id || "P0";
      setSelectedPinId(firstPin);
      setNotice(`Switched 3D Prototyping Board to ${catalog?.boards?.[nextBoard]?.name || nextBoard}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed switching board.");
    }
  };

  const handleChangePin = async (attId: string, newPin: string) => {
    if (!project) return;
    const next = project.attachments.map((a) => (a.id === attId ? { ...a, pin: newPin } : a));
    const res = await updateMicrobitProject(project.id, { attachments: next });
    setProject(res.project);
    setSelectedPinId(newPin);
  };

  const handleRemoveAttachment = async (attId: string) => {
    if (!project) return;
    const next = project.attachments.filter((a) => a.id !== attId);
    const res = await updateMicrobitProject(project.id, { attachments: next });
    setProject(res.project);
  };

  const handleGenerateCode = async () => {
    if (!project) return;
    setBusy("Generating MicroPython for attached parts...");
    setError(null);
    try {
      const res = await generateMicrobitCode(project.id);
      setProject(res.project);
      setCodeDraft(res.code);
      setNotice("Generated MicroPython tailored to your attached 3D accessories!");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Code generation failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleDeploy = async () => {
    if (!project) return;
    setBusy("Deploying main.py to live micro:bit v2.2 via Pi 5 (/dev/ttyACM0)...");
    setError(null);
    setNotice(null);
    try {
      await updateMicrobitProject(project.id, { code: codeDraft });
      const res = await deployMicrobitCode(codeDraft);
      setConsoleLog(
        `[DEPLOY OK on ${res.host_name || "Pi 5"}]\n${res.upload || ""}\n${res.boot || ""}`.trim()
      );
      setNotice("Deployed & running live on your real BBC micro:bit v2.2!");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Deploy failed.";
      setError(msg);
      setConsoleLog(`[DEPLOY ERROR] ${msg}`);
    } finally {
      setBusy(null);
    }
  };

  const handleSelfTest = async () => {
    setBusy("Running live hardware self-test (LED + chime + sensors)...");
    setError(null);
    try {
      const res = await runMicrobitSelfTest();
      setLiveSensors(res.sensors);
      setConsoleLog(
        `[SELF-TEST PASSED]\nAccel: (${res.sensors.ax}, ${res.sensors.ay}, ${res.sensors.az}) mg\nTemp: ${res.sensors.temp_c}°C (${Math.round((res.sensors.temp_c * 9) / 5 + 32)}°F)\nLight: ${res.sensors.light}/255 | Sound: ${res.sensors.sound}/255`
      );
      setNotice("Hardware self-test passed!");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Self-test failed.");
    } finally {
      setBusy(null);
    }
  };

  if (!catalog || !project) {
    return (
      <div className="flex h-96 items-center justify-center text-sm text-slate-300">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-cyan-400" />
        Loading micro:bit v2.2 AI Prototyping Lab...
      </div>
    );
  }

  const activeBoardId: BoardId = project.board_id || "microbit_v2";
  const activeBoardProfile = catalog.boards?.[activeBoardId] || catalog.board;
  const activePins = activeBoardProfile.pins || catalog.pins;
  const selectedPin = activePins.find((p) => p.id === selectedPinId) || activePins[0];

  return (
    <div className="space-y-4">
      {/* Top Project & Hardware Command Bar */}
      <Card className="border-white/10 bg-slate-950/90">
        <CardContent className="flex flex-wrap items-center justify-between gap-3 p-3.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <Cpu className="h-5 w-5 text-amber-400" />
            <div>
              <h1 className="text-sm font-semibold text-white">Universal 3D Hardware Lab &amp; AI Co-Pilot</h1>
              <p className="text-[11px] text-slate-400">
                {activeBoardProfile.name} · {activeBoardProfile.language}
              </p>
            </div>

            {/* Multi-Board Switcher */}
            <div className="flex items-center rounded-md border border-white/10 bg-slate-900 p-0.5">
              {(
                [
                  { id: "microbit_v2", label: "micro:bit v2.2" },
                  { id: "rpi5_16gb", label: "Raspberry Pi 5" },
                  { id: "puppypi_pro", label: "PuppyPi + LiDAR" },
                ] as Array<{ id: BoardId; label: string }>
              ).map((b) => (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => void handleSwitchBoard(b.id)}
                  className={cn(
                    "rounded px-2 py-1 text-[11px] font-medium transition-colors cursor-pointer",
                    activeBoardId === b.id
                      ? "bg-cyan-600 text-white"
                      : "text-slate-400 hover:text-slate-200"
                  )}
                >
                  {b.label}
                </button>
              ))}
            </div>

            <select
              aria-label="Select micro:bit project"
              value={project.id}
              onChange={(e) => {
                const found = projects.find((p) => p.id === e.target.value);
                if (found) {
                  setProject(found);
                  setCodeDraft(found.code);
                }
              }}
              className="h-8 rounded-md border border-white/15 bg-slate-900 px-2 text-xs font-medium text-slate-100"
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>

            <Button size="sm" variant="outline" onClick={() => setNewProjOpen(true)} className="h-8 gap-1 text-xs cursor-pointer">
              <Plus className="h-3.5 w-3.5" /> New
            </Button>

            <Badge variant={hwStatus?.connected ? "sky" : "neutral"} className="text-[10px]">
              {hwStatus?.connected
                ? `LIVE on ${hwStatus.host_name || "Pi 5"} (${hwStatus.serial_port})`
                : "USB Standby"}
            </Badge>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant={liveTilt ? "default" : "outline"}
              onClick={() => setLiveTilt((v) => !v)}
              className={cn("h-8 gap-1.5 text-xs cursor-pointer", liveTilt && "bg-cyan-600 text-white")}
            >
              <Activity className="h-3.5 w-3.5" />
              {liveTilt ? "Live Tilt: ON" : "Live Tilt"}
            </Button>

            <Button
              size="sm"
              variant="outline"
              disabled={Boolean(busy)}
              onClick={() => void handleSelfTest()}
              className="h-8 gap-1.5 text-xs cursor-pointer"
            >
              <Zap className="h-3.5 w-3.5 text-amber-400" />
              Self-Test
            </Button>

            <Button
              size="sm"
              disabled={Boolean(busy)}
              onClick={() => void handleDeploy()}
              className="h-8 gap-1.5 bg-emerald-600 text-xs text-white hover:bg-emerald-500 cursor-pointer"
            >
              {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
              Deploy to Real micro:bit
            </Button>
          </div>
        </CardContent>
      </Card>

      {(busy || error || notice) && (
        <div
          className={cn(
            "flex items-center gap-2 rounded-lg border px-3 py-2 text-xs",
            error
              ? "border-red-500/40 bg-red-950/50 text-red-200"
              : busy
                ? "border-cyan-500/40 bg-cyan-950/40 text-cyan-200"
                : "border-emerald-500/40 bg-emerald-950/40 text-emerald-200"
          )}
        >
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : !error ? <CheckCircle2 className="h-3.5 w-3.5" /> : null}
          <span>{busy || error || notice}</span>
        </div>
      )}

      {/* Full-Bleed Collapsible 3-Column Studio Workbench */}
      <div className="grid grid-cols-1 gap-3 xl:grid-cols-12">
        {/* LEFT: Collapsible Visual Hardware Toolbar */}
        {leftOpen && (
        <div className="space-y-3 xl:col-span-3">
          <Card className="border-white/10 bg-slate-950/90">
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center justify-between text-xs font-semibold text-cyan-300">
                <span className="flex items-center gap-1.5">
                  <Cable className="h-3.5 w-3.5 text-eigenia-orange" /> Visual Hardware Toolbar
                </span>
                <Badge variant="neutral">1:1 mm</Badge>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {project.wiring.conflicts.map((c, idx) => (
                <div key={`conf_${idx}`} className="flex items-start gap-1.5 rounded-md border border-red-500/40 bg-red-950/50 p-2 text-[11px] text-red-200">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-400" />
                  <span>{c}</span>
                </div>
              ))}
              {project.wiring.warnings.map((w, idx) => (
                <div key={`warn_${idx}`} className="flex items-start gap-1.5 rounded-md border border-amber-500/40 bg-amber-950/40 p-2 text-[11px] text-amber-200">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                  <span>{w}</span>
                </div>
              ))}

              <ComponentToolbar
                boardId={activeBoardId}
                accessories={catalog.accessories}
                attachments={project.attachments}
                pins={activePins}
                selectedAttachmentId={selectedAttachmentId}
                onAddAccessory={(acc) => void handleAttachAccessory(acc)}
                onSelectAttachment={(id) => setSelectedAttachmentId(id)}
                onRemoveAttachment={(id) => void handleRemoveAttachment(id)}
                onChangePin={(id, pin) => void handleChangePin(id, pin)}
                onShowInfo={(id) => setInfoAccId(id)}
                infoAccId={infoAccId}
                onCreateCustomPart={handleCreateCustomPart}
                onDeleteCustomPart={handleDeleteCustomPart}
              />
            </CardContent>
          </Card>
        </div>
        )}

        {/* CENTER: Full-Bleed 4-Mode Interactive CAD & Hardware Studio */}
        <div
          className={cn(
            "space-y-3",
            leftOpen && rightOpen
              ? "xl:col-span-5"
              : leftOpen || rightOpen
                ? "xl:col-span-9"
                : "xl:col-span-12"
          )}
        >
          <Card className="overflow-hidden border-white/10 bg-slate-950/90">
            <CardHeader className="space-y-2 border-b border-white/10 px-3.5 py-2.5">
              {/* Row 1: Dock Toggles + 4 Synchronized View Tabs + Undo/Redo + Camera Views */}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setLeftOpen((v) => !v)}
                    title={leftOpen ? "Collapse Left Parts Dock" : "Expand Left Parts Dock"}
                    className="h-6 px-1.5 text-slate-300 hover:text-white cursor-pointer"
                  >
                    {leftOpen ? <PanelLeftClose className="h-3.5 w-3.5" /> : <PanelLeftOpen className="h-3.5 w-3.5" />}
                  </Button>
                  <div className="flex flex-wrap items-center gap-1 rounded-md border border-white/10 bg-eigenia-obsidian p-0.5 font-mono text-[10px]">
                    {(
                      [
                        { id: "physical", label: "1. Physical 3D" },
                        { id: "schematic", label: "2. Schematic" },
                        { id: "structure", label: "3. CAD Solid" },
                        { id: "plate", label: "4. Print Plate" },
                      ] as const
                    ).map((tab) => (
                      <button
                        key={tab.id}
                        type="button"
                        onClick={() => setViewMode(tab.id)}
                        className={cn(
                          "rounded px-2 py-1 font-semibold transition cursor-pointer",
                          viewMode === tab.id
                            ? "bg-eigenia-orange text-black"
                            : "text-eigenia-muted hover:text-white"
                        )}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="flex items-center gap-1">
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={undoStack.length === 0}
                    onClick={() => void handleUndo()}
                    title="Undo (Cmd+Z)"
                    className="h-6 px-1.5 text-slate-300 hover:text-white disabled:opacity-30 cursor-pointer"
                  >
                    <Undo2 className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={redoStack.length === 0}
                    onClick={() => void handleRedo()}
                    title="Redo (Cmd+Shift+Z)"
                    className="h-6 px-1.5 text-slate-300 hover:text-white disabled:opacity-30 cursor-pointer"
                  >
                    <Redo2 className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setSimAudioOn((v) => !v)}
                    title={simAudioOn ? "Mute virtual speaker" : "Unmute virtual speaker"}
                    className="h-6 px-2 text-cyan-300 cursor-pointer"
                  >
                    {simAudioOn ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5 text-slate-500" />}
                  </Button>
                  {viewMode !== "schematic" &&
                    (["front", "back", "iso", "top"] as const).map((v) => (
                      <Button
                        key={v}
                        size="sm"
                        variant="ghost"
                        onClick={() => canvasRef.current?.setView(v)}
                        className="h-6 px-1.5 text-[10px] uppercase text-slate-300 hover:text-white cursor-pointer"
                      >
                        {v}
                      </Button>
                    ))}
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setRightOpen((v) => !v)}
                    title={rightOpen ? "Collapse Right Co-Pilot Drawer" : "Expand Right Co-Pilot Drawer"}
                    className="h-6 px-1.5 text-slate-300 hover:text-white cursor-pointer"
                  >
                    {rightOpen ? <PanelRightClose className="h-3.5 w-3.5" /> : <PanelRightOpen className="h-3.5 w-3.5" />}
                  </Button>
                </div>
              </div>

              {/* Row 2: Render Style + Section-Cut Plane + Grid Snap */}
              {viewMode !== "schematic" && (
                <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[10px]">
                  <div className="flex flex-wrap items-center gap-1">
                    {(["solid", "translucent", "wireframe"] as const).map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => setRenderMode(m)}
                        className={cn(
                          "rounded border px-2 py-0.5 uppercase transition cursor-pointer",
                          renderMode === m
                            ? "border-eigenia-sky bg-eigenia-sky/20 text-eigenia-sky"
                            : "border-white/10 text-eigenia-muted hover:text-white"
                        )}
                      >
                        {m}
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => setShowWires((w) => !w)}
                      className={cn(
                        "rounded border px-2 py-0.5 uppercase transition cursor-pointer",
                        showWires
                          ? "border-emerald-500/50 bg-emerald-500/15 text-emerald-300"
                          : "border-white/10 text-eigenia-muted"
                      )}
                    >
                      Wires: {showWires ? "ON" : "OFF"}
                    </button>

                    {/* 3D Section-Cut Plane Selector */}
                    <span className="ml-1 flex items-center gap-1 text-eigenia-muted">
                      <Scissors className="h-3 w-3 text-eigenia-sky" /> Cut:
                    </span>
                    {(["none", "x", "y", "z"] as const).map((ax) => (
                      <button
                        key={ax}
                        type="button"
                        onClick={() => setSectionAxis(ax)}
                        className={cn(
                          "rounded border px-1.5 py-0.5 uppercase transition cursor-pointer",
                          sectionAxis === ax
                            ? "border-eigenia-sky bg-eigenia-sky/20 text-eigenia-sky"
                            : "border-white/10 text-eigenia-muted hover:text-white"
                        )}
                      >
                        {ax === "none" ? "Off" : ax}
                      </button>
                    ))}
                    {sectionAxis !== "none" && (
                      <input
                        type="range"
                        min={sectionAxis === "z" ? 2 : -60}
                        max={60}
                        step={1}
                        value={sectionPosMm}
                        onChange={(e) => setSectionPosMm(Number(e.target.value))}
                        className="w-20 accent-eigenia-sky"
                        title={`Section plane at ${sectionPosMm} mm`}
                      />
                    )}
                  </div>

                  <div className="flex items-center gap-1">
                    <span className="text-eigenia-muted">Grid Snap:</span>
                    {[
                      { v: 1, label: "1mm" },
                      { v: 2.54, label: "2.54mm" },
                      { v: 5, label: "5mm" },
                      { v: 0, label: "Free" },
                    ].map((s) => (
                      <button
                        key={s.label}
                        type="button"
                        onClick={() => setSnapMm(s.v)}
                        className={cn(
                          "rounded border px-1.5 py-0.5 transition",
                          snapMm === s.v
                            ? "border-eigenia-orange bg-eigenia-orange/20 text-eigenia-orange"
                            : "border-white/10 text-eigenia-muted hover:text-white"
                        )}
                      >
                        {s.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </CardHeader>
            <CardContent className="p-0">
              {viewMode === "schematic" ? (
                <ElectronicSchematicView
                  boardId={activeBoardId}
                  board={catalog.boards?.[activeBoardId] || catalog.board}
                  accessories={catalog.accessories}
                  attachments={project.attachments}
                  wiring={project.wiring}
                  selectedAttachmentId={selectedAttachmentId}
                  onSelectAttachment={(id) => setSelectedAttachmentId(id)}
                  onCommitConnection={(attId, pin, secPin) => {
                    const nextAtts = project.attachments.map((a) =>
                      a.id === attId ? { ...a, pin, secondary_pin: secPin ?? a.secondary_pin } : a
                    );
                    setProject({ ...project, attachments: nextAtts });
                    void updateMicrobitProject(project.id, { attachments: nextAtts }).then((r) =>
                      setProject(r.project)
                    );
                  }}
                />
              ) : (
                <div
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragOverCanvas(true);
                  }}
                  onDragLeave={() => setDragOverCanvas(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragOverCanvas(false);
                    const accId = e.dataTransfer.getData("text/plain");
                    const found = catalog.accessories.find((a) => a.id === accId);
                    if (found) void handleAttachAccessory(found);
                  }}
                  className={cn(
                    "relative h-[540px] w-full bg-[#050914] transition-all",
                    dragOverCanvas && "ring-2 ring-inset ring-cyan-400"
                  )}
                >
                  <Microbit3DCanvas
                    ref={canvasRef}
                    boardId={activeBoardId}
                    pins={activePins}
                    accessories={catalog.accessories}
                    attachments={project.attachments}
                    selectedPinId={selectedPinId}
                    selectedAttachmentId={selectedAttachmentId}
                    snapMm={snapMm}
                    renderMode={renderMode}
                    showWires={showWires}
                    showEnclosure={
                      viewMode === "structure" ||
                      viewMode === "plate" ||
                      Boolean(project.enclosure_config?.enabled) ||
                      (project.cad_document?.features?.length ?? 0) > 0
                    }
                    enclosureConfig={
                      (project.cad_document?.features?.length ?? 0) > 0 ? null : project.enclosure_config || null
                    }
                    customShapes={project.custom_shapes || []}
                    cadPreviewGlbUrl={
                      (project.cad_document?.features?.length ?? 0) > 0
                        ? getCadPreviewGlbUrl(project.id, cadRev, {
                            plate: viewMode === "plate",
                            overhang: showOverhangHeatmap,
                          })
                        : null
                    }
                    cadMaterial={
                      cadMaterials.find((m) => m.id === project.cad_document?.material_id) || null
                    }
                    selectedCadFeature={
                      project.cad_document?.features?.find((f) => f.id === selectedCadFeatureId) || null
                    }
                    sectionAxis={sectionAxis}
                    sectionPosMm={sectionPosMm}
                    printPlateMode={viewMode === "plate"}
                    printerBedMm={
                      cadPrinters.find((p) => p.id === project.cad_document?.printer_id)?.bed_mm || [256, 256, 256]
                    }
                    showOverhangHeatmap={showOverhangHeatmap}
                    collidingPartIds={collisionReport?.colliding_ids || []}
                    cadFeatures={project.cad_document?.features || []}
                    selectedCadFeatureId={selectedCadFeatureId}
                    liveSensors={liveSensors}
                    liveTiltEnabled={liveTilt}
                    ledIcon={simLedIcon}
                    simServoAngle={simServoAngle}
                    simNeopixelHex={simNeopixelHex}
                    onSelectPin={(pid) => setSelectedPinId(pid)}
                    onSelectAttachment={(id) => setSelectedAttachmentId(id)}
                    onMoveAttachment={(id, pos, rot) => void handleMoveAttachment(id, pos, rot)}
                    onSelectCadFeature={(id) => setSelectedCadFeatureId(id)}
                    onMoveCadFeature={(id, pos) => handleMoveCadFeature(id, pos)}
                    onVirtualTrigger={handleVirtualTrigger}
                  />
                  {selectedAttachmentId && (() => {
                    const selAtt = project.attachments.find((a) => a.id === selectedAttachmentId);
                    if (!selAtt) return null;
                    const p = selAtt.position_mm || [0, -34, 4];
                    const r = selAtt.rotation_deg || [0, 0, 0];
                    const nudge = (dx: number, dy: number, dz: number) =>
                      void handleMoveAttachment(
                        selAtt.id,
                        [
                          Math.round((p[0] + dx) * 10) / 10,
                          Math.round((p[1] + dy) * 10) / 10,
                          Math.max(0, Math.round((p[2] + dz) * 10) / 10),
                        ],
                        r
                      );
                    return (
                      <div className="absolute bottom-2 left-2 right-2 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-eigenia-sky/50 bg-slate-950/90 px-2.5 py-1.5 font-mono text-[10px] backdrop-blur">
                        <div className="flex items-center gap-2">
                          <Badge variant="sky">SELECTED</Badge>
                          <span className="font-bold text-white">{selAtt.label}</span>
                          <span className="text-eigenia-muted">
                            ({p[0]}, {p[1]}, {p[2]}) mm
                          </span>
                        </div>
                        <div className="flex flex-wrap items-center gap-1">
                          <button type="button" onClick={() => nudge(-5, 0, 0)} className="rounded border border-white/15 px-1.5 py-0.5 text-white hover:bg-white/10">X-</button>
                          <button type="button" onClick={() => nudge(5, 0, 0)} className="rounded border border-white/15 px-1.5 py-0.5 text-white hover:bg-white/10">X+</button>
                          <button type="button" onClick={() => nudge(0, -5, 0)} className="rounded border border-white/15 px-1.5 py-0.5 text-white hover:bg-white/10">Y-</button>
                          <button type="button" onClick={() => nudge(0, 5, 0)} className="rounded border border-white/15 px-1.5 py-0.5 text-white hover:bg-white/10">Y+</button>
                          <button type="button" onClick={() => nudge(0, 0, -5)} className="rounded border border-white/15 px-1.5 py-0.5 text-white hover:bg-white/10">Z-</button>
                          <button type="button" onClick={() => nudge(0, 0, 5)} className="rounded border border-white/15 px-1.5 py-0.5 text-white hover:bg-white/10">Z+</button>
                          <button
                            type="button"
                            onClick={() => void handleMoveAttachment(selAtt.id, [p[0], p[1], 0], r)}
                            title="Drop to workbench floor (Z=0)"
                            className="rounded border border-white/15 px-1.5 py-0.5 text-eigenia-muted hover:bg-white/10 hover:text-white"
                          >
                            Z=0
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              void handleMoveAttachment(selAtt.id, p as [number, number, number], [r[0], (r[1] + 90) % 360, r[2]])
                            }
                            className="rounded border border-eigenia-sky/50 px-1.5 py-0.5 text-eigenia-sky hover:bg-eigenia-sky/20"
                          >
                            Rot 90°
                          </button>
                          <button type="button" onClick={() => setSelectedAttachmentId(null)} className="rounded border border-eigenia-orange/50 px-1.5 py-0.5 text-eigenia-orange hover:bg-eigenia-orange/20">Done</button>
                        </div>
                      </div>
                    );
                  })()}
                  {dragOverCanvas && (
                    <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-cyan-950/40 backdrop-blur-[1px]">
                      <span className="rounded-full border border-cyan-400 bg-slate-950/90 px-4 py-1.5 text-xs font-semibold text-cyan-200 shadow-lg">
                        Drop to Place 1:1 mm 3D Part &amp; Auto-Wire Jumpers
                      </span>
                    </div>
                  )}
                </div>
              )}

              {/* Virtual Event Simulator Test Bar */}
              <div className="space-y-2 border-t border-white/10 bg-slate-900/70 p-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    Test in 3D:
                  </span>
                  {(
                    [
                      { id: "button_a", label: "Btn A (Left)" },
                      { id: "button_b", label: "Btn B (Right)" },
                      { id: "logo_touch", label: "Logo" },
                      { id: "lift", label: "Lift Up" },
                      { id: "shake", label: "Shake" },
                      { id: "touch_pad", label: "Hiwonder Touch" },
                      { id: "ultrasonic_near", label: "Ultrasonic <20cm" },
                      { id: "temp_high", label: "Temp High" },
                    ] as Array<{ id: MicrobitTrigger; label: string }>
                  ).map((t) => {
                    const hasRule = (project.sim_rules || []).some((r) => r.trigger === t.id);
                    return (
                      <Button
                        key={t.id}
                        size="sm"
                        variant={hasRule ? "default" : "outline"}
                        onClick={() => handleVirtualTrigger(t.id)}
                        className={cn(
                          "h-6 px-2 text-[10px] cursor-pointer",
                          hasRule && "bg-cyan-600/80 text-white hover:bg-cyan-500"
                        )}
                      >
                        {t.label}
                      </Button>
                    );
                  })}
                </div>
                <div className="rounded-md border border-cyan-500/25 bg-slate-950/80 px-2.5 py-1.5 font-mono text-[11px] text-cyan-200">
                  {simLastEvent}
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Pro CSG Boolean CAD & 3D-Printing Engineering Studio */}
          {project.cad_document && (
            <CadStudioPanel
              cadDoc={project.cad_document}
              materials={cadMaterials}
              printers={cadPrinters}
              dfm={cadDfm}
              prototypeSummary={prototypeSummary}
              collisionReport={collisionReport}
              selectedFeatureId={selectedCadFeatureId}
              showOverhangHeatmap={showOverhangHeatmap}
              busy={busy}
              onSelectFeature={(id) => setSelectedCadFeatureId(id)}
              onUpdateCadDoc={handleUpdateCadDoc}
              onToggleOverhangHeatmap={() => setShowOverhangHeatmap((v) => !v)}
              onCheckCollisions={() => void handleCheckCollisions()}
              onAutoClearCollisions={() => void handleAutoClearCollisions()}
              onBuildProCase={() => void handleBuildProCase()}
              onImportMesh={(f, op) => void handleImportCadMesh(f, op)}
              onAddPhotoFeature={(p) => void handleAddPhotoCadFeature(p)}
              onExportCad={(fmt) => void handleExportCad(fmt)}
              onExportPrototypeZip={() => void handleExportPrototypeZip()}
            />
          )}

          {/* Virtual Sensor Sliders, Pin Logic & Live USB Serial Telemetry Plotter */}
          <VirtualSensorWorkbench
            attachments={project.attachments}
            pins={activePins}
            simServoAngle={simServoAngle}
            simNeopixelHex={simNeopixelHex}
            liveSensors={liveSensors}
            hwConnected={Boolean(hwStatus?.connected)}
            consoleLog={consoleLog}
            onChangeServoAngle={(deg) => setSimServoAngle(deg)}
            onVirtualTrigger={handleVirtualTrigger}
            onPollHardwareSensors={() => {
              void readMicrobitSensors()
                .then((res) => {
                  setLiveSensors(res.sensors);
                  setConsoleLog(
                    `[USB TELEMETRY] Accel=(${res.sensors.ax}, ${res.sensors.ay}, ${res.sensors.az}) mg | Temp=${res.sensors.temp_c}°C | Light=${res.sensors.light}/255 | Sound=${res.sensors.sound}/255`
                  );
                })
                .catch((err) =>
                  setConsoleLog(`[USB READ ERR] ${err instanceof Error ? err.message : "Read failed"}`)
                );
            }}
            onRunSelfTest={() => void handleSelfTest()}
            onClearConsole={() => setConsoleLog("")}
          />

          {/* Pinout Schematic Inspector */}
          <Card className="border-white/10 bg-slate-950/90">
            <CardHeader className="pb-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="text-xs font-semibold text-amber-300">
                  Pin Schematic — {selectedPin.label}
                </CardTitle>
                <div className="flex flex-wrap gap-1">
                  {activePins.map((p) => (
                    <button
                      key={p.id}
                      type="button"
                      onClick={() => setSelectedPinId(p.id)}
                      className={cn(
                        "rounded border px-1.5 py-0.5 font-mono text-[10px] cursor-pointer",
                        p.id === selectedPinId
                          ? "border-cyan-400 bg-cyan-950/70 text-cyan-200"
                          : "border-white/10 bg-slate-900 text-slate-400 hover:text-slate-200"
                      )}
                    >
                      {p.id}
                    </button>
                  ))}
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-1.5 text-xs">
              <div className="flex flex-wrap gap-1.5">
                <Badge variant="sky" className="font-mono text-[10px]">
                  {selectedPin.voltage} · Max {selectedPin.max_ma}mA
                </Badge>
                {selectedPin.capabilities.map((cap) => (
                  <Badge key={cap} variant="neutral" className="text-[10px]">
                    {cap}
                  </Badge>
                ))}
              </div>
              <p className="text-[11px] text-slate-300">{selectedPin.notes}</p>
            </CardContent>
          </Card>
        </div>

        {/* RIGHT: Collapsible Sticky AI Hardware Co-Pilot Chat & CLI | Code Studio */}
        {rightOpen && (
        <div className="xl:col-span-4 xl:sticky xl:top-3 xl:self-start">
          <Card className="flex h-[680px] xl:h-[calc(100vh-7rem)] flex-col overflow-hidden border-white/10 bg-slate-950/95 shadow-xl">
            <CardHeader className="shrink-0 space-y-2 border-b border-white/10 px-3.5 py-2.5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex gap-1.5">
                  <Button
                    size="sm"
                    variant={rightTab === "chat" ? "default" : "ghost"}
                    onClick={() => setRightTab("chat")}
                    className={cn("h-7 gap-1.5 text-xs cursor-pointer", rightTab === "chat" && "bg-cyan-600 text-white")}
                  >
                    <Bot className="h-3.5 w-3.5" /> AI Co-Pilot &amp; CLI
                  </Button>
                  <Button
                    size="sm"
                    variant={rightTab === "code" ? "default" : "ghost"}
                    onClick={() => setRightTab("code")}
                    className={cn("h-7 gap-1.5 text-xs cursor-pointer", rightTab === "code" && "bg-cyan-600 text-white")}
                  >
                    <Code2 className="h-3.5 w-3.5" /> Code
                  </Button>
                </div>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => void hydrate(project.id)}
                  className="h-7 px-2 text-slate-400 hover:text-white cursor-pointer"
                  title="Refresh USB status"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                </Button>
              </div>

              {/* Live Canvas Awareness Strip — proves what the AI Co-Pilot sees right now */}
              <div className="flex flex-wrap items-center gap-1.5 rounded-md border border-cyan-500/25 bg-cyan-950/20 px-2 py-1 font-mono text-[10px] text-cyan-200">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                <span className="font-semibold text-white">
                  {catalog.boards?.[activeBoardId]?.name || catalog.board.name}
                </span>
                <span>· {project.attachments.length} part(s)</span>
                <span>· {viewMode}</span>
                <span>
                  · Case: {project.enclosure_config?.enabled ? `${project.enclosure_config.width_mm}×${project.enclosure_config.length_mm}mm` : "OFF"}
                </span>
                {selectedAttachmentId && (
                  <span className="text-eigenia-orange">
                    · Sel: {project.attachments.find((a) => a.id === selectedAttachmentId)?.label}
                  </span>
                )}
              </div>
            </CardHeader>

            {rightTab === "chat" ? (
              <CardContent className="flex min-h-0 flex-1 flex-col gap-2.5 p-3">
                {/* Scrollable Chat & CLI Output Log */}
                <div className="min-h-0 flex-1 space-y-2.5 overflow-y-auto pr-1">
                  {(project.chat_history || []).length === 0 ? (
                    <div className="space-y-2.5 rounded-xl border border-cyan-500/20 bg-cyan-950/15 p-3 text-xs text-slate-300">
                      <div className="font-semibold text-cyan-300">
                        AI Co-Pilot &amp; Hardware Lab CLI
                      </div>
                      <p className="text-[11px] text-slate-400">
                        I see your live 3D board, placed modules, schematic wiring, and 3D-printable enclosure. Ask in plain English or run CLI commands like <code className="text-cyan-300">/status</code>, <code className="text-cyan-300">/wire</code>, <code className="text-cyan-300">/move</code>, or <code className="text-cyan-300">/enclosure auto</code>.
                      </p>
                      <div className="space-y-1.5 pt-1">
                        {QUICK_PROMPTS.map((qp) => (
                          <button
                            key={qp}
                            type="button"
                            onClick={() => void handleSendChat(qp)}
                            className="block w-full rounded-lg border border-white/10 bg-slate-900/80 px-2.5 py-1.5 text-left text-[11px] text-slate-200 hover:border-cyan-400/50 hover:text-cyan-200 cursor-pointer"
                          >
                            &ldquo;{qp}&rdquo;
                          </button>
                        ))}
                      </div>
                    </div>
                  ) : (
                    (project.chat_history || []).map((m, idx) => (
                      <div
                        key={`msg_${idx}`}
                        className={cn(
                          "rounded-xl px-3 py-2 text-xs leading-relaxed whitespace-pre-wrap",
                          m.role === "user"
                            ? "ml-6 border border-cyan-500/30 bg-cyan-950/50 font-mono text-cyan-100"
                            : "mr-2 border border-white/10 bg-slate-900/90 text-slate-200"
                        )}
                      >
                        <div className="mb-0.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                          {m.role === "user" ? "You / CLI" : "Hardware AI Co-Pilot"}
                        </div>
                        {m.text}
                      </div>
                    ))
                  )}
                  {chatBusy && (
                    <div className="flex items-center gap-2 rounded-xl border border-cyan-500/30 bg-slate-900 px-3 py-2 text-xs text-cyan-300">
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      Reading canvas &amp; updating 3D twin...
                    </div>
                  )}
                </div>

                {/* Always-Visible CLI Quick Chips + Chat/CLI Input Composer */}
                <div className="shrink-0 space-y-2 border-t border-white/10 pt-2">
                  <div className="flex flex-wrap gap-1 font-mono text-[10px]">
                    {["/status", "/add ultrasonic", "/enclosure auto", "/stl", "/help"].map((cli) => (
                      <button
                        key={cli}
                        type="button"
                        onClick={() => void handleSendChat(cli)}
                        className="rounded border border-white/15 bg-slate-900 px-1.5 py-0.5 text-cyan-300 hover:border-cyan-400 hover:bg-cyan-950/50 cursor-pointer"
                      >
                        {cli}
                      </button>
                    ))}
                  </div>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      void handleSendChat();
                    }}
                    className="flex gap-2"
                  >
                    <Input
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      placeholder="> Type /status, /wire, /enclosure or ask AI..."
                      className="h-9 bg-slate-900 font-mono text-xs"
                    />
                    <Button
                      type="submit"
                      size="sm"
                      disabled={chatBusy || !chatInput.trim()}
                      className="h-9 bg-cyan-600 px-3 text-white hover:bg-cyan-500 cursor-pointer"
                    >
                      <Send className="h-3.5 w-3.5" />
                    </Button>
                  </form>
                </div>
              </CardContent>
            ) : (
              <CardContent className="flex flex-1 flex-col gap-2.5 p-3">
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => void handleGenerateCode()}
                    className="h-7 gap-1 border-cyan-500/40 text-[11px] text-cyan-200 cursor-pointer"
                  >
                    <Wand2 className="h-3 w-3" /> Generate from Parts
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={async () => {
                      const res = await updateMicrobitProject(project.id, { code: codeDraft });
                      setProject(res.project);
                      setNotice("Saved MicroPython code.");
                    }}
                    className="h-7 gap-1 text-[11px] cursor-pointer"
                  >
                    <Save className="h-3 w-3" /> Save
                  </Button>
                </div>

                <textarea
                  value={codeDraft}
                  onChange={(e) => setCodeDraft(e.target.value)}
                  spellCheck={false}
                  rows={16}
                  className="flex-1 rounded-xl border border-white/15 bg-slate-900 p-3 font-mono text-[11px] leading-relaxed text-emerald-200 focus:border-cyan-400 focus:outline-none"
                />

                <div className="rounded-xl border border-white/10 bg-black/80 p-2.5">
                  <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    Hardware Console (/dev/ttyACM0)
                  </div>
                  <pre className="max-h-24 overflow-y-auto whitespace-pre-wrap font-mono text-[10px] text-slate-300">
                    {consoleLog}
                  </pre>
                </div>
              </CardContent>
            )}
          </Card>
        </div>
        )}
      </div>

      {/* New Project Modal */}
      {newProjOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md space-y-4 rounded-2xl border border-white/15 bg-slate-950 p-5 text-slate-100 shadow-2xl">
            <h3 className="flex items-center gap-2 text-sm font-semibold">
              <Sparkles className="h-4 w-4 text-amber-400" /> New micro:bit v2.2 Prototype Project
            </h3>
            <Input
              value={newProjName}
              onChange={(e) => setNewProjName(e.target.value)}
              placeholder="Project name"
              className="h-9 bg-slate-900 text-xs"
            />
            <div className="flex justify-end gap-2">
              <Button variant="ghost" size="sm" onClick={() => setNewProjOpen(false)} className="cursor-pointer">
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={async () => {
                  const res = await createMicrobitProject({ name: newProjName });
                  setNewProjOpen(false);
                  await hydrate(res.project.id);
                }}
                className="bg-cyan-600 text-white hover:bg-cyan-500 cursor-pointer"
              >
                Create Project
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
