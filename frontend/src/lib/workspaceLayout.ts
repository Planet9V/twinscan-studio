/**
 * Pure state engine and board-aware 3D camera presets for the Hardware & CAD Lab workspace.
 * Zero DOM or React dependencies so layout math, clamping, and presets can be verified directly
 * with Node's native test runner as well as bundled into Next.js.
 */

import type { BoardId } from "./microbitApi";

export type WorkspacePanelId = "parts" | "copilot" | "workbench";
export type PanelWindowMode = "docked" | "floating" | "minimized" | "maximized";
export type PanelDockSide = "left" | "right" | "bottom";
export type WorkspaceLayoutPresetId = "split_studio" | "canvas_focus" | "floating_hud";
export type CameraViewKind = "iso" | "top" | "front" | "back";

export interface FloatingRect {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface ViewportBounds {
  containerWidth: number;
  containerHeight: number;
}

export interface PanelLayoutState {
  id: WorkspacePanelId;
  mode: PanelWindowMode;
  dockSide: PanelDockSide;
  dockedSizePx: number;
  floatingRect: FloatingRect;
  zIndex: number;
}

export interface HardwareWorkspaceLayout {
  version: 1;
  preset: WorkspaceLayoutPresetId;
  canvasMaximized: boolean;
  headerCompact: boolean;
  activeZ: number;
  panels: Record<WorkspacePanelId, PanelLayoutState>;
}

export interface CameraViewPreset {
  position: [number, number, number];
  target: [number, number, number];
  minDistance: number;
  maxDistance: number;
}

export const WORKSPACE_LAYOUT_STORAGE_KEY = "twinscan.hwlab.workspace.layout.v1";

export const DOCK_BOUNDS = {
  side: { min: 240, max: 560 },
  bottom: { min: 180, max: 560 },
} as const;

export const FLOATING_BOUNDS = {
  minWidth: 260,
  minHeight: 220,
  headerGrabMarginPx: 48,
} as const;

function clonePanel(panel: PanelLayoutState): PanelLayoutState {
  return {
    ...panel,
    floatingRect: { ...panel.floatingRect },
  };
}

function cloneLayout(layout: HardwareWorkspaceLayout): HardwareWorkspaceLayout {
  return {
    ...layout,
    panels: {
      parts: clonePanel(layout.panels.parts),
      copilot: clonePanel(layout.panels.copilot),
      workbench: clonePanel(layout.panels.workbench),
    },
  };
}

function clamp(val: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, val));
}

/**
 * Create a clean default Hardware & CAD Lab workspace layout for a preset.
 */
export function createDefaultWorkspaceLayout(
  preset: WorkspaceLayoutPresetId = "split_studio"
): HardwareWorkspaceLayout {
  const basePanels: Record<WorkspacePanelId, PanelLayoutState> = {
    parts: {
      id: "parts",
      mode: "docked",
      dockSide: "left",
      dockedSizePx: 280,
      floatingRect: { x: 16, y: 16, width: 320, height: 460 },
      zIndex: 20,
    },
    copilot: {
      id: "copilot",
      mode: "docked",
      dockSide: "right",
      dockedSizePx: 320,
      floatingRect: { x: 640, y: 16, width: 360, height: 500 },
      zIndex: 21,
    },
    workbench: {
      id: "workbench",
      mode: "minimized",
      dockSide: "bottom",
      dockedSizePx: 240,
      floatingRect: { x: 120, y: 260, width: 680, height: 320 },
      zIndex: 22,
    },
  };

  if (preset === "canvas_focus") {
    basePanels.parts.mode = "minimized";
    basePanels.copilot.mode = "minimized";
    basePanels.workbench.mode = "minimized";
    return {
      version: 1,
      preset,
      canvasMaximized: false,
      headerCompact: true,
      activeZ: 22,
      panels: basePanels,
    };
  }

  if (preset === "floating_hud") {
    basePanels.parts.mode = "floating";
    basePanels.copilot.mode = "floating";
    basePanels.workbench.mode = "minimized";
    return {
      version: 1,
      preset,
      canvasMaximized: false,
      headerCompact: true,
      activeZ: 22,
      panels: basePanels,
    };
  }

  return {
    version: 1,
    preset: "split_studio",
    canvasMaximized: false,
    headerCompact: false,
    activeZ: 22,
    panels: basePanels,
  };
}

