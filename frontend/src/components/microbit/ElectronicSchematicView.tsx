"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  AlertTriangle,
  Cable,
  CheckCircle2,
  Layers,
  LayoutGrid,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { HardwarePartSvgIcon } from "@/components/microbit/ComponentToolbar";
import {
  validateInterfaceConnection,
  type BoardId,
  type BoardProfile,
  type ConnectionValidationResult,
  type MicrobitAccessorySpec,
  type MicrobitAttachment,
  type MicrobitPinSpec,
  type MicrobitWiringValidation,
} from "@/lib/microbitApi";
import { cn } from "@/lib/utils";

interface ControllerNodeData extends Record<string, unknown> {
  board: BoardProfile;
  usedPins: string[];
  selectedPinId: string | null;
  isSelected: boolean;
  onSelectPin: (pinId: string) => void;
}

/** Professional EDA / KiCad-style MCU Schematic Block with flush right-edge pin stubs. */
function ControllerBoardNode({ data }: NodeProps<Node<ControllerNodeData>>): React.JSX.Element {
  const { board, usedPins, selectedPinId, isSelected, onSelectPin } = data;
  const dims = board.dimensions_mm || [51.6, 42.0, 11.7];

  return (
    <div
      className={cn(
        "w-[250px] rounded-lg border-2 bg-[#0b1220] shadow-2xl transition",
        isSelected
          ? "border-eigenia-sky shadow-[0_0_24px_rgba(56,189,248,0.4)]"
          : "border-eigenia-orange/85"
      )}
    >
      {/* Drag Header Bar */}
      <div className="flex cursor-grab items-center justify-between gap-2 rounded-t-md border-b border-white/10 bg-[#111b2e] px-3 py-2 active:cursor-grabbing">
        <div className="min-w-0">
          <div className="truncate font-mono text-[11px] font-bold text-white">{board.name}</div>
          <div className="font-mono text-[9px] text-eigenia-muted">
            U1 · {dims[0]}×{dims[1]}×{dims[2]} mm · {board.logic_v}V
          </div>
        </div>
        <Badge variant="default">MCU</Badge>
      </div>

      {/* Single-Column Pin Stubs with flush Right-Edge Handles (zero wire crossing!) */}
      <div className="divide-y divide-white/5 py-1">
        {board.pins.map((p) => {
          const isUsed = usedPins.includes(p.id);
          const isPinSel = selectedPinId === p.id;
          const isPower = p.pad_type === "power" || p.id === "3V" || p.id === "3V3" || p.id === "5V";
          const isGnd = p.pad_type === "ground" || p.id === "GND";
          const isI2c = p.pad_type === "i2c" || p.capabilities.some((c) => c.toLowerCase().includes("i2c"));
          const dotColor = isPower
            ? "!bg-red-500"
            : isGnd
              ? "!bg-slate-400"
              : isI2c
                ? "!bg-cyan-400"
                : "!bg-eigenia-orange";

          return (
            <div
              key={p.id}
              onClick={(e) => {
                e.stopPropagation();
                onSelectPin(p.id);
              }}
              className={cn(
                "relative flex cursor-pointer items-center justify-between px-3 py-1.5 font-mono text-[10px] transition",
                isPinSel ? "bg-eigenia-sky/20 text-white" : "hover:bg-white/5"
              )}
            >
              <div className="flex items-center gap-1.5">
                <span
                  className={cn(
                    "inline-block h-1.5 w-1.5 rounded-full",
                    isUsed ? "bg-emerald-400" : "bg-slate-600"
                  )}
                />
                <span className={cn("font-bold", isUsed ? "text-white" : "text-slate-300")}>
                  {p.id}
                </span>
                <span className="truncate text-[9px] text-eigenia-muted">
                  {p.capabilities[0]?.split(" ")[0] || p.pad_type}
                </span>
              </div>
              <span className="pr-2 text-[9px] text-eigenia-sky">{p.voltage}</span>

              <Handle
                type="source"
                position={Position.Right}
                id={`pin-${p.id}`}
                style={{ right: -6 }}
                className={cn("!h-3 !w-3 !border-2 !border-[#0b1220]", dotColor)}
              />
            </div>
          );
        })}
      </div>
    </div>
  );
}

