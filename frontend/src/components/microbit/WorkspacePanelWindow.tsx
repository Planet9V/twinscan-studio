"use client";

import React from "react";
import {
  ArrowLeftRight,
  ExternalLink,
  GripHorizontal,
  Maximize2,
  Minimize2,
  PanelBottom,
  PanelLeft,
  PanelRight,
  RotateCcw,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type {
  PanelLayoutState,
  PanelWindowMode,
  ViewportBounds,
  WorkspacePanelId,
} from "@/lib/workspaceLayout";

interface WorkspacePanelWindowProps {
  panelId: WorkspacePanelId;
  title: string;
  subtitle?: string;
  icon?: React.ReactNode;
  badge?: string;
  state: PanelLayoutState;
  containerRef: React.RefObject<HTMLDivElement | null>;
  canSwapSide?: boolean;
  headerActions?: React.ReactNode;
  onModeChange: (panelId: WorkspacePanelId, mode: PanelWindowMode) => void;
  onSwapSide?: (panelId: WorkspacePanelId) => void;
  onMoveFloating: (panelId: WorkspacePanelId, x: number, y: number, bounds: ViewportBounds) => void;
  onResizeFloating: (
    panelId: WorkspacePanelId,
    width: number,
    height: number,
    bounds: ViewportBounds
  ) => void;
  onFocus?: (panelId: WorkspacePanelId) => void;
  children: React.ReactNode;
}

function getBounds(containerRef: React.RefObject<HTMLDivElement | null>): ViewportBounds {
  const rect = containerRef.current?.getBoundingClientRect();
  return {
    containerWidth: Math.max(400, Math.round(rect?.width ?? 1200)),
    containerHeight: Math.max(320, Math.round(rect?.height ?? 720)),
  };
}

/**
 * Reusable Docked / Floating / Maximized window chrome for Hardware & CAD Lab panels.
 */
export function WorkspacePanelWindow({
  panelId,
  title,
  subtitle,
  icon,
  badge,
  state,
  containerRef,
  canSwapSide = false,
  headerActions,
  onModeChange,
  onSwapSide,
  onMoveFloating,
  onResizeFloating,
  onFocus,
  children,
}: WorkspacePanelWindowProps): React.JSX.Element {
  const isFloating = state.mode === "floating";
  const isMaximized = state.mode === "maximized";

  const handleTitlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!isFloating) return;
    if ((e.target as HTMLElement).closest("button")) return;
    e.stopPropagation();
    e.preventDefault();
    onFocus?.(panelId);

    const startX = e.clientX;
    const startY = e.clientY;
    const origX = state.floatingRect.x;
    const origY = state.floatingRect.y;

    const onMove = (ev: PointerEvent) => {
      onMoveFloating(panelId, origX + (ev.clientX - startX), origY + (ev.clientY - startY), getBounds(containerRef));
    };
    const onUp = () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  };

  const handleCornerResizeDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!isFloating) return;
    e.stopPropagation();
    e.preventDefault();
    onFocus?.(panelId);

    const startX = e.clientX;
    const startY = e.clientY;
    const origW = state.floatingRect.width;
    const origH = state.floatingRect.height;

    const onMove = (ev: PointerEvent) => {
      onResizeFloating(
        panelId,
        origW + (ev.clientX - startX),
        origH + (ev.clientY - startY),
        getBounds(containerRef)
      );
    };
    const onUp = () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  };

  const dockIcon =
    state.dockSide === "left" ? (
      <PanelLeft className="h-3 w-3" />
    ) : state.dockSide === "right" ? (
      <PanelRight className="h-3 w-3" />
    ) : (
      <PanelBottom className="h-3 w-3" />
    );

  const containerStyle: React.CSSProperties | undefined = isFloating
    ? {
        left: `${state.floatingRect.x}px`,
        top: `${state.floatingRect.y}px`,
        width: `${state.floatingRect.width}px`,
        height: `${state.floatingRect.height}px`,
        zIndex: state.zIndex,
      }
    : isMaximized
      ? { zIndex: Math.max(35, state.zIndex) }
      : undefined;

  return (
    <div
      data-panel-id={panelId}
      data-panel-mode={state.mode}
      style={containerStyle}
      onPointerDown={() => {
        if (isFloating) onFocus?.(panelId);
      }}
      className={cn(
        "flex flex-col overflow-hidden rounded-xl border bg-slate-950/95 text-slate-100 transition-shadow",
        isFloating
          ? "absolute border-cyan-500/45 shadow-[0_18px_50px_rgba(0,0,0,0.75)] backdrop-blur-md"
          : isMaximized
            ? "absolute inset-2 border-eigenia-orange/60 shadow-2xl"
            : "h-full min-h-0 w-full border-white/10"
      )}
    >
      {/* Window Title & Controls Bar */}
      <div
        onPointerDown={handleTitlePointerDown}
        className={cn(
          "flex shrink-0 items-center justify-between gap-2 border-b border-white/10 bg-slate-900/90 px-2.5 py-1.5 select-none",
          isFloating && "cursor-grab active:cursor-grabbing"
        )}
      >
        <div className="flex min-w-0 items-center gap-1.5">
          {isFloating && <GripHorizontal className="h-3.5 w-3.5 shrink-0 text-cyan-400" />}
          {icon}
          <span className="truncate text-xs font-semibold text-white">{title}</span>
          {badge && (
            <Badge variant="neutral" className="shrink-0 px-1.5 py-0 text-[9px]">
              {badge}
            </Badge>
          )}
          {subtitle && (
            <span className="hidden truncate text-[10px] text-slate-400 sm:inline">{subtitle}</span>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-1">
          {headerActions}
          {canSwapSide && onSwapSide && (
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => onSwapSide(panelId)}
              title={
                state.dockSide === "left"
                  ? "Move panel to Right Dock"
                  : "Move panel to Left Dock"
              }
              className="h-6 px-1.5 text-slate-300 hover:text-white cursor-pointer"
            >
              <ArrowLeftRight className="h-3 w-3" />
            </Button>
          )}
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => onModeChange(panelId, isFloating ? "docked" : "floating")}
            title={isFloating ? `Dock panel (${state.dockSide})` : "Float panel over canvas"}
            className="h-6 px-1.5 text-slate-300 hover:text-cyan-300 cursor-pointer"
          >
            {isFloating ? dockIcon : <ExternalLink className="h-3 w-3" />}
          </Button>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => onModeChange(panelId, "minimized")}
            title="Minimize panel to edge pill"
            className="h-6 px-1.5 text-slate-300 hover:text-amber-300 cursor-pointer"
          >
            <Minimize2 className="h-3 w-3" />
          </Button>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => onModeChange(panelId, isMaximized ? "docked" : "maximized")}
            title={isMaximized ? "Restore panel size" : "Maximize panel"}
            className={cn(
              "h-6 px-1.5 cursor-pointer",
              isMaximized ? "text-eigenia-orange hover:text-white" : "text-slate-300 hover:text-white"
            )}
          >
            {isMaximized ? <RotateCcw className="h-3 w-3" /> : <Maximize2 className="h-3 w-3" />}
          </Button>
        </div>
      </div>

      {/* Scrollable Panel Content */}
      <div className="min-h-0 flex-1 overflow-y-auto">{children}</div>

      {/* Corner Resize Grip for Floating Windows */}
      {isFloating && (
        <div
          onPointerDown={handleCornerResizeDown}
          title="Drag corner to resize panel"
          className="absolute bottom-0 right-0 z-20 flex h-4 w-4 cursor-nwse-resize items-end justify-end p-0.5 text-cyan-400/70 hover:text-cyan-300"
        >
          <span className="h-2.5 w-2.5 border-b-2 border-r-2 border-current" />
        </div>
      )}
    </div>
  );
}

