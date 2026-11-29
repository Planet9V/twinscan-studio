"use client";

import React from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
  type NodeTypes,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { cn } from "@/lib/utils";

interface StudioFlowShellProps {
  nodes: Node[];
  edges: Edge[];
  nodeTypes?: NodeTypes;
  onNodeClick?: (event: React.MouseEvent, node: Node) => void;
  title?: string;
  toolbar?: React.ReactNode;
  footer?: React.ReactNode;
  heightClassName?: string;
  miniMapNodeColor?: (node: Node) => string;
  fitView?: boolean;
}

/** Shared memoized React Flow shell unifying EDA Schematics, Neo4j Knowledge Graphs, and Hardware Topologies. */
export const StudioFlowShell = React.memo(function StudioFlowShell({
  nodes,
  edges,
  nodeTypes,
  onNodeClick,
  title,
  toolbar,
  footer,
  heightClassName = "h-[280px]",
  miniMapNodeColor,
  fitView = true,
}: StudioFlowShellProps): React.JSX.Element {
  return (
    <div
      className={cn(
        "relative w-full overflow-hidden rounded-lg border border-white/10 bg-[#050914]",
        heightClassName
      )}
    >
      {(title || toolbar) && (
        <div className="pointer-events-none absolute left-2.5 right-2.5 top-2 z-10 flex flex-wrap items-center justify-between gap-2">
          {title ? (
            <div className="pointer-events-auto rounded-md border border-white/10 bg-eigenia-obsidian/90 px-2.5 py-1 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-300 backdrop-blur">
              {title}
            </div>
          ) : (
            <span />
          )}
          {toolbar && <div className="pointer-events-auto flex items-center gap-1.5">{toolbar}</div>}
        </div>
      )}

      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodeClick={onNodeClick}
        fitView={fitView}
        fitViewOptions={{ padding: 0.24 }}
        proOptions={{ hideAttribution: true }}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable
        minZoom={0.45}
        maxZoom={1.7}
      >
        <Background
          variant={BackgroundVariant.Dots}
          gap={20}
          size={1}
          color="rgba(148, 163, 184, 0.18)"
        />
        <MiniMap
          pannable
          zoomable
          nodeColor={miniMapNodeColor || (() => "#38bdf8")}
          maskColor="rgba(2, 6, 23, 0.72)"
          style={{ background: "#090f1e", border: "1px solid rgba(255,255,255,0.1)" }}
        />
        <Controls
          showInteractive={false}
          style={{ background: "#090f1e", border: "1px solid rgba(255,255,255,0.1)" }}
        />
      </ReactFlow>

      {footer && (
        <div className="pointer-events-none absolute bottom-2 left-2.5 z-10 flex flex-wrap items-center gap-2 rounded-md border border-white/10 bg-eigenia-obsidian/90 px-2.5 py-1 text-[10px] backdrop-blur">
          {footer}
        </div>
      )}
    </div>
  );
});