interface PartNodeData extends Record<string, unknown> {
  attachment: MicrobitAttachment;
  spec?: MicrobitAccessorySpec;
  isSelected: boolean;
  refDesignator: string;
}

/** Professional EDA Peripheral Module Block with individual flush Left-Edge port terminals. */
function AccessorySchematicNode({ data }: NodeProps<Node<PartNodeData>>): React.JSX.Element {
  const { attachment, spec, isSelected, refDesignator } = data;
  const dims = spec?.dimensions_mm || [30, 20, 10];
  const wires = spec?.wires || [{ from: "SIG", to_role: "signal", color: "#38bdf8" }];

  return (
    <div
      className={cn(
        "w-[255px] rounded-lg border-2 bg-[#0b1220] shadow-xl transition",
        isSelected
          ? "border-eigenia-orange shadow-[0_0_24px_rgba(224,90,16,0.45)]"
          : "border-eigenia-sky/55 hover:border-eigenia-sky"
      )}
    >
      {/* Drag Header */}
      <div className="flex cursor-grab items-center gap-2 rounded-t-md border-b border-white/10 bg-[#111b2e] px-2.5 py-2 active:cursor-grabbing">
        <HardwarePartSvgIcon
          kind={spec?.svg_icon_kind}
          color={spec?.color_hex}
          className="h-8 w-11 shrink-0"
        />
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-1">
            <span className="truncate font-mono text-[11px] font-bold text-white">
              {attachment.label}
            </span>
            <span className="rounded bg-white/10 px-1 font-mono text-[9px] text-eigenia-sky">
              {refDesignator}
            </span>
          </div>
          <div className="truncate font-mono text-[9px] text-eigenia-muted">
            {dims[0]}×{dims[1]}×{dims[2]} mm {spec?.i2c_address ? `· ${spec.i2c_address}` : ""}
          </div>
        </div>
      </div>

      {/* Individual Left-Edge Port Terminals */}
      <div className="divide-y divide-white/5 py-1">
        {wires.map((w, idx) => {
          const handleId =
            w.to_role === "signal"
              ? "signal"
              : w.to_role === "secondary"
                ? "secondary"
                : w.to_role === "GND"
                  ? "gnd"
                  : "power";
          const connectedPin =
            w.to_role === "signal"
              ? attachment.pin
              : w.to_role === "secondary"
                ? attachment.secondary_pin || spec?.secondary_pin || "P20"
                : w.to_role;
          return (
            <div
              key={`${handleId}_${idx}`}
              className="relative flex items-center justify-between px-3 py-1.5 font-mono text-[10px]"
            >
              <Handle
                type="target"
                position={Position.Left}
                id={handleId}
                style={{ left: -6, backgroundColor: w.color }}
                className="!h-3 !w-3 !border-2 !border-[#0b1220]"
              />
              <span className="pl-1.5 text-slate-200">{w.from}</span>
              <span className="rounded bg-slate-900 px-1.5 py-0.5 text-[9px] font-semibold text-eigenia-sky">
                {connectedPin}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

const nodeTypes = {
  controller: ControllerBoardNode,
  part: AccessorySchematicNode,
};

interface ElectronicSchematicViewProps {
  boardId: BoardId;
  board: BoardProfile;
  accessories: MicrobitAccessorySpec[];
  attachments: MicrobitAttachment[];
  wiring: MicrobitWiringValidation;
  selectedAttachmentId: string | null;
  onSelectAttachment: (attId: string | null) => void;
  onCommitConnection: (attId: string, pin: string, secondaryPin?: string | null) => void;
}

export function ElectronicSchematicView({
  boardId,
  board,
  accessories,
  attachments,
  wiring,
  selectedAttachmentId,
  onSelectAttachment,
  onCommitConnection,
}: ElectronicSchematicViewProps): React.JSX.Element {
  const [selectedKind, setSelectedKind] = useState<"board" | "pin" | "part">("part");
  const [selectedPinId, setSelectedPinId] = useState<string | null>(board.pins[0]?.id || null);
  const [candidatePin, setCandidatePin] = useState<string>(board.pins[0]?.id || "P0");
  const [verdict, setVerdict] = useState<{
    attId: string;
    attLabel: string;
    pin: string;
    result: ConnectionValidationResult;
  } | null>(null);
  const [checking, setChecking] = useState(false);

  // Professional EDA Layer Visibility Controls
  const [showSignalLayer, setShowSignalLayer] = useState(true);
  const [showPowerLayer, setShowPowerLayer] = useState(false);
  const [showLabelsLayer, setShowLabelsLayer] = useState(true);

  // Persisted user-dragged node positions so nodes stay where you move them!
  const posRef = useRef<Map<string, { x: number; y: number }>>(new Map());
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);

  const selectedAttachment = useMemo(
    () => attachments.find((a) => a.id === selectedAttachmentId) || attachments[0] || null,
    [attachments, selectedAttachmentId]
  );
  const selectedAccSpec = useMemo(
    () => (selectedAttachment ? accessories.find((a) => a.id === selectedAttachment.accessory_id) : undefined),
    [accessories, selectedAttachment]
  );
  const selectedPinSpec: MicrobitPinSpec | undefined = useMemo(
    () => board.pins.find((p) => p.id === selectedPinId),
    [board.pins, selectedPinId]
  );

  const handleSelectPin = useCallback((pinId: string) => {
    setSelectedPinId(pinId);
    setSelectedKind("pin");
    setCandidatePin(pinId);
  }, []);

  const buildLayeredNodes = useCallback(
    (forceTidy = false): Node[] => {
      if (forceTidy) {
        posRef.current.clear();
      }
      const rootPos = posRef.current.get("board-root") || { x: 32, y: 40 };
      posRef.current.set("board-root", rootPos);

      const list: Node[] = [
        {
          id: "board-root",
          type: "controller",
          position: rootPos,
          draggable: true,
          data: {
            board,
            usedPins: wiring.used_pins || [],
            selectedPinId: selectedKind === "pin" ? selectedPinId : null,
            isSelected: selectedKind === "board",
            onSelectPin: handleSelectPin,
          },
        },
      ];

      attachments.forEach((att, idx) => {
        const spec = accessories.find((a) => a.id === att.accessory_id);
        const col = Math.floor(idx / 3);
        const row = idx % 3;
        const defaultPos = { x: 420 + col * 320, y: 32 + row * 192 };
        const pos = posRef.current.get(att.id) || defaultPos;
        posRef.current.set(att.id, pos);

        list.push({
          id: att.id,
          type: "part",
          position: pos,
          draggable: true,
          data: {
            attachment: att,
            spec,
            isSelected: selectedKind === "part" && selectedAttachment?.id === att.id,
            refDesignator: `M${idx + 1}`,
          },
        });
      });
      return list;
    },
    [
      accessories,
      attachments,
      board,
      handleSelectPin,
      selectedAttachment?.id,
      selectedKind,
      selectedPinId,
      wiring.used_pins,
    ]
  );

  useEffect(() => {
    setNodes(buildLayeredNodes(false));
  }, [buildLayeredNodes, setNodes]);

  const handleNodesChangeWrapped = useCallback(
    (changes: Parameters<typeof onNodesChange>[0]) => {
      for (const ch of changes) {
        if (ch.type === "position" && ch.position) {
          posRef.current.set(ch.id, ch.position);
        }
      }
      onNodesChange(changes);
    },
    [onNodesChange]
  );

  const runConnectionAttempt = useCallback(
    async (att: MicrobitAttachment, targetPin: string, targetRole = "signal") => {
      setChecking(true);
      try {
        const result = await validateInterfaceConnection({
          board_id: boardId,
          accessory_id: att.accessory_id,
          target_pin: targetPin,
          target_role: targetRole,
          attachment_id: att.id,
          existing_attachments: attachments,
        });
        setVerdict({ attId: att.id, attLabel: att.label, pin: targetPin, result });
        if (result.allowed && targetRole === "signal") {
          onCommitConnection(att.id, targetPin, result.auto_secondary_pin ?? att.secondary_pin);
        } else if (result.allowed && targetRole === "secondary") {
          onCommitConnection(att.id, att.pin, targetPin);
        }
      } catch (err) {
        setVerdict({
          attId: att.id,
          attLabel: att.label,
          pin: targetPin,
          result: {
            decision: "deny",
            allowed: false,
            title: "Validation Error",
            reasons: [err instanceof Error ? err.message : "Could not validate interface connection."],
            suggested_pins: [],
          },
        });
      } finally {
        setChecking(false);
      }
    },
    [attachments, boardId, onCommitConnection]
  );

  const handleConnect = useCallback(
    (conn: Connection) => {
      if (!conn.sourceHandle || !conn.target) return;
      const pinId = conn.sourceHandle.replace(/^pin-/, "");
      const att = attachments.find((a) => a.id === conn.target);
      if (!att) return;
      const role = conn.targetHandle === "secondary" ? "secondary" : "signal";
      onSelectAttachment(att.id);
      setSelectedKind("part");
      setCandidatePin(pinId);
      void runConnectionAttempt(att, pinId, role);
    },
    [attachments, onSelectAttachment, runConnectionAttempt]
  );

  const edges: Edge[] = useMemo(() => {
    const out: Edge[] = [];
    const powerPinId = board.pins.find((p) => p.id === "3V" || p.id === "3V3")?.id;
    const gndPinId = board.pins.find((p) => p.id === "GND")?.id;

    attachments.forEach((att) => {
      const spec = accessories.find((a) => a.id === att.accessory_id);
      const isAttSelected = selectedKind === "part" && selectedAttachment?.id === att.id;
      const isPinHighlighted =
        selectedKind === "pin" && (att.pin === selectedPinId || att.secondary_pin === selectedPinId);
      const highlight = isAttSelected || isPinHighlighted || selectedKind === "board";

      if (showSignalLayer) {
        const primaryColor = spec?.wires?.[0]?.color || "#38bdf8";
        out.push({
          id: `edge-${att.id}-sig`,
          type: "smoothstep",
          source: "board-root",
          sourceHandle: `pin-${att.pin}`,
          target: att.id,
          targetHandle: "signal",
          label: showLabelsLayer ? `${att.pin} · ${spec?.protocol || "SIG"}` : undefined,
          animated: highlight,
          style: {
            stroke: primaryColor,
            strokeWidth: highlight ? 2.6 : 1.5,
            opacity: highlight ? 1 : 0.3,
          },
          labelStyle: { fill: "#f8fafc", fontSize: 9, fontFamily: "monospace", fontWeight: 600 },
          labelBgStyle: { fill: "#0b1220", fillOpacity: 0.92 },
          labelBgPadding: [4, 2],
          markerEnd: { type: MarkerType.ArrowClosed, color: primaryColor },
        });

        if (att.secondary_pin) {
          out.push({
            id: `edge-${att.id}-sec`,
            type: "smoothstep",
            source: "board-root",
            sourceHandle: `pin-${att.secondary_pin}`,
            target: att.id,
            targetHandle: "secondary",
            label: showLabelsLayer ? `${att.secondary_pin}` : undefined,
            style: {
              stroke: "#facc15",
              strokeWidth: highlight ? 2 : 1.2,
              strokeDasharray: "5 3",
              opacity: highlight ? 0.95 : 0.25,
            },
            labelStyle: { fill: "#facc15", fontSize: 9, fontFamily: "monospace" },
            labelBgStyle: { fill: "#0b1220", fillOpacity: 0.9 },
          });
        }
      }

      if (showPowerLayer && spec?.needs_power) {
        if (powerPinId) {
          out.push({
            id: `edge-${att.id}-pwr`,
            type: "smoothstep",
            source: "board-root",
            sourceHandle: `pin-${powerPinId}`,
            target: att.id,
            targetHandle: "power",
            label: showLabelsLayer ? powerPinId : undefined,
            style: { stroke: "#ef4444", strokeWidth: 1.5, opacity: highlight ? 0.85 : 0.2 },
            labelStyle: { fill: "#fca5a5", fontSize: 8, fontFamily: "monospace" },
            labelBgStyle: { fill: "#0b1220", fillOpacity: 0.85 },
          });
        }
        if (gndPinId) {
          out.push({
            id: `edge-${att.id}-gnd`,
            type: "smoothstep",
            source: "board-root",
            sourceHandle: `pin-${gndPinId}`,
            target: att.id,
            targetHandle: "gnd",
            style: { stroke: "#64748b", strokeWidth: 1.4, strokeDasharray: "3 3", opacity: highlight ? 0.8 : 0.2 },
          });
        }
      }
    });

    return out;
  }, [
    accessories,
    attachments,
    board.pins,
    selectedAttachment?.id,
    selectedKind,
    selectedPinId,
    showLabelsLayer,
    showPowerLayer,
    showSignalLayer,
  ]);

  return (
    <div className="flex h-full min-h-[460px] flex-col overflow-hidden rounded-lg border border-white/10 bg-[#060a12]">
      {/* EDA Layer & Auto-Layout Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 bg-[#0d1526] px-3 py-1.5 font-mono text-[10px]">
        <div className="flex flex-wrap items-center gap-1.5">
          {wiring.ok ? (
            <Badge variant="sky">
              <CheckCircle2 className="h-3 w-3" /> ERC PASS
            </Badge>
          ) : (
            <Badge variant="fault">
              <AlertTriangle className="h-3 w-3" /> {wiring.conflicts.length} ERC CONFLICT(S)
            </Badge>
          )}
          <span className="flex items-center gap-1 text-eigenia-muted">
            <Layers className="h-3 w-3 text-eigenia-sky" /> Layers:
          </span>
          {(
            [
              { label: "Signals", on: showSignalLayer, toggle: () => setShowSignalLayer((v) => !v) },
              { label: "Power/GND", on: showPowerLayer, toggle: () => setShowPowerLayer((v) => !v) },
              { label: "Net Labels", on: showLabelsLayer, toggle: () => setShowLabelsLayer((v) => !v) },
            ] as const
          ).map((layer) => (
            <button
              key={layer.label}
              type="button"
              onClick={layer.toggle}
              className={cn(
                "rounded border px-1.5 py-0.5 transition",
                layer.on
                  ? "border-eigenia-sky/60 bg-eigenia-sky/15 text-eigenia-sky"
                  : "border-white/10 text-eigenia-muted hover:text-white"
              )}
            >
              {layer.label}
            </button>
          ))}
        </div>

        <Button
          size="sm"
          variant="secondary"
          className="h-6 px-2 font-mono text-[10px]"
          onClick={() => setNodes(buildLayeredNodes(true))}
        >
          <LayoutGrid className="h-3 w-3" /> Auto-Layout
        </Button>
      </div>

      {/* Verdict Banner (PERMIT / WARN / DENY with exact engineering reasons!) */}
      {verdict && (
        <div
          className={cn(
            "flex flex-col gap-1.5 border-b px-3 py-2 font-mono text-[11px]",
            verdict.result.decision === "permit"
              ? "border-emerald-500/40 bg-emerald-950/50 text-emerald-200"
              : verdict.result.decision === "warn"
                ? "border-amber-500/40 bg-amber-950/50 text-amber-200"
                : "border-red-500/50 bg-red-950/60 text-red-200"
          )}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 font-bold">
              {verdict.result.decision === "permit" ? (
                <ShieldCheck className="h-4 w-4 text-emerald-400" />
              ) : verdict.result.decision === "warn" ? (
                <ShieldAlert className="h-4 w-4 text-amber-400" />
              ) : (
                <XCircle className="h-4 w-4 text-red-400" />
              )}
              <span>
                [{verdict.result.decision.toUpperCase()}] {verdict.attLabel} ↔ {verdict.pin} — {verdict.result.title}
              </span>
            </div>
            <button
              type="button"
              onClick={() => setVerdict(null)}
              className="text-[10px] underline opacity-80 hover:opacity-100"
            >
              Dismiss
            </button>
          </div>
          <ul className="list-disc space-y-0.5 pl-5 text-[10px]">
            {verdict.result.reasons.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
          {verdict.result.decision === "deny" && verdict.result.suggested_pins.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
              <span className="text-[10px] text-white">Quick-Fix Valid Interface:</span>
              {verdict.result.suggested_pins.map((sp) => {
                const targetAtt = attachments.find((a) => a.id === verdict.attId);
                return (
                  <Button
                    key={sp}
                    size="sm"
                    variant="sky"
                    className="h-5 px-2 font-mono text-[10px]"
                    onClick={() => targetAtt && void runConnectionAttempt(targetAtt, sp)}
                  >
                    Connect to {sp}
                  </Button>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Draggable, Snappable Orthogonal EDA Schematic Canvas */}
      <div className="min-h-[380px] flex-1 w-full">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          onNodesChange={handleNodesChangeWrapped}
          onConnect={handleConnect}
          snapToGrid
          snapGrid={[16, 16]}
          onNodeClick={(_e, node) => {
            if (node.id === "board-root") {
              setSelectedKind("board");
            } else {
              setSelectedKind("part");
              onSelectAttachment(node.id);
              const found = attachments.find((a) => a.id === node.id);
              if (found) setCandidatePin(found.pin);
            }
          }}
          fitView
          fitViewOptions={{ padding: 0.16 }}
          proOptions={{ hideAttribution: true }}
        >
          <Background variant={BackgroundVariant.Lines} color="#111c30" gap={24} />
          <MiniMap
            nodeColor={(n) => (n.id === "board-root" ? "#e05a10" : "#38bdf8")}
            maskColor="rgba(6, 10, 18, 0.78)"
            className="!border !border-white/10 !bg-[#0b1220]"
          />
          <Controls className="!bg-eigenia-shell !text-white" />
        </ReactFlow>
      </div>

      {/* Selected Item Technical Inspector & Smart Interface Connector */}
      <div className="border-t border-white/10 bg-eigenia-obsidian p-3">
        {selectedKind === "pin" && selectedPinSpec ? (
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 font-mono text-xs font-bold text-white">
                <Cable className="h-3.5 w-3.5 text-eigenia-sky" />
                <span>{selectedPinSpec.label}</span>
                <Badge variant="sky">{selectedPinSpec.voltage}</Badge>
                <Badge variant="neutral">Max {selectedPinSpec.max_ma} mA</Badge>
              </div>
              <Badge variant="default">{selectedPinSpec.pad_type.toUpperCase()}</Badge>
            </div>
            <div className="flex flex-wrap gap-1">
              {selectedPinSpec.capabilities.map((cap) => (
                <Badge key={cap} variant="neutral">
                  {cap}
                </Badge>
              ))}
            </div>
            <p className="text-[11px] text-eigenia-muted">{selectedPinSpec.notes}</p>
          </div>
        ) : selectedKind === "board" ? (
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2 font-mono text-xs font-bold text-white">
              <span>{board.name}</span>
              <Badge variant="sky">{board.logic_v}V Logic</Badge>
              <Badge variant="neutral">{board.has_5v_rail ? "5V Rail Available" : "3.3V Only"}</Badge>
              <Badge variant="default">{board.language}</Badge>
            </div>
            <p className="text-[11px] text-eigenia-muted">{board.mcu}</p>
          </div>
        ) : selectedAttachment && selectedAccSpec ? (
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <HardwarePartSvgIcon
                  kind={selectedAccSpec.svg_icon_kind}
                  color={selectedAccSpec.color_hex}
                  className="h-7 w-10"
                />
                <div>
                  <div className="font-mono text-xs font-bold text-white">{selectedAttachment.label}</div>
                  <div className="font-mono text-[10px] text-eigenia-muted">
                    {selectedAccSpec.ic} · {selectedAccSpec.protocol}
                    {selectedAccSpec.i2c_address ? ` (${selectedAccSpec.i2c_address})` : ""} ·{" "}
                    {selectedAccSpec.dimensions_mm?.join("×")} mm
                  </div>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <select
                  value={candidatePin}
                  onChange={(e) => setCandidatePin(e.target.value)}
                  className="h-7 rounded border border-white/15 bg-eigenia-shell px-2 font-mono text-[11px] text-white"
                >
                  {board.pins.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.id} ({p.voltage})
                    </option>
                  ))}
                </select>
                <Button
                  size="sm"
                  variant="default"
                  disabled={checking}
                  onClick={() => void runConnectionAttempt(selectedAttachment, candidatePin)}
                  className="h-7 font-mono text-[10px]"
                >
                  <Cable className="h-3 w-3" />
                  {checking ? "Checking..." : "Test & Connect Pin"}
                </Button>
              </div>
            </div>
            {selectedAccSpec.how_it_works && (
              <p className="text-[11px] text-eigenia-muted">{selectedAccSpec.how_it_works}</p>
            )}
            <p className="font-mono text-[10px] text-eigenia-amber">{selectedAccSpec.power_note}</p>
          </div>
        ) : (
          <div className="font-mono text-[11px] text-eigenia-muted">
            Drag any module to arrange the schematic · Drag from any MCU right-edge pin dot to a module terminal to connect.
          </div>
        )}
      </div>
    </div>
  );
}