interface SplitResizeHandleProps {
  orientation: "vertical" | "horizontal";
  onDragDeltaPx: (deltaPx: number) => void;
  title?: string;
}

/**
 * Draggable splitter bar for resizing docked panels along X (vertical bar) or Y (horizontal bar).
 */
export function SplitResizeHandle({
  orientation,
  onDragDeltaPx,
  title = "Drag to resize panel",
}: SplitResizeHandleProps): React.JSX.Element {
  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    e.stopPropagation();
    e.preventDefault();
    let prevPos = orientation === "vertical" ? e.clientX : e.clientY;

    const onMove = (ev: PointerEvent) => {
      const nextPos = orientation === "vertical" ? ev.clientX : ev.clientY;
      const delta = nextPos - prevPos;
      if (delta !== 0) {
        prevPos = nextPos;
        onDragDeltaPx(delta);
      }
    };
    const onUp = () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  };

  return (
    <div
      role="separator"
      aria-orientation={orientation}
      title={title}
      onPointerDown={handlePointerDown}
      className={cn(
        "shrink-0 select-none transition-colors",
        orientation === "vertical"
          ? "flex w-1.5 cursor-col-resize items-center justify-center rounded hover:bg-cyan-500/40 active:bg-cyan-400/70"
          : "flex h-1.5 cursor-row-resize items-center justify-center rounded hover:bg-cyan-500/40 active:bg-cyan-400/70"
      )}
    >
      <span
        className={cn(
          "rounded-full bg-white/15",
          orientation === "vertical" ? "h-10 w-0.5" : "h-0.5 w-10"
        )}
      />
    </div>
  );
}