/**
 * Transition a panel between docked, floating, minimized, or maximized modes.
 * Maximizing one panel automatically exits canvasMaximized and restores any prior maximized panel to docked.
 */
export function setPanelMode(
  layout: HardwareWorkspaceLayout,
  panelId: WorkspacePanelId,
  nextMode: PanelWindowMode
): HardwareWorkspaceLayout {
  const next = cloneLayout(layout);
  const target = next.panels[panelId];
  if (!target) return next;

  if (nextMode === "maximized") {
    for (const id of ["parts", "copilot", "workbench"] as const) {
      if (id !== panelId && next.panels[id].mode === "maximized") {
        next.panels[id].mode = "docked";
      }
    }
    next.canvasMaximized = false;
  }

  target.mode = nextMode;
  if (nextMode === "floating" || nextMode === "maximized") {
    next.activeZ += 1;
    target.zIndex = next.activeZ;
  }
  return next;
}

/**
 * Toggle full-viewport canvas focus mode, clearing any maximized individual panel.
 */
export function toggleCanvasMaximized(layout: HardwareWorkspaceLayout): HardwareWorkspaceLayout {
  const next = cloneLayout(layout);
  const nextVal = !next.canvasMaximized;
  next.canvasMaximized = nextVal;
  if (nextVal) {
    for (const id of ["parts", "copilot", "workbench"] as const) {
      if (next.panels[id].mode === "maximized") {
        next.panels[id].mode = "docked";
      }
    }
  }
  return next;
}

/**
 * Restore from canvas maximization or any maximized individual panel back to normal workspace view.
 */
export function restoreMaximized(layout: HardwareWorkspaceLayout): HardwareWorkspaceLayout {
  const next = cloneLayout(layout);
  next.canvasMaximized = false;
  for (const id of ["parts", "copilot", "workbench"] as const) {
    if (next.panels[id].mode === "maximized") {
      next.panels[id].mode = "docked";
    }
  }
  return next;
}

/**
 * Swap side-dock panels ("parts" / "copilot") between left and right docks.
 */
export function swapPanelDockSide(
  layout: HardwareWorkspaceLayout,
  panelId: WorkspacePanelId
): HardwareWorkspaceLayout {
  const next = cloneLayout(layout);
  if (panelId === "workbench") {
    next.panels.workbench.dockSide = "bottom";
    next.panels.workbench.mode = "docked";
    return next;
  }
  const target = next.panels[panelId];
  target.dockSide = target.dockSide === "left" ? "right" : "left";
  if (target.mode === "floating" || target.mode === "minimized") {
    target.mode = "docked";
  }
  return next;
}

/**
 * Resize a docked panel along its primary split axis while enforcing min/max bounds.
 */
export function resizeDockedPanel(
  layout: HardwareWorkspaceLayout,
  panelId: WorkspacePanelId,
  nextSizePx: number
): HardwareWorkspaceLayout {
  const next = cloneLayout(layout);
  const panel = next.panels[panelId];
  const bounds = panelId === "workbench" ? DOCK_BOUNDS.bottom : DOCK_BOUNDS.side;
  panel.dockedSizePx = Math.round(clamp(nextSizePx, bounds.min, bounds.max));
  return next;
}

/**
 * Bump a floating panel above sibling overlays cleanly.
 */
export function bringPanelToFront(
  layout: HardwareWorkspaceLayout,
  panelId: WorkspacePanelId
): HardwareWorkspaceLayout {
  const next = cloneLayout(layout);
  next.activeZ += 1;
  next.panels[panelId].zIndex = next.activeZ;
  return next;
}

