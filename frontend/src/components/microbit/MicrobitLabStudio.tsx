"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import {
  Activity,
  AlertTriangle,
  Bot,
  Box,
  Cable,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Code2,
  Cpu,
  Download,
  ExternalLink,
  FileUp,
  Globe,
  HelpCircle,
  Layers,
  Layout,
  Loader2,
  Maximize2,
  Minimize2,
  Package,
  Paperclip,
  Play,
  Plus,
  Radio,
  Redo2,
  RefreshCw,
  Ruler,
  Save,
  Scissors,
  Send,
  Sparkles,
  Terminal,
  Trash2,
  Undo2,
  Usb,
  Volume2,
  VolumeX,
  Wand2,
  X,
  Zap,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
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

const PcbFabricationPanel = dynamic(
  () => import("@/components/microbit/PcbFabricationPanel").then((m) => m.PcbFabricationPanel),
  { ssr: false }
);
import {
  StudioStageRail,
  type BottomWorkbenchTab,
  type StudioStageId,
} from "@/components/microbit/StudioStageRail";
import {
  SplitResizeHandle,
  WorkspacePanelWindow,
} from "@/components/microbit/WorkspacePanelWindow";
import {
  WORKSPACE_LAYOUT_STORAGE_KEY,
  bringPanelToFront,
  createDefaultWorkspaceLayout,
  deserializeWorkspaceLayout,
  moveFloatingPanel,
  resizeDockedPanel,
  resizeFloatingPanel,
  restoreMaximized,
  serializeWorkspaceLayout,
  setPanelMode,
  swapPanelDockSide,
  toggleCanvasMaximized,
  type HardwareWorkspaceLayout,
  type PanelWindowMode,
  type ViewportBounds,
  type WorkspaceLayoutPresetId,
  type WorkspacePanelId,
} from "@/lib/workspaceLayout";
import { AgentTraceCard } from "@/components/shared/AgentTraceCard";
import { CopilotResearchCard } from "@/components/microbit/CopilotResearchCard";
import { DesignFileImportModal } from "@/components/microbit/DesignFileImportModal";
import { PairedDuoStagePanel } from "@/components/microbit/PairedDuoStagePanel";
import { StepUpApprovalModal } from "@/components/shared/StepUpApprovalModal";
import { ProactiveFixBanner } from "@/components/shared/ProactiveFixBanner";
import { useCopilotAgent } from "@/hooks/useCopilotAgent";
import {
  addPhotoCadFeature,
  autoClearCadCollisions,
  autoFitProjectEnclosure,
  createCustomComponent,
  createCustomPartFromDatasheet,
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
  getFirmwareBundleZipUrl,
  getMicrobitCatalog,
  getMicrobitHardwareStatus,
  getPrototypeSummary,
  getShipwrightEnvelope,
  importCadMeshFile,
  listMicrobitProjects,
  parseDesignFile,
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
  type DesignBlueprint,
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
  const [newProjBoardId, setNewProjBoardId] = useState<BoardId>("xiao_mg24_sense");
  const [importDesignOpen, setImportDesignOpen] = useState(false);
  const [importInitialBlueprint, setImportInitialBlueprint] = useState<DesignBlueprint | null>(null);
  const [familyEconomicsOpen, setFamilyEconomicsOpen] = useState(false);
  const copilotFileRef = useRef<HTMLInputElement | null>(null);
  const [serialMonitorOn, setSerialMonitorOn] = useState(false);
  const serialPortRef = useRef<{ close?: () => Promise<void> } | null>(null);
  const [dragOverCanvas, setDragOverCanvas] = useState(false);
  const [infoAccId, setInfoAccId] = useState<string | null>(null);

  // 4-View Full-Bleed CAD & Print Plate Studio State
  const [activeStage, setActiveStage] = useState<StudioStageId>("concept");
  const [bottomTab, setBottomTab] = useState<BottomWorkbenchTab>("cad");
  const [studioLens, setStudioLens] = useState<"showcase" | "workbench" | "paired_duo">("workbench");
  const [embedMode, setEmbedMode] = useState<boolean>(false);
  const [viewMode, setViewMode] = useState<"physical" | "schematic" | "structure" | "plate">("physical");
  const [renderMode, setRenderMode] = useState<RenderMaterialMode>("solid");
  const [caliperMode, setCaliperMode] = useState<boolean>(false);
  const [caliperMeasurement, setCaliperMeasurement] = useState<{
    distMm: number;
    dxMm: number;
    dyMm: number;
    dzMm: number;
  } | null>(null);
  const [snapMm, setSnapMm] = useState<number>(2.54);
  const [sectionAxis, setSectionAxis] = useState<"none" | "x" | "y" | "z">("none");
  const [sectionPosMm, setSectionPosMm] = useState<number>(18);
  const [showOverhangHeatmap, setShowOverhangHeatmap] = useState<boolean>(false);
  const workspaceRef = useRef<HTMLDivElement | null>(null);
  const [workspaceLayout, setWorkspaceLayout] = useState<HardwareWorkspaceLayout>(() =>
    createDefaultWorkspaceLayout("split_studio")
  );
  const [layoutHydrated, setLayoutHydrated] = useState(false);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(WORKSPACE_LAYOUT_STORAGE_KEY);
      if (raw) {
        setWorkspaceLayout(deserializeWorkspaceLayout(raw));
      }
    } catch {
      // ignore storage read errors
    } finally {
      setLayoutHydrated(true);
    }
    try {
      const params = new URLSearchParams(window.location.search);
      const lensParam = params.get("lens");
      if (lensParam === "showcase" || lensParam === "workbench" || lensParam === "paired_duo") {
        setStudioLens(lensParam);
      }
      if (params.get("embed") === "shipwright") {
        setEmbedMode(true);
        if (!lensParam) setStudioLens("showcase");
      }
    } catch {
      // ignore URL search errors
    }
  }, []);

  useEffect(() => {
    if (!layoutHydrated) return;
    try {
      window.localStorage.setItem(
        WORKSPACE_LAYOUT_STORAGE_KEY,
        serializeWorkspaceLayout(workspaceLayout)
      );
    } catch {
      // ignore storage write errors
    }
  }, [layoutHydrated, workspaceLayout]);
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

  // Refresh board-specific hardware target status whenever the active board changes
  useEffect(() => {
    const bid: BoardId = project?.board_id || "microbit_v2";
    let active = true;
    void getMicrobitHardwareStatus(bid)
      .then((hw) => {
        if (active) setHwStatus(hw);
      })
      .catch(() => {
        // keep prior status
      });
    return () => {
      active = false;
    };
  }, [project?.board_id]);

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
      const oldAtt = project.attachments.find((a) => a.id === attId);
      const oldPos = oldAtt?.position_mm || [0, -34, 4];
      const dx = Math.round((positionMm[0] - oldPos[0]) * 100) / 100;
      const dy = Math.round((positionMm[1] - oldPos[1]) * 100) / 100;

      const nextAtts = project.attachments.map((a) =>
        a.id === attId ? { ...a, position_mm: positionMm, rotation_deg: rotationDeg } : a
      );

      // Parametric Port Cutout Auto-Tracking: shift linked CAD features by (dx, dy)
      let nextCadDoc: CadDocument | undefined = undefined;
      if (
        project.cad_document?.features &&
        (dx !== 0 || dy !== 0) &&
        project.cad_document.features.some((f) => f.linked_attachment_id === attId)
      ) {
        nextCadDoc = {
          ...project.cad_document,
          features: project.cad_document.features.map((f) =>
            f.linked_attachment_id === attId
              ? {
                ...f,
                position_mm: [
                  Math.round((f.position_mm[0] + dx) * 10) / 10,
                  Math.round((f.position_mm[1] + dy) * 10) / 10,
                  f.position_mm[2],
                ] as [number, number, number],
              }
              : f
          ),
        };
      }

      setProject({
        ...project,
        attachments: nextAtts,
        ...(nextCadDoc ? { cad_document: nextCadDoc } : {}),
      });

      try {
        const res = await updateMicrobitProject(
          project.id,
          nextCadDoc ? { attachments: nextAtts, cad_document: nextCadDoc } : { attachments: nextAtts }
        );
        setProject(res.project);
        if (nextCadDoc) {
          setCadRev((r) => r + 1);
        }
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

  // Keyboard shortcuts: Cmd/Ctrl+Z (Undo), Cmd/Ctrl+Shift+Z (Redo), I (Caliper toggle), F (Canvas Maximize), Escape (Restore)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName?.toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select") return;
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        if (e.shiftKey) void handleRedo();
        else void handleUndo();
        return;
      }
      if (!e.metaKey && !e.ctrlKey && !e.altKey && e.key.toLowerCase() === "i") {
        e.preventDefault();
        setCaliperMode((v) => !v);
        return;
      }
      if (!e.metaKey && !e.ctrlKey && !e.altKey && e.key.toLowerCase() === "f") {
        e.preventDefault();
        setWorkspaceLayout((prev) => toggleCanvasMaximized(prev));
        return;
      }
      if (e.key === "Escape") {
        setWorkspaceLayout((prev) => restoreMaximized(prev));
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
    async (fmt: "3mf" | "stl" | "glb" | "step") => {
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

  const handleExtractDatasheet = useCallback(
    async (payload: { filename: string; raw_text: string }) => {
      setError(null);
      try {
        const res = await createCustomPartFromDatasheet(payload);
        setCatalog((prev) => (prev ? { ...prev, accessories: res.accessories } : prev));
        setConsoleLog(`[DATASHEET EXTRACTOR (${res.provider})]\n${res.driver_snippet}`);
        setNotice(`Extracted '${res.component.name}' (${res.component.dimensions_mm?.join("×")} mm) & drafted starter driver!`);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Datasheet extraction failed.");
      }
    },
    []
  );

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
    const langLabel = catalog?.boards?.[project.board_id || "microbit_v2"]?.language || "Firmware";
    setBusy(`Generating ${langLabel} for attached parts...`);
    setError(null);
    try {
      const res = await generateMicrobitCode(project.id);
      setProject(res.project);
      setCodeDraft(res.code);
      setNotice(`Generated ${langLabel} tailored to your attached 3D accessories!`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Code generation failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleWebSerialConnect = async () => {
    if (serialMonitorOn && serialPortRef.current?.close) {
      try {
        await serialPortRef.current.close();
      } catch {
        // ignore close race
      }
      serialPortRef.current = null;
      setSerialMonitorOn(false);
      setNotice("Disconnected USB WebSerial monitor.");
      return;
    }

    const nav = navigator as Navigator & {
      serial?: {
        requestPort: (opts?: { filters?: Array<{ usbVendorId?: number; usbProductId?: number }> }) => Promise<{
          open: (opts: { baudRate: number }) => Promise<void>;
          close: () => Promise<void>;
          readable?: ReadableStream<Uint8Array> | null;
        }>;
      };
    };

    if (!nav.serial) {
      setError("WebSerial requires Chrome/Edge on desktop. You can also run the macOS USB bridge CLI.");
      return;
    }

    try {
      const port = await nav.serial.requestPort({
        filters: [
          { usbVendorId: 0x303a, usbProductId: 0x1001 },
          { usbVendorId: 0x303a },
          { usbVendorId: 0x2886, usbProductId: 0x0062 },
          { usbVendorId: 0x2886 },
        ],
      });
      await port.open({ baudRate: 115200 });
      serialPortRef.current = port;
      setSerialMonitorOn(true);
      setNotice("Connected to XIAO USB WebSerial @ 115200 baud!");
      setConsoleLog("[WEBSERIAL] Connected @ 115200 baud. Streaming telemetry...\n");
      const reader = port.readable?.getReader();
      if (reader) {
        const decoder = new TextDecoder();
        void (async () => {
          try {
            while (true) {
              const { value, done } = await reader.read();
              if (done) break;
              if (value) {
                const chunk = decoder.decode(value, { stream: true });
                setConsoleLog((prev) => (prev + chunk).slice(-4000));
              }
            }
          } catch {
            // port closed
          } finally {
            reader.releaseLock();
            setSerialMonitorOn(false);
          }
        })();
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "WebSerial connection cancelled.";
      setError(msg);
    }
  };

  const handleDeploy = async () => {
    if (!project) return;
    const bid: BoardId = project.board_id || "microbit_v2";
    const bp = catalog?.boards?.[bid] || catalog?.board;
    const targetName = bp?.short_name || bp?.name || bid;
    setBusy(`Deploying ${bp?.language || "firmware"} for ${targetName}...`);
    setError(null);
    setNotice(null);
    try {
      await updateMicrobitProject(project.id, { code: codeDraft });
      const res = await deployMicrobitCode(codeDraft, {
        board_id: bid,
        project_id: project.id,
        project_name: project.name,
      });
      setConsoleLog(
        `[DEPLOY OK · ${targetName} (${res.deploy_mode || "hw"}) on ${res.host_name || "target"}]\n${res.upload || ""}\n${res.boot || ""}${res.bridge_cmd ? `\nMac Bridge CLI: ${res.bridge_cmd}` : ""}`.trim()
      );
      if (
        res.download_url &&
        (bid === "xiao_mg24_sense" ||
          bid === "xiao_esp32s3" ||
          bid === "xiao_esp32s3_sense" ||
          bid === "xiao_nrf52840" ||
          bid === "esp32_cam_ov2640")
      ) {
        setNotice(`Arduino/PlatformIO bundle ready for ${targetName}! Download ZIP or connect WebSerial.`);
      } else {
        setNotice(`Deployed & running live on ${targetName}!`);
      }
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

  const {
    chatInput,
    setChatInput,
    chatBusy,
    toolTrace,
    setToolTrace,
    pendingApproval,
    setPendingApproval,
    visualReport,
    setVisualReport,
    visualBusy,
    researchModel,
    setResearchModel,
    researchModels,
    researchReport,
    setResearchReport,
    researchBusy,
    addingResearchedKey,
    pendingDesignBlueprint,
    setPendingDesignBlueprint,
    sendMessage,
    runDirectResearch,
    addResearchedPart,
    approvePendingLease,
    runVisualReview,
  } = useCopilotAgent({
    project,
    onSnapshotForUndo: pushUndoSnapshot,
    onError: (msg) => setError(msg),
    onProjectUpdated: (updatedProj, msg, clientAction, nextAccessories) => {
      setProject(updatedProj);
      setCodeDraft(updatedProj.code);
      if (nextAccessories?.length) {
        setCatalog((prev) => (prev ? { ...prev, accessories: nextAccessories } : prev));
      }
      setNotice(msg);
      if (clientAction === "export_stl") {
        void handleExportStl();
      } else if (clientAction === "deploy") {
        void handleDeploy();
      } else if (clientAction === "refresh_cad") {
        setCadRev((r) => r + 1);
        void evaluateProjectCad(updatedProj.id).then((ev) => setCadDfm(ev.dfm)).catch(() => { });
        void getPrototypeSummary(updatedProj.id).then((ps) => setPrototypeSummary(ps)).catch(() => { });
      } else if (clientAction === "download_pack") {
        void handleExportPrototypeZip();
      } else if (clientAction === "refresh_catalog") {
        void getMicrobitCatalog().then((cat) => setCatalog(cat)).catch(() => { });
      }
      const latestRule = updatedProj.sim_rules?.[updatedProj.sim_rules.length - 1];
      if (latestRule?.led_icon) setSimLedIcon(latestRule.led_icon);
      if (typeof latestRule?.servo_angle === "number") setSimServoAngle(latestRule.servo_angle);
      if (latestRule?.neopixel_hex) setSimNeopixelHex(latestRule.neopixel_hex);
    },
  });

  const handleSendChat = async (textOverride?: string) => {
    setError(null);
    setNotice(null);
    await sendMessage(textOverride, {
      view_mode: viewMode,
      render_mode: renderMode,
      selected_attachment_id: selectedAttachmentId,
    });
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
  const readinessAny = prototypeSummary?.readiness as
    | (PrototypeSummary["readiness"] & { stale_enclosure?: boolean })
    | undefined;
  const isStaleEnclosure = Boolean(
    readinessAny?.stale_enclosure || (readinessAny?.impact_alerts?.length ?? 0) > 0
  );
  const readinessGates = prototypeSummary?.readiness?.gates || [];
  const passedGatesCount = readinessGates.filter((g) => g.status === "pass").length;
  const boardOptions = Object.values(catalog.boards || {}).length
    ? Object.values(catalog.boards || {})
    : [catalog.board];
  const deployButtonLabel =
    activeBoardProfile.deploy_mode === "usb_arduino"
      ? "Build / Flash XIAO USB"
      : activeBoardProfile.deploy_mode === "ssh_ros2"
        ? "Deploy ROS 2 to PuppyPi"
        : activeBoardProfile.deploy_mode === "ssh_python"
          ? `Deploy Python to ${activeBoardProfile.short_name || "Pi"}`
          : "Deploy to Real micro:bit";

  const handlePanelModeChange = (id: WorkspacePanelId, mode: PanelWindowMode) =>
    setWorkspaceLayout((prev) => setPanelMode(prev, id, mode));

  const handleSwapSide = (id: WorkspacePanelId) =>
    setWorkspaceLayout((prev) => swapPanelDockSide(prev, id));

  const handleMoveFloating = (id: WorkspacePanelId, x: number, y: number, bounds: ViewportBounds) =>
    setWorkspaceLayout((prev) => moveFloatingPanel(prev, id, x, y, bounds));

  const handleResizeFloating = (
    id: WorkspacePanelId,
    width: number,
    height: number,
    bounds: ViewportBounds
  ) => setWorkspaceLayout((prev) => resizeFloatingPanel(prev, id, width, height, bounds));

  const handleFocusPanel = (id: WorkspacePanelId) =>
    setWorkspaceLayout((prev) => bringPanelToFront(prev, id));

  const applyLayoutPreset = (preset: WorkspaceLayoutPresetId) => {
    setWorkspaceLayout(createDefaultWorkspaceLayout(preset));
  };

  const renderPartsBody = (): React.JSX.Element => (
    <div className="space-y-2.5 p-3">
      {project.wiring.conflicts.map((c, idx) => (
        <div
          key={`conf_${idx}`}
          className="flex items-start gap-1.5 rounded-md border border-red-500/40 bg-red-950/50 p-2 text-[11px] text-red-200"
        >
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-400" />
          <span>{c}</span>
        </div>
      ))}
      {project.wiring.warnings.map((w, idx) => (
        <div
          key={`warn_${idx}`}
          className="flex items-start gap-1.5 rounded-md border border-amber-500/40 bg-amber-950/40 p-2 text-[11px] text-amber-200"
        >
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
        onExtractDatasheet={handleExtractDatasheet}
        onDeleteCustomPart={handleDeleteCustomPart}
      />
    </div>
  );

  const renderCopilotBody = (): React.JSX.Element => (
    <div className="flex h-full min-h-0 flex-col">
      <div className="shrink-0 space-y-2 border-b border-white/10 px-3 py-2">
        <div className="flex flex-wrap items-center justify-between gap-1.5">
          <div className="flex gap-1.5">
            <Button
              size="sm"
              variant={rightTab === "chat" ? "default" : "ghost"}
              onClick={() => setRightTab("chat")}
              className={cn("h-7 gap-1.5 text-xs cursor-pointer", rightTab === "chat" && "bg-cyan-600 text-white")}
            >
              <Bot className="h-3.5 w-3.5" /> Chat &amp; CLI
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
          <div className="flex items-center gap-1">
            <Button
              size="sm"
              variant="outline"
              disabled={visualBusy}
              onClick={() => {
                const canvasEl = document.querySelector("canvas") as HTMLCanvasElement | null;
                void runVisualReview(canvasEl);
              }}
              className="h-7 gap-1 px-2 text-[10px] cursor-pointer"
              title="Run Multimodal Vision + Engineering Critic"
            >
              <Sparkles className="h-3 w-3 text-eigenia-sky" />
              {visualBusy ? "Reviewing..." : "AI Visual Review"}
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => void hydrate(project.id)}
              className="h-7 px-2 text-slate-400 hover:text-white cursor-pointer"
              title="Refresh hardware status"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 rounded-md border border-cyan-500/25 bg-cyan-950/20 px-2 py-1 font-mono text-[10px] text-cyan-200">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
          <span className="font-semibold text-white">
            {activeBoardProfile.short_name || activeBoardProfile.name}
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
        <div className="flex items-center gap-1.5 font-mono text-[10px]">
          <Globe className="h-3 w-3 shrink-0 text-cyan-400" />
          <span className="shrink-0 text-slate-400">Research:</span>
          <select
            aria-label="Select Co-Pilot Web Research Model"
            value={researchModel}
            onChange={(e) => setResearchModel(e.target.value)}
            className="h-6 min-w-0 flex-1 rounded border border-white/15 bg-slate-900 px-1.5 text-[10px] text-slate-200 focus:border-cyan-400 focus:outline-none"
          >
            {(researchModels.length
              ? researchModels
              : [
                { id: "auto", label: "Auto (Perplexity / OpenRouter / Public Web)" },
                { id: "perplexity/sonar-pro", label: "Perplexity: Sonar Pro (OpenRouter)" },
                { id: "perplexity/sonar-deep-research", label: "Perplexity: Sonar Deep Research (OpenRouter)" },
                { id: "pplx-direct:sonar-pro", label: "Perplexity API Direct: sonar-pro" },
                { id: "public_web", label: "Public Web Live Search (No API Key)" },
              ]
            ).map((opt) => (
              <option key={opt.id} value={opt.id}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {rightTab === "chat" ? (
        <div className="flex min-h-0 flex-1 flex-col gap-2.5 p-3">
          <ProactiveFixBanner
            report={visualReport}
            onDismiss={() => setVisualReport(null)}
            onTriggerFix={(action) => {
              if (action === "open_schematic") {
                setViewMode("schematic");
              } else if (action === "auto_clear_collisions") {
                void handleAutoClearCollisions();
              } else if (action === "build_pro_case") {
                void handleBuildProCase();
              } else if (action === "enable_split_lid" && project.cad_document) {
                void handleUpdateCadDoc({ ...project.cad_document, split_lid_enabled: true });
              } else if (action === "add_level_shifter") {
                const sh = catalog.accessories.find((a) => a.id === "i2c_level_shifter");
                if (sh) void handleAttachAccessory(sh);
              } else if (action === "add_power_pack") {
                const bp = catalog.accessories.find((a) => a.id === "lipo_2s_1000");
                if (bp) void handleAttachAccessory(bp);
              }
            }}
          />
          <AgentTraceCard
            steps={toolTrace}
            canUndo={undoStack.length > 0}
            onUndo={() => void handleUndo()}
            onClear={() => setToolTrace([])}
          />
          <div className="min-h-0 flex-1 space-y-2.5 overflow-y-auto pr-1">
            <CopilotResearchCard
              report={researchReport}
              addingKey={addingResearchedKey}
              onAddComponent={(comp) => void addResearchedPart(comp)}
              onLoadCode={(code, fname) => {
                setCodeDraft(code);
                setRightTab("code");
                setNotice(`Loaded researched ${fname || "driver"} into Code Editor!`);
              }}
              onDismiss={() => setResearchReport(null)}
            />
            {pendingDesignBlueprint && (
              <div className="space-y-2 rounded-xl border border-emerald-500/40 bg-emerald-950/20 p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 font-semibold text-emerald-300">
                    <Layers className="h-3.5 w-3.5" />
                    <span>{pendingDesignBlueprint.family_name}</span>
                  </div>
                  <Badge variant="sky" className="text-[9px]">
                    {pendingDesignBlueprint.units.length} Unit(s)
                  </Badge>
                </div>
                <p className="text-[11px] text-slate-300">
                  {pendingDesignBlueprint.units.map((u) => `${u.unit_label}: ${u.parts.length} parts`).join(" · ")}
                </p>
                <div className="flex items-center gap-1.5">
                  <Button
                    size="sm"
                    onClick={() => {
                      setImportInitialBlueprint(pendingDesignBlueprint);
                      setImportDesignOpen(true);
                    }}
                    className="h-7 bg-emerald-600 px-2.5 text-[11px] text-white hover:bg-emerald-500 cursor-pointer"
                  >
                    Review &amp; Build Units on Canvas
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setPendingDesignBlueprint(null)}
                    className="h-7 px-2 text-[11px] text-slate-400 cursor-pointer"
                  >
                    Dismiss
                  </Button>
                </div>
              </div>
            )}
            {(project.chat_history || []).length === 0 ? (
              <div className="space-y-2.5 rounded-xl border border-cyan-500/20 bg-cyan-950/15 p-3 text-xs text-slate-300">
                <div className="font-semibold text-cyan-300">AI Co-Pilot &amp; Hardware Lab CLI</div>
                <p className="text-[11px] text-slate-400">
                  Ask in plain English or run CLI commands like <code className="text-cyan-300">/status</code>, <code className="text-cyan-300">/wire</code>, <code className="text-cyan-300">/move</code>, or <code className="text-cyan-300">/enclosure auto</code>.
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
            {(chatBusy || researchBusy) && (
              <div className="flex items-center gap-2 rounded-xl border border-cyan-500/30 bg-slate-900 px-3 py-2 text-xs text-cyan-300">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                {researchBusy ? "Searching web & datasheets via Perplexity / Public Web..." : "Reading canvas & updating 3D twin..."}
              </div>
            )}
          </div>
          <div className="shrink-0 space-y-2 border-t border-white/10 pt-2">
            <div className="flex flex-wrap gap-1 font-mono text-[10px]">
              {["/status", "/research BME280", "/research-add VL53L0X", "/enclosure auto", "/help"].map((cli) => (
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
              className="flex gap-1.5"
            >
              <input
                ref={copilotFileRef}
                type="file"
                accept=".md,.txt,.csv,.json,text/markdown,text/plain,text/csv,application/json"
                className="hidden"
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  e.target.value = "";
                  if (!f) return;
                  setBusy(`Parsing design file ${f.name}...`);
                  setError(null);
                  try {
                    const res = await parseDesignFile(f);
                    setImportInitialBlueprint(res.blueprint);
                    setImportDesignOpen(true);
                    setNotice(`Parsed ${res.blueprint.units.length} unit(s) from ${f.name}`);
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Failed parsing design file.");
                  } finally {
                    setBusy(null);
                  }
                }}
              />
              <Input
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="> /research, /import-design, paste BOM or upload..."
                className="h-9 bg-slate-900 font-mono text-xs"
              />
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={chatBusy || researchBusy}
                onClick={() => copilotFileRef.current?.click()}
                title="Upload Full Design Spec (.md, .txt, .csv, .json)"
                className="h-9 border-emerald-500/40 px-2.5 text-emerald-200 hover:bg-emerald-950/60 cursor-pointer"
              >
                <Paperclip className="h-3.5 w-3.5" />
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={chatBusy || researchBusy || !chatInput.trim()}
                onClick={() => void runDirectResearch()}
                title="Live Web Research (Perplexity / OpenRouter / DuckDuckGo & GitHub)"
                className="h-9 border-cyan-500/40 px-2.5 text-cyan-200 hover:bg-cyan-950/60 cursor-pointer"
              >
                <Globe className="h-3.5 w-3.5" />
              </Button>
              <Button
                type="submit"
                size="sm"
                disabled={chatBusy || researchBusy || !chatInput.trim()}
                className="h-9 bg-cyan-600 px-3 text-white hover:bg-cyan-500 cursor-pointer"
              >
                <Send className="h-3.5 w-3.5" />
              </Button>
            </form>
          </div>
        </div>
      ) : (
        <div className="flex min-h-0 flex-1 flex-col gap-2.5 p-3">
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
                setNotice(`Saved ${activeBoardProfile.language} code.`);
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
            rows={14}
            className="min-h-[180px] flex-1 rounded-xl border border-white/15 bg-slate-900 p-3 font-mono text-[11px] leading-relaxed text-emerald-200 focus:border-cyan-400 focus:outline-none"
          />
          <div className="shrink-0 rounded-xl border border-white/10 bg-black/80 p-2.5">
            <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              Hardware Console (
              {hwStatus?.serial_port ||
                (activeBoardId === "xiao_mg24_sense" ||
                  activeBoardId === "xiao_esp32s3" ||
                  activeBoardId === "xiao_esp32s3_sense" ||
                  activeBoardId === "xiao_nrf52840" ||
                  activeBoardId === "esp32_cam_ov2640"
                  ? "/dev/cu.usbmodem* · 115200"
                  : activeBoardProfile.deploy_mode || "/dev/ttyACM0")}
              )
            </div>
            <pre className="max-h-24 overflow-y-auto whitespace-pre-wrap font-mono text-[10px] text-slate-300">
              {consoleLog}
            </pre>
          </div>
        </div>
      )}
    </div>
  );

  const renderWorkbenchBody = (): React.JSX.Element => (
    <div className="flex h-full min-h-0 flex-col">
      <div className="shrink-0 border-b border-white/10 px-3 py-2">
        <div className="grid grid-cols-2 gap-1 sm:grid-cols-4">
          {(
            [
              { id: "cad", label: "CAD Studio", icon: Box },
              { id: "sim", label: "Sim & Serial", icon: Terminal },
              { id: "code", label: "Code, Pins & Deploy", icon: Code2 },
              { id: "pack", label: "Prototype Pack", icon: Package },
            ] as Array<{
              id: BottomWorkbenchTab;
              label: string;
              icon: React.ComponentType<{ className?: string }>;
            }>
          ).map((t) => {
            const Icon = t.icon;
            const active = bottomTab === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setBottomTab(t.id)}
                className={cn(
                  "flex items-center justify-center gap-1.5 rounded-lg border px-2.5 py-1.5 font-mono text-[10px] font-semibold transition-all duration-200 cursor-pointer",
                  active
                    ? "border-eigenia-orange/80 bg-eigenia-orange text-black shadow-sm"
                    : "border-white/10 bg-slate-900/70 text-slate-300 hover:border-white/25 hover:text-white"
                )}
              >
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span className="truncate">{t.label}</span>
                {t.id === "pack" && readinessGates.length > 0 && (
                  <Badge
                    variant={
                      prototypeSummary?.readiness?.overall === "pass"
                        ? "sky"
                        : prototypeSummary?.readiness?.overall === "warn"
                          ? "amber"
                          : "fault"
                    }
                    className="ml-0.5 px-1.5 py-0 text-[9px]"
                  >
                    {passedGatesCount}/{readinessGates.length}
                  </Badge>
                )}
              </button>
            );
          })}
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-3">
        {bottomTab === "cad" && project.cad_document && (
          <CadStudioPanel
            projectId={project.id}
            forcedTab="tree"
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

        {bottomTab === "sim" && (
          <div className="space-y-3">
            <div className="space-y-2 rounded-lg border border-white/10 bg-slate-900/70 p-2.5">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                  Test in 3D Triggers:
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
          </div>
        )}

        {bottomTab === "code" && (
          <div className="space-y-3">
            <div className="space-y-2 rounded-lg border border-white/10 bg-slate-900/60 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold text-amber-300">
                  Pin Schematic — {selectedPin.label}
                </span>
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
            </div>

            <div className="space-y-2 rounded-lg border border-white/10 bg-slate-900/60 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 text-xs font-semibold text-cyan-300">
                  <Code2 className="h-3.5 w-3.5" />
                  Firmware Code ({activeBoardProfile.language})
                </span>
                <div className="flex flex-wrap items-center gap-1.5">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={Boolean(busy)}
                    onClick={() => void handleGenerateCode()}
                    className="h-7 gap-1 border-cyan-500/40 text-[11px] text-cyan-200 cursor-pointer"
                  >
                    <Wand2 className="h-3 w-3" /> Auto-Gen
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={Boolean(busy)}
                    onClick={async () => {
                      const res = await updateMicrobitProject(project.id, { code: codeDraft });
                      setProject(res.project);
                      setNotice(`Saved ${activeBoardProfile.language} code.`);
                    }}
                    className="h-7 gap-1 text-[11px] cursor-pointer"
                  >
                    <Save className="h-3 w-3" /> Save
                  </Button>
                  <Button
                    size="sm"
                    disabled={Boolean(busy)}
                    onClick={() => void handleDeploy()}
                    className="h-7 gap-1 bg-emerald-600 text-[11px] text-white hover:bg-emerald-500 cursor-pointer"
                  >
                    {busy ? <Loader2 className="h-3 w-3 animate-spin" /> : <Play className="h-3 w-3" />}
                    Deploy
                  </Button>
                </div>
              </div>
              <textarea
                value={codeDraft}
                onChange={(e) => setCodeDraft(e.target.value)}
                spellCheck={false}
                rows={10}
                className="w-full rounded-lg border border-white/15 bg-slate-950 p-2.5 font-mono text-[11px] leading-relaxed text-emerald-200 focus:border-cyan-400 focus:outline-none"
              />
            </div>

            <div className="space-y-1.5 rounded-lg border border-white/10 bg-slate-900/60 p-3">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-xs font-semibold text-white">
                  <Cable className="h-3.5 w-3.5 text-eigenia-sky" />
                  Wiring Steps ({project.wiring.wiring_steps.length})
                </span>
                <Badge variant={project.wiring.ok ? "sky" : "fault"}>
                  {project.wiring.ok ? "WIRING OK" : "CHECK CONFLICTS"}
                </Badge>
              </div>
              {project.wiring.wiring_steps.length === 0 ? (
                <p className="text-[11px] text-slate-400">
                  Attach components from the Part Library to auto-generate pin-to-pin wiring instructions.
                </p>
              ) : (
                <div className="max-h-40 space-y-1 overflow-y-auto pr-1 font-mono text-[10px]">
                  {project.wiring.wiring_steps.map((ws, idx) => (
                    <div
                      key={`ws_${idx}`}
                      className="flex flex-wrap items-center justify-between gap-2 rounded border border-white/5 bg-slate-950/70 px-2 py-1 text-slate-200"
                    >
                      <span className="flex items-center gap-1.5">
                        <span className="inline-block h-2 w-2 rounded-full" style={{ backgroundColor: ws.color }} />
                        <b className="text-cyan-300">{ws.accessory}</b>: {ws.from_pin} → {ws.to_pin}
                      </span>
                      <span className="text-slate-400">{ws.instruction}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {bottomTab === "pack" && project.cad_document && (
          <>
            <CadStudioPanel
              projectId={project.id}
              forcedTab="pack"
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
            <PcbFabricationPanel
              projectId={project.id}
              revisionKey={(project.attachments?.length ?? 0) * 31 + (project.wiring?.wiring_steps?.length ?? 0)}
            />
          </>
        )}
      </div>
    </div>
  );

  const renderPanelWindow = (id: WorkspacePanelId): React.JSX.Element => {
    const pState = workspaceLayout.panels[id];
    const meta =
      id === "parts"
        ? {
          title: "Parts & Sensors",
          badge: `${project.attachments.length} on board`,
          icon: <Cable className="h-3.5 w-3.5 text-eigenia-orange" />,
          canSwap: true,
          body: renderPartsBody(),
        }
        : id === "copilot"
          ? {
            title: "AI Co-Pilot & Code",
            badge: activeBoardProfile.language,
            icon: <Bot className="h-3.5 w-3.5 text-cyan-400" />,
            canSwap: true,
            body: renderCopilotBody(),
          }
          : {
            title: "CAD / Sim / Pack Workbench",
            badge: readinessGates.length > 0 ? `${passedGatesCount}/${readinessGates.length}` : "Studio",
            icon: <Box className="h-3.5 w-3.5 text-eigenia-sky" />,
            canSwap: false,
            body: renderWorkbenchBody(),
          };

    return (
      <WorkspacePanelWindow
        key={id}
        panelId={id}
        title={meta.title}
        badge={meta.badge}
        icon={meta.icon}
        state={pState}
        containerRef={workspaceRef}
        canSwapSide={meta.canSwap}
        onModeChange={handlePanelModeChange}
        onSwapSide={handleSwapSide}
        onMoveFloating={handleMoveFloating}
        onResizeFloating={handleResizeFloating}
        onFocus={handleFocusPanel}
      >
        {meta.body}
      </WorkspacePanelWindow>
    );
  };

  const isShowcaseLens = studioLens === "showcase";
  const hideDockedChrome = workspaceLayout.canvasMaximized || isShowcaseLens;
  const leftDockedPanels = hideDockedChrome
    ? []
    : (["parts", "copilot"] as const).filter(
      (id) => workspaceLayout.panels[id].mode === "docked" && workspaceLayout.panels[id].dockSide === "left"
    );
  const rightDockedPanels = hideDockedChrome
    ? []
    : (["parts", "copilot"] as const).filter(
      (id) => workspaceLayout.panels[id].mode === "docked" && workspaceLayout.panels[id].dockSide === "right"
    );
  const bottomWorkbenchDocked =
    !hideDockedChrome && workspaceLayout.panels.workbench.mode === "docked";
  const floatingOrMaxPanels = isShowcaseLens
    ? []
    : (["parts", "copilot", "workbench"] as const).filter((id) => {
        const m = workspaceLayout.panels[id].mode;
        return m === "floating" || m === "maximized";
      });
  const minimizedPanels = isShowcaseLens
    ? []
    : (["parts", "copilot", "workbench"] as const).filter(
        (id) =>
          workspaceLayout.panels[id].mode === "minimized" ||
          (workspaceLayout.canvasMaximized && workspaceLayout.panels[id].mode === "docked")
      );

  const handleExportEnvelopeV2 = async () => {
    if (!project?.id) return;
    try {
      setBusy("Exporting Shipwright hardware.envelope/v2 JSON...");
      const res = await getShipwrightEnvelope(project.id, true);
      const blob = new Blob([JSON.stringify(res.envelope, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `hardware_envelope_v2_${project.id}.json`;
      a.click();
      URL.revokeObjectURL(url);
      setNotice(`Exported hardware.envelope/v2 for ${res.envelope.family_name} (${res.envelope.units.length} unit(s)).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export Shipwright Envelope v2.");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-2.5">
      {/* Top Project & Hardware Command Bar */}
      <Card className="border-white/10 bg-slate-950/90">
        <CardContent className={cn("flex flex-wrap items-center justify-between gap-2.5", workspaceLayout.headerCompact ? "px-3 py-2" : "p-3.5")}>
          <div className="flex flex-wrap items-center gap-2.5">
            <Cpu className="h-5 w-5 text-amber-400" />
            <div>
              <h1 className="text-sm font-semibold text-white">Universal 3D Hardware Lab &amp; AI Co-Pilot</h1>
              {!workspaceLayout.headerCompact && (
                <p className="text-[11px] text-slate-400">
                  {activeBoardProfile.name} · {activeBoardProfile.language}
                </p>
              )}
            </div>

            {!workspaceLayout.headerCompact && (
              <div className="flex flex-wrap items-center gap-0.5 rounded-md border border-white/10 bg-slate-900 p-0.5">
                {boardOptions.map((b) => (
                  <button
                    key={b.id}
                    type="button"
                    title={`${b.name} (${b.mcu})`}
                    onClick={() => void handleSwitchBoard(b.id)}
                    className={cn(
                      "rounded px-2 py-1 text-[11px] font-medium transition-colors cursor-pointer",
                      activeBoardId === b.id
                        ? "bg-cyan-600 text-white"
                        : "text-slate-400 hover:text-slate-200"
                    )}
                  >
                    {b.short_name || b.name}
                  </button>
                ))}
              </div>
            )}

            <select
              aria-label="Select hardware project"
              value={project.id}
              onChange={(e) => {
                const found = projects.find((p) => p.id === e.target.value);
                if (found) {
                  setProject(found);
                  setCodeDraft(found.code);
                  const firstPin = catalog.boards?.[found.board_id || "microbit_v2"]?.pins?.[0]?.id;
                  if (firstPin) setSelectedPinId(firstPin);
                }
              }}
              className="h-8 rounded-md border border-white/15 bg-slate-900 px-2 text-xs font-medium text-slate-100"
            >
              {projects.map((p) => {
                const bTag = catalog.boards?.[p.board_id || "microbit_v2"]?.short_name || p.board_id || "micro:bit";
                return (
                  <option key={p.id} value={p.id}>
                    [{bTag}] {p.name}
                  </option>
                );
              })}
            </select>

            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setNewProjBoardId(activeBoardId);
                setNewProjOpen(true);
              }}
              className="h-8 gap-1 text-xs cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" /> New
            </Button>

            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setImportInitialBlueprint(null);
                setImportDesignOpen(true);
              }}
              className="h-8 gap-1 border-cyan-500/40 text-xs text-cyan-200 hover:bg-cyan-950/50 cursor-pointer"
            >
              <FileUp className="h-3.5 w-3.5" /> Import Design
            </Button>

            <Badge variant={hwStatus?.connected ? "sky" : "neutral"} className="text-[10px]">
              {hwStatus?.connected
                ? `LIVE on ${hwStatus.host_name || "Target"}${hwStatus.serial_port ? ` (${hwStatus.serial_port})` : ""}`
                : activeBoardProfile.deploy_mode === "usb_arduino"
                  ? "Mac USB Ready (.ino)"
                  : "USB / SSH Standby"}
            </Badge>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {(activeBoardId === "xiao_mg24_sense" ||
              activeBoardId === "xiao_esp32s3" ||
              activeBoardId === "xiao_esp32s3_sense" ||
              activeBoardId === "xiao_nrf52840" ||
              activeBoardId === "esp32_cam_ov2640") && (
                <>
                  <Button
                    size="sm"
                    variant={serialMonitorOn ? "default" : "outline"}
                    onClick={() => void handleWebSerialConnect()}
                    className={cn("h-8 gap-1.5 text-xs cursor-pointer", serialMonitorOn && "bg-sky-600 text-white")}
                  >
                    <Usb className="h-3.5 w-3.5" />
                    {serialMonitorOn ? "Serial Live" : "WebSerial"}
                  </Button>
                  <a
                    href={getFirmwareBundleZipUrl(project.id)}
                    download
                    className="inline-flex h-8 items-center gap-1.5 rounded-md border border-cyan-500/40 bg-slate-900 px-2.5 text-xs font-medium text-cyan-200 hover:bg-slate-800"
                  >
                    <Download className="h-3.5 w-3.5" />
                    PlatformIO .zip
                  </a>
                </>
              )}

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
              {deployButtonLabel}
            </Button>

            <Button
              size="sm"
              variant="ghost"
              onClick={() =>
                setWorkspaceLayout((prev) => ({ ...prev, headerCompact: !prev.headerCompact }))
              }
              title={workspaceLayout.headerCompact ? "Expand Header & Stage Rail" : "Compact Header for More Canvas Space"}
              className="h-8 gap-1 px-2 text-xs text-slate-300 hover:text-white cursor-pointer"
            >
              {workspaceLayout.headerCompact ? (
                <ChevronDown className="h-3.5 w-3.5" />
              ) : (
                <ChevronUp className="h-3.5 w-3.5" />
              )}
              <span className="hidden sm:inline">{workspaceLayout.headerCompact ? "Expand" : "Compact"}</span>
            </Button>

            {/* Dual-Lens Switcher (Showcase <-> Workbench <-> Paired Duo) & Envelope v2 */}
            <div className="flex items-center gap-0.5 rounded-md border border-cyan-500/30 bg-slate-900 p-0.5 text-[11px]">
              {(
                [
                  { id: "showcase", label: "Showcase" },
                  { id: "workbench", label: "Workbench" },
                  { id: "paired_duo", label: "Paired Duo" },
                ] as const
              ).map((lens) => (
                <button
                  key={lens.id}
                  type="button"
                  onClick={() => setStudioLens(lens.id)}
                  className={cn(
                    "rounded px-2 py-1 font-medium transition-colors cursor-pointer",
                    studioLens === lens.id
                      ? "bg-orange-500 text-black font-semibold"
                      : "text-slate-300 hover:text-white"
                  )}
                >
                  {lens.label}
                </button>
              ))}
            </div>

            <Button
              size="sm"
              variant="outline"
              disabled={Boolean(busy)}
              onClick={() => void handleExportEnvelopeV2()}
              title="Download Shipwright Canonical hardware.envelope/v2 JSON"
              className="h-8 gap-1 border-cyan-500/40 px-2.5 text-xs text-cyan-200 hover:bg-slate-800 cursor-pointer"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              Envelope v2
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* 5-Stage Guided Pipeline Rail (hidden in embed/showcase/compact/maximized mode) */}
      {!embedMode && !isShowcaseLens && !workspaceLayout.headerCompact && !workspaceLayout.canvasMaximized && (
        <StudioStageRail
          activeStage={activeStage}
          attachmentsCount={project.attachments.length}
          wiringOk={Boolean(project.wiring?.ok)}
          simRulesCount={(project.sim_rules || []).length}
          cadFeaturesCount={(project.cad_document?.features || []).length}
          prototypeSummary={prototypeSummary}
          onSelectStage={({ id, viewMode: nextView, workbenchTab }) => {
            setActiveStage(id);
            setViewMode(nextView);
            setBottomTab(workbenchTab);
          }}
        />
      )}

      {/* Linked Multi-Unit Product Family Bar (e.g. Baggage Claims Pro Duo: Unit A <-> Unit B) */}
      {project.product_family && (
        <div className="space-y-2 rounded-xl border border-cyan-500/30 bg-slate-950/90 px-3 py-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="sky" className="gap-1 text-[10px]">
                <Layers className="h-3 w-3" />
                {project.product_family.family_name}
              </Badge>
              <div className="flex flex-wrap items-center gap-1">
                {projects
                  .filter(
                    (p) =>
                      p.product_family?.family_id === project.product_family?.family_id ||
                      project.product_family?.sibling_project_ids?.includes(p.id)
                  )
                  .map((sib) => {
                    const isCurrent = sib.id === project.id;
                    return (
                      <button
                        key={sib.id}
                        type="button"
                        onClick={() => {
                          setProject(sib);
                          setCodeDraft(sib.code);
                          const fp = catalog.boards?.[sib.board_id || "xiao_esp32s3"]?.pins?.[0]?.id;
                          if (fp) setSelectedPinId(fp);
                          setNotice(`Switched to ${sib.product_family?.unit_label || sib.name}`);
                        }}
                        className={cn(
                          "rounded-md border px-2 py-1 text-[11px] font-medium transition cursor-pointer",
                          isCurrent
                            ? "border-eigenia-orange bg-eigenia-orange/20 text-eigenia-orange"
                            : "border-white/10 bg-slate-900 text-slate-300 hover:border-cyan-400/50 hover:text-white"
                        )}
                      >
                        {sib.product_family?.unit_label || sib.name}
                      </button>
                    );
                  })}
              </div>
              {project.product_family.inter_device_link && (
                <span className="hidden items-center gap-1 text-[11px] text-cyan-300 md:inline-flex">
                  <Radio className="h-3 w-3" />
                  {project.product_family.inter_device_link}
                </span>
              )}
            </div>
            {(project.product_family.economics?.length ?? 0) > 0 && (
              <Button
                size="sm"
                variant="outline"
                onClick={() => setFamilyEconomicsOpen((v) => !v)}
                className="h-6 border-emerald-500/40 px-2 text-[10px] text-emerald-300 cursor-pointer"
              >
                {familyEconomicsOpen ? "Hide Unit Economics" : "Unit Economics"}
              </Button>
            )}
          </div>
          {familyEconomicsOpen && (project.product_family.economics?.length ?? 0) > 0 && (
            <div className="grid grid-cols-1 gap-1.5 border-t border-white/10 pt-2 text-[11px] sm:grid-cols-3">
              {project.product_family.economics?.map((row, idx) => (
                <div key={`${row.sku}_${idx}`} className="rounded-lg border border-white/10 bg-slate-900/70 p-2">
                  <div className="font-semibold text-white">{row.sku}</div>
                  <div className="font-mono text-[10px] text-emerald-300">
                    Retail {row.target_retail} · COGS {row.est_cogs} · {row.gross_margin}
                  </div>
                  <div className="text-[10px] text-slate-400">{row.strategic_role}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {(busy || error || notice) && (
        <div
          className={cn(
            "flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs",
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

      {/* Pro Full-Viewport Dockable, Floating & Resizable Canvas Workspace */}
      <div
        ref={workspaceRef}
        className={cn(
          "relative flex min-h-0 gap-1.5 overflow-hidden rounded-xl border border-white/10 bg-[#04070f] p-2",
          workspaceLayout.canvasMaximized
            ? "fixed inset-0 z-40 h-screen rounded-none border-none"
            : workspaceLayout.headerCompact
              ? "h-[calc(100vh-5.5rem)] min-h-[640px]"
              : "h-[calc(100vh-11rem)] min-h-[620px]"
        )}
      >
        {/* LEFT DOCK COLUMN(S) */}
        {leftDockedPanels.map((panelId) => (
          <React.Fragment key={`left_${panelId}`}>
            <div
              style={{ width: `${workspaceLayout.panels[panelId].dockedSizePx}px` }}
              className="hidden h-full min-h-0 shrink-0 lg:flex"
            >
              {renderPanelWindow(panelId)}
            </div>
            <SplitResizeHandle
              orientation="vertical"
              title="Drag to resize left dock width"
              onDragDeltaPx={(delta) =>
                setWorkspaceLayout((prev) =>
                  resizeDockedPanel(prev, panelId, prev.panels[panelId].dockedSizePx + delta)
                )
              }
            />
          </React.Fragment>
        ))}

        {/* CENTER: EXPANDING CANVAS VIEWPORT + OPTIONAL BOTTOM DOCK */}
        <div className="flex h-full min-h-0 min-w-0 flex-1 flex-col gap-1.5">
          {/* Canvas Card (Header Controls + Expanding 3D/2D Viewport + Quick Trigger Strip) */}
          <Card className="flex min-h-0 flex-1 flex-col overflow-hidden border-white/10 bg-slate-950/90">
            <CardHeader className="shrink-0 space-y-1.5 border-b border-white/10 px-3 py-2">
              {/* Row 1: View Switcher + Layout Presets + Undo/Redo + Camera & Maximize */}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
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

                  {/* Workspace Layout Presets */}
                  <div className="hidden items-center gap-0.5 rounded-md border border-white/10 bg-slate-900 p-0.5 font-mono text-[10px] sm:flex">
                    <Layout className="mx-1 h-3 w-3 text-cyan-400" />
                    {(
                      [
                        { id: "split_studio", label: "Split" },
                        { id: "canvas_focus", label: "Focus" },
                        { id: "floating_hud", label: "Float" },
                      ] as Array<{ id: WorkspaceLayoutPresetId; label: string }>
                    ).map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => applyLayoutPreset(p.id)}
                        className={cn(
                          "rounded px-1.5 py-0.5 transition cursor-pointer",
                          workspaceLayout.preset === p.id && !workspaceLayout.canvasMaximized
                            ? "bg-cyan-600 text-white"
                            : "text-slate-400 hover:text-white"
                        )}
                      >
                        {p.label}
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => applyLayoutPreset("split_studio")}
                      title="Reset panel sizes and dock positions"
                      className="rounded px-1.5 py-0.5 text-slate-400 hover:text-amber-300 cursor-pointer"
                    >
                      Reset
                    </button>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-1">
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
                    className="h-6 px-1.5 text-cyan-300 cursor-pointer"
                  >
                    {simAudioOn ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5 text-slate-500" />}
                  </Button>
                  {viewMode !== "schematic" && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => canvasRef.current?.fitView()}
                      title="Reset & Fit Board View"
                      className="h-6 border-cyan-500/40 px-2 font-mono text-[10px] text-cyan-200 cursor-pointer"
                    >
                      Fit
                    </Button>
                  )}
                  <Button
                    size="sm"
                    variant={workspaceLayout.canvasMaximized ? "default" : "outline"}
                    onClick={() => setWorkspaceLayout((prev) => toggleCanvasMaximized(prev))}
                    title="Maximize / Restore Full-Screen Canvas (Shortcut: F / Esc)"
                    className={cn(
                      "h-6 gap-1 px-2 font-mono text-[10px] cursor-pointer",
                      workspaceLayout.canvasMaximized
                        ? "bg-eigenia-orange text-black hover:bg-eigenia-orange/90"
                        : "border-white/15 text-slate-200 hover:text-white"
                    )}
                  >
                    {workspaceLayout.canvasMaximized ? (
                      <>
                        <Minimize2 className="h-3 w-3" /> Restore (Esc)
                      </>
                    ) : (
                      <>
                        <Maximize2 className="h-3 w-3" /> Max Canvas (F)
                      </>
                    )}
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
                    <button
                      type="button"
                      onClick={() => {
                        setCaliperMode((v) => {
                          if (v) setCaliperMeasurement(null);
                          return !v;
                        });
                      }}
                      title="Toggle 3D Caliper Measure Tool (Shortcut: I)"
                      className={cn(
                        "flex items-center gap-1 rounded border px-2 py-0.5 uppercase transition cursor-pointer",
                        caliperMode
                          ? "border-cyan-400 bg-cyan-500/20 text-cyan-200"
                          : "border-white/10 text-eigenia-muted hover:text-white"
                      )}
                    >
                      <Ruler className="h-3 w-3" />
                      Caliper (I)
                    </button>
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
                          "rounded border px-1.5 py-0.5 transition cursor-pointer",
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

            <CardContent className="flex min-h-0 flex-1 flex-col p-0">
              {viewMode === "schematic" ? (
                <div className="min-h-0 flex-1">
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
                </div>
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
                    "relative min-h-[340px] flex-1 w-full bg-[#050914] transition-all",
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
                    caliperMode={caliperMode}
                    onCaliperChange={(m) => setCaliperMeasurement(m)}
                    onSelectPin={(pid) => setSelectedPinId(pid)}
                    onSelectAttachment={(id) => setSelectedAttachmentId(id)}
                    onMoveAttachment={(id, pos, rot) => void handleMoveAttachment(id, pos, rot)}
                    onSelectCadFeature={(id) => setSelectedCadFeatureId(id)}
                    onMoveCadFeature={(id, pos) => handleMoveCadFeature(id, pos)}
                    onVirtualTrigger={handleVirtualTrigger}
                  />

                  {/* Floating Inline HUD Overlay: Caliper & Live Collision / Stale Alerts */}
                  <div className="pointer-events-none absolute left-2.5 right-2.5 top-2.5 z-10 flex flex-wrap items-start justify-between gap-2">
                    {caliperMode && (
                      <div className="pointer-events-auto flex items-center gap-2 rounded-full border border-cyan-400/50 bg-slate-950/85 px-3 py-1 font-mono text-[11px] text-cyan-100 shadow-lg backdrop-blur-md">
                        <Ruler className="h-3.5 w-3.5 shrink-0 text-cyan-400" />
                        {caliperMeasurement ? (
                          <span>
                            Dist: <b>{caliperMeasurement.distMm.toFixed(1)} mm</b> · ΔX{" "}
                            {caliperMeasurement.dxMm.toFixed(1)} · ΔY {caliperMeasurement.dyMm.toFixed(1)} · ΔZ{" "}
                            {caliperMeasurement.dzMm.toFixed(1)}
                          </span>
                        ) : (
                          <span className="text-cyan-200/90">Caliper active — click 2 surfaces to measure</span>
                        )}
                        <button
                          type="button"
                          onClick={() => {
                            setCaliperMeasurement(null);
                            setCaliperMode(false);
                          }}
                          className="ml-1 rounded-full border border-white/15 bg-white/5 px-1.5 py-0.5 text-[10px] text-slate-300 hover:bg-white/15 hover:text-white cursor-pointer"
                          title="Clear measurement & exit Caliper"
                        >
                          <span className="flex items-center gap-0.5">
                            <X className="h-2.5 w-2.5" /> Clear
                          </span>
                        </button>
                      </div>
                    )}

                    {((collisionReport && !collisionReport.ok) || isStaleEnclosure) && (
                      <div className="pointer-events-auto ml-auto flex flex-wrap items-center gap-1.5">
                        {collisionReport && !collisionReport.ok && (
                          <div className="flex items-center gap-2 rounded-full border border-rose-500/60 bg-rose-950/85 px-3 py-1 font-mono text-[10px] text-rose-100 shadow-lg backdrop-blur-md">
                            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-rose-400" />
                            <span>
                              {collisionReport.collision_count} Collision(s) ({collisionReport.total_overlap_mm3} mm³)
                            </span>
                            <Button
                              size="sm"
                              variant="secondary"
                              disabled={busy === "auto_clear"}
                              onClick={() => void handleAutoClearCollisions()}
                              className="h-5 rounded-full bg-rose-600 px-2 font-mono text-[10px] text-white hover:bg-rose-500 cursor-pointer"
                            >
                              {busy === "auto_clear" ? "Carving..." : "Auto-Clear"}
                            </Button>
                          </div>
                        )}
                        {isStaleEnclosure && (
                          <div className="flex items-center gap-2 rounded-full border border-amber-500/60 bg-amber-950/85 px-3 py-1 font-mono text-[10px] text-amber-100 shadow-lg backdrop-blur-md">
                            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-400" />
                            <span>Enclosure out of sync with parts</span>
                            <Button
                              size="sm"
                              variant="sky"
                              disabled={busy === "procase"}
                              onClick={() => void handleBuildProCase()}
                              className="h-5 rounded-full px-2 font-mono text-[10px] cursor-pointer"
                            >
                              {busy === "procase" ? "Building..." : "Rebuild Case"}
                            </Button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>

                  {selectedAttachmentId &&
                    (() => {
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
                        <div className="absolute bottom-2 left-2 right-2 z-20 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-eigenia-sky/50 bg-slate-950/90 px-2.5 py-1.5 font-mono text-[10px] backdrop-blur">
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

                  {isShowcaseLens && (
                    <div className="absolute bottom-4 left-1/2 z-20 flex -translate-x-1/2 items-center gap-1.5 rounded-full border border-white/15 bg-slate-950/90 px-3 py-1.5 shadow-2xl backdrop-blur">
                      {(
                        [
                          { id: "solid", label: "Finished" },
                          { id: "translucent", label: "See-through" },
                          { id: "wireframe", label: "Wireframe" },
                        ] as const
                      ).map((modeOpt) => (
                        <button
                          key={modeOpt.id}
                          type="button"
                          onClick={() => setRenderMode(modeOpt.id)}
                          className={cn(
                            "rounded-full px-2.5 py-1 text-xs font-medium transition cursor-pointer",
                            renderMode === modeOpt.id
                              ? "bg-orange-500 text-black font-semibold"
                              : "text-slate-300 hover:text-white"
                          )}
                        >
                          {modeOpt.label}
                        </button>
                      ))}
                      <div className="mx-1 h-4 w-px bg-white/15" />
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => setStudioLens("workbench")}
                        className="h-7 rounded-full px-2.5 text-xs text-cyan-300 hover:bg-white/10 hover:text-white cursor-pointer"
                      >
                        Edit in Workbench
                      </Button>
                    </div>
                  )}
                </div>
              )}

              {/* Minimized / Hidden Panels Pill Bar — accessible across 3D, Schematic, CAD & Plate views */}
              {minimizedPanels.length > 0 && (
                <div className="flex shrink-0 flex-wrap items-center gap-1.5 border-t border-white/10 bg-slate-950/95 px-3 py-1.5 font-mono text-[10px]">
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    Panels:
                  </span>
                  {minimizedPanels.map((pid) => {
                    const label =
                      pid === "parts"
                        ? `Parts (${project.attachments.length})`
                        : pid === "copilot"
                          ? "AI Co-Pilot & Code"
                          : "CAD / Sim / Pack";
                    return (
                      <div
                        key={`pill_${pid}`}
                        className="flex items-center gap-1 rounded-full border border-cyan-500/40 bg-slate-900 px-2.5 py-0.5 text-slate-100"
                      >
                        <button
                          type="button"
                          onClick={() => {
                            if (workspaceLayout.canvasMaximized) {
                              handlePanelModeChange(pid, "floating");
                            } else {
                              handlePanelModeChange(pid, "docked");
                            }
                          }}
                          title={
                            workspaceLayout.canvasMaximized
                              ? `Open ${label} as floating panel`
                              : `Restore ${label} dock`
                          }
                          className="font-semibold text-cyan-200 hover:text-white cursor-pointer"
                        >
                          + {label}
                        </button>
                        <button
                          type="button"
                          onClick={() => handlePanelModeChange(pid, "floating")}
                          title={`Float ${label} over canvas`}
                          className="text-slate-400 hover:text-cyan-300 cursor-pointer"
                        >
                          <ExternalLink className="h-3 w-3" />
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Compact Virtual Event Quick Strip — always visible in Physical 3D mode */}
              {viewMode === "physical" && (
                <div className="shrink-0 space-y-1 border-t border-white/10 bg-slate-900/70 px-3 py-1.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                      Test in 3D:
                    </span>
                    {(
                      [
                        { id: "button_a", label: "Btn A" },
                        { id: "button_b", label: "Btn B" },
                        { id: "logo_touch", label: "Logo" },
                        { id: "lift", label: "Lift Up" },
                        { id: "shake", label: "Shake" },
                        { id: "touch_pad", label: "Touch" },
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
                    <span className="ml-auto truncate font-mono text-[10px] text-cyan-200">{simLastEvent}</span>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {studioLens === "paired_duo" && (
            <div className="shrink-0 pt-2">
              <PairedDuoStagePanel
                project={project}
                allProjects={projects}
                onSwitchProject={(pid) => {
                  const found = projects.find((p) => p.id === pid);
                  if (found) {
                    setProject(found);
                    setCodeDraft(found.code);
                  }
                }}
                onExportEnvelope={() => void handleExportEnvelopeV2()}
              />
            </div>
          )}

          {/* BOTTOM DOCK (CAD / SIM / CODE / PACK WORKBENCH) */}
          {bottomWorkbenchDocked && (
            <>
              <SplitResizeHandle
                orientation="horizontal"
                title="Drag to resize bottom workbench height"
                onDragDeltaPx={(delta) =>
                  setWorkspaceLayout((prev) =>
                    resizeDockedPanel(
                      prev,
                      "workbench",
                      prev.panels.workbench.dockedSizePx - delta
                    )
                  )
                }
              />
              <div
                style={{ height: `${workspaceLayout.panels.workbench.dockedSizePx}px` }}
                className="flex min-h-0 shrink-0"
              >
                {renderPanelWindow("workbench")}
              </div>
            </>
          )}
        </div>

        {/* RIGHT DOCK COLUMN(S) */}
        {rightDockedPanels.map((panelId) => (
          <React.Fragment key={`right_${panelId}`}>
            <SplitResizeHandle
              orientation="vertical"
              title="Drag to resize right dock width"
              onDragDeltaPx={(delta) =>
                setWorkspaceLayout((prev) =>
                  resizeDockedPanel(prev, panelId, prev.panels[panelId].dockedSizePx - delta)
                )
              }
            />
            <div
              style={{ width: `${workspaceLayout.panels[panelId].dockedSizePx}px` }}
              className="hidden h-full min-h-0 shrink-0 lg:flex"
            >
              {renderPanelWindow(panelId)}
            </div>
          </React.Fragment>
        ))}

        {/* FLOATING & MAXIMIZED PANEL OVERLAYS */}
        {floatingOrMaxPanels.map((panelId) => renderPanelWindow(panelId))}
      </div>
      <StepUpApprovalModal
        request={pendingApproval}
        onDeny={() => setPendingApproval(null)}
        onApprove={(reason) =>
          void approvePendingLease(reason, {
            view_mode: viewMode,
            render_mode: renderMode,
            selected_attachment_id: selectedAttachmentId,
          })
        }
      />

      {/* New Hardware Basis Project Modal */}
      {newProjOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm">
          <div className="w-full max-w-2xl space-y-4 rounded-2xl border border-white/15 bg-slate-950 p-5 text-slate-100 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="flex items-center gap-2 text-sm font-semibold">
                <Sparkles className="h-4 w-4 text-amber-400" /> New Hardware Lab Prototype Project
              </h3>
              <span className="text-[11px] text-slate-400">Choose your hardware starting basis</span>
            </div>

            <div className="space-y-1">
              <label className="text-[11px] font-medium text-slate-300">Project Name</label>
              <Input
                value={newProjName}
                onChange={(e) => setNewProjName(e.target.value)}
                placeholder="Project name"
                className="h-9 bg-slate-900 text-xs"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-[11px] font-medium text-slate-300">
                Hardware Starting Basis ({boardOptions.length} Profiles)
              </label>
              <div className="grid max-h-72 grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2">
                {boardOptions.map((b) => {
                  const selected = newProjBoardId === b.id;
                  const dims = b.dimensions_mm ? `${b.dimensions_mm[0]}×${b.dimensions_mm[1]} mm` : "";
                  return (
                    <button
                      key={b.id}
                      type="button"
                      onClick={() => setNewProjBoardId(b.id)}
                      className={cn(
                        "flex flex-col gap-1 rounded-xl border p-3 text-left transition-all cursor-pointer",
                        selected
                          ? "border-cyan-400 bg-cyan-950/50 ring-1 ring-cyan-400/60"
                          : "border-white/10 bg-slate-900/70 hover:border-white/25"
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-white">{b.name}</span>
                        {b.category && (
                          <Badge variant={selected ? "sky" : "neutral"} className="text-[9px]">
                            {b.category}
                          </Badge>
                        )}
                      </div>
                      <p className="text-[10px] text-slate-400">{b.mcu}</p>
                      <div className="flex flex-wrap items-center gap-1.5 pt-0.5 text-[10px] text-slate-300">
                        <span className="rounded bg-slate-800 px-1.5 py-0.5 text-cyan-300">{b.language}</span>
                        {dims && <span className="rounded bg-slate-800 px-1.5 py-0.5">{dims}</span>}
                        {b.in_stock && (
                          <span className="rounded bg-emerald-950/90 px-1.5 py-0.5 text-emerald-300 border border-emerald-500/30">
                            On hand{b.on_hand_qty && b.on_hand_qty > 1 ? ` ×${b.on_hand_qty}` : ""}
                          </span>
                        )}
                        {!b.in_stock && b.order_status && (
                          <span className="rounded bg-amber-950/90 px-1.5 py-0.5 text-amber-300 border border-amber-500/30">
                            {b.order_status}
                          </span>
                        )}
                        {b.wireless?.[0] && (
                          <span className="rounded bg-slate-800 px-1.5 py-0.5 text-emerald-300">
                            {b.wireless.slice(0, 2).join(" / ")}
                          </span>
                        )}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex justify-end gap-2">
              <Button variant="ghost" size="sm" onClick={() => setNewProjOpen(false)} className="cursor-pointer">
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={async () => {
                  const res = await createMicrobitProject({
                    name: newProjName.trim() || "Hardware Prototype",
                    board_id: newProjBoardId,
                  });
                  setNewProjOpen(false);
                  const firstPin = catalog.boards?.[newProjBoardId]?.pins?.[0]?.id;
                  if (firstPin) setSelectedPinId(firstPin);
                  await hydrate(res.project.id);
                  setNotice(`Created '${res.project.name}' on ${catalog.boards?.[newProjBoardId]?.short_name || newProjBoardId}!`);
                }}
                className="bg-cyan-600 text-white hover:bg-cyan-500 cursor-pointer"
              >
                Create Project
              </Button>
            </div>
          </div>
        </div>
      )}

      <DesignFileImportModal
        open={importDesignOpen}
        initialBlueprint={importInitialBlueprint}
        boards={boardOptions}
        onClose={() => {
          setImportDesignOpen(false);
          setImportInitialBlueprint(null);
        }}
        onBuilt={(createdProjects, nextAccessories, summary) => {
          if (nextAccessories.length) {
            setCatalog((prev) => (prev ? { ...prev, accessories: nextAccessories } : prev));
          }
          setPendingDesignBlueprint(null);
          if (createdProjects[0]) {
            void hydrate(createdProjects[0].id);
          } else {
            void hydrate();
          }
          setNotice(summary);
        }}
      />
    </div>
  );
}