/**
 * Move a floating panel while keeping at least the header grab margin visible inside viewport bounds.
 */
export function moveFloatingPanel(
  layout: HardwareWorkspaceLayout,
  panelId: WorkspacePanelId,
  x: number,
  y: number,
  bounds: ViewportBounds
): HardwareWorkspaceLayout {
  const next = bringPanelToFront(layout, panelId);
  const panel = next.panels[panelId];
  const maxX = Math.max(0, bounds.containerWidth - FLOATING_BOUNDS.headerGrabMarginPx);
  const maxY = Math.max(0, bounds.containerHeight - FLOATING_BOUNDS.headerGrabMarginPx);
  panel.floatingRect.x = Math.round(clamp(x, 0, maxX));
  panel.floatingRect.y = Math.round(clamp(y, 0, maxY));
  return next;
}

/**
 * Resize a floating panel within minimum dimensions and viewport bounds.
 */
export function resizeFloatingPanel(
  layout: HardwareWorkspaceLayout,
  panelId: WorkspacePanelId,
  width: number,
  height: number,
  bounds: ViewportBounds
): HardwareWorkspaceLayout {
  const next = bringPanelToFront(layout, panelId);
  const panel = next.panels[panelId];
  const maxWidth = Math.max(FLOATING_BOUNDS.minWidth, bounds.containerWidth - panel.floatingRect.x);
  const maxHeight = Math.max(FLOATING_BOUNDS.minHeight, bounds.containerHeight - panel.floatingRect.y);
  panel.floatingRect.width = Math.round(clamp(width, FLOATING_BOUNDS.minWidth, maxWidth));
  panel.floatingRect.height = Math.round(clamp(height, FLOATING_BOUNDS.minHeight, maxHeight));
  return next;
}

/**
 * Serialize workspace layout safely for browser storage.
 */
export function serializeWorkspaceLayout(layout: HardwareWorkspaceLayout): string {
  return JSON.stringify(layout);
}

/**
 * Deserialize workspace layout with strict schema validation and safe default fallback.
 */
export function deserializeWorkspaceLayout(raw: string | null | undefined): HardwareWorkspaceLayout {
  if (!raw) return createDefaultWorkspaceLayout("split_studio");
  try {
    const parsed = JSON.parse(raw) as Partial<HardwareWorkspaceLayout>;
    if (!parsed || parsed.version !== 1 || !parsed.panels) {
      return createDefaultWorkspaceLayout("split_studio");
    }
    const base = createDefaultWorkspaceLayout("split_studio");
    for (const id of ["parts", "copilot", "workbench"] as const) {
      const candidate = parsed.panels[id];
      if (!candidate || typeof candidate.dockedSizePx !== "number") {
        return createDefaultWorkspaceLayout("split_studio");
      }
      const dockLimit = id === "workbench" ? DOCK_BOUNDS.bottom : DOCK_BOUNDS.side;
      base.panels[id] = {
        id,
        mode:
          candidate.mode === "docked" ||
          candidate.mode === "floating" ||
          candidate.mode === "minimized" ||
          candidate.mode === "maximized"
            ? candidate.mode
            : base.panels[id].mode,
        dockSide:
          id === "workbench"
            ? "bottom"
            : candidate.dockSide === "left" || candidate.dockSide === "right"
              ? candidate.dockSide
              : base.panels[id].dockSide,
        dockedSizePx: Math.round(clamp(candidate.dockedSizePx, dockLimit.min, dockLimit.max)),
        floatingRect: {
          x: Math.max(0, Math.round(candidate.floatingRect?.x ?? base.panels[id].floatingRect.x)),
          y: Math.max(0, Math.round(candidate.floatingRect?.y ?? base.panels[id].floatingRect.y)),
          width: Math.max(
            FLOATING_BOUNDS.minWidth,
            Math.round(candidate.floatingRect?.width ?? base.panels[id].floatingRect.width)
          ),
          height: Math.max(
            FLOATING_BOUNDS.minHeight,
            Math.round(candidate.floatingRect?.height ?? base.panels[id].floatingRect.height)
          ),
        },
        zIndex: typeof candidate.zIndex === "number" ? candidate.zIndex : base.panels[id].zIndex,
      };
    }
    base.preset =
      parsed.preset === "canvas_focus" || parsed.preset === "floating_hud" ? parsed.preset : "split_studio";
    base.canvasMaximized = Boolean(parsed.canvasMaximized);
    base.headerCompact = Boolean(parsed.headerCompact);
    base.activeZ = typeof parsed.activeZ === "number" && parsed.activeZ >= 20 ? parsed.activeZ : 24;
    return base;
  } catch {
    return createDefaultWorkspaceLayout("split_studio");
  }
}

/**
 * Compute board-scale-aware 3D camera presets so compact boards like XIAO MG24 (21x17.8 mm)
 * frame up close while large assemblies like PuppyPi Pro have roomy zoom headroom.
 */
export function computeBoardCameraPreset(
  boardId: BoardId,
  view: CameraViewKind = "iso"
): CameraViewPreset {
  const scaleConfig: Record<
    BoardId,
    { dist: number; targetZ: number; minDistance: number; maxDistance: number }
  > = {
    xiao_esp32s3: { dist: 0.56, targetZ: 0.25, minDistance: 1.2, maxDistance: 30 },
    xiao_esp32s3_sense: { dist: 0.56, targetZ: 0.25, minDistance: 1.2, maxDistance: 30 },
    xiao_mg24_sense: { dist: 0.5, targetZ: 0.2, minDistance: 1.2, maxDistance: 30 },
    xiao_nrf52840: { dist: 0.5, targetZ: 0.2, minDistance: 1.2, maxDistance: 30 },
    esp32_cam_ov2640: { dist: 0.72, targetZ: 0.35, minDistance: 1.3, maxDistance: 34 },
    microbit_v2: { dist: 0.88, targetZ: 0.65, minDistance: 1.5, maxDistance: 40 },
    rpi_zero2w: { dist: 0.96, targetZ: 0.55, minDistance: 1.8, maxDistance: 45 },
    rpi5_16gb: { dist: 1.24, targetZ: 0.7, minDistance: 2.0, maxDistance: 55 },
    rpi4_8gb: { dist: 1.24, targetZ: 0.7, minDistance: 2.0, maxDistance: 55 },
    universal_pi: { dist: 1.24, targetZ: 0.7, minDistance: 2.0, maxDistance: 55 },
    puppypi_pro: { dist: 1.65, targetZ: 0.4, minDistance: 2.5, maxDistance: 65 },
  };

  const cfg = scaleConfig[boardId] || scaleConfig.microbit_v2;
  const k = cfg.dist;
  const target: [number, number, number] = [0, 0.2, cfg.targetZ];

  if (view === "top") {
    return {
      position: [0, Math.round(12.2 * k * 100) / 100, 0.01],
      target,
      minDistance: cfg.minDistance,
      maxDistance: cfg.maxDistance,
    };
  }
  if (view === "front") {
    return {
      position: [0, Math.round(4.1 * k * 100) / 100, Math.round(10.0 * k * 100) / 100],
      target,
      minDistance: cfg.minDistance,
      maxDistance: cfg.maxDistance,
    };
  }
  if (view === "back") {
    return {
      position: [0, Math.round(4.1 * k * 100) / 100, Math.round(-10.0 * k * 100) / 100],
      target,
      minDistance: cfg.minDistance,
      maxDistance: cfg.maxDistance,
    };
  }
  return {
    position: [
      Math.round(5.6 * k * 100) / 100,
      Math.round(6.4 * k * 100) / 100,
      Math.round(7.2 * k * 100) / 100,
    ],
    target,
    minDistance: cfg.minDistance,
    maxDistance: cfg.maxDistance,
  };
}
