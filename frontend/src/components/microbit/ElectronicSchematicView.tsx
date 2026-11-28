"use client";

import React, { useCallback, useMemo, useState } from "react";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  type Connection,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { AlertTriangle, Cable, CheckCircle2, ShieldAlert, ShieldCheck, XCircle } from "lucide-react";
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

function ControllerBoardNode({ data }: NodeProps<Node<ControllerNodeData>>): React.JSX.Element {
  const { board, usedPins, selectedPinId, isSelected, onSelectPin } = data;
  const dims = board.dimensions_mm || [51.6, 42.0, 11.7];
  return (
    <div
      className={cn(
        "min-w-[290px] rounded-xl border-2 bg-eigenia-shell p-3 shadow-xl transition",
        isSelected
          ? "border-eigenia-sky shadow-[0_0_24px_rgba(56,189,248,0.35)]"
          : "border-eigenia-orange"
      )}
    >
      <div className="flex items-center justify-between gap-2 border-b border-white/10 pb-2">
        <div>
          <div className="font-mono text-xs font-bold text-white">{board.name}</div>
          <div className="font-mono text-[10px] text-eigenia-muted">
            {dims[0]}×{dims[1]}×{dims[2]} mm · {board.logic_v}V Logic
          </div>
        </div>
        <Badge variant="default">MCU</Badge>
      </div>
      <div className="mt-1.5 font-mono text-[9px] text-eigenia-muted">
        Click a pin to inspect, or drag a wire from any orange dot to a module port below:
      </div>
      <div className="mt-2 grid grid-cols-2 gap-1.5">
        {board.pins.map((p) => {
          const isUsed = usedPins.includes(p.id);
          const isPinSel = selectedPinId === p.id;
          return (
            <button
              key={p.id}
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onSelectPin(p.id);
              }}
              className={cn(
                "relative flex items-center justify-between rounded border px-2 py-1 text-left font-mono text-[10px] transition",
                isPinSel
                  ? "border-eigenia-sky bg-eigenia-sky/20 text-white"
                  : "border-white/10 bg-eigenia-obsidian hover:border-white/30"
              )}
            >
              <span className={isUsed ? "font-bold text-eigenia-orange" : "text-eigenia-muted"}>
                {p.id}
              </span>
              <span className="text-[9px] text-eigenia-sky">{p.voltage}</span>
              <Handle
                type="source"
                position={Position.Bottom}
                id={`pin-${p.id}`}
                className="!h-2.5 !w-2.5 !border-white !bg-eigenia-orange"
              />
            </button>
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
}

function AccessorySchematicNode({ data }: NodeProps<Node<PartNodeData>>): React.JSX.Element {
  const { attachment, spec, isSelected } = data;
  const dims = spec?.dimensions_mm || [30, 20, 10];
  return (
    <div
      className={cn(
        "min-w-[225px] rounded-xl border-2 bg-eigenia-shell p-2.5 shadow-lg transition",
        isSelected
          ? "border-eigenia-orange shadow-[0_0_22px_rgba(224,90,16,0.4)]"
          : "border-eigenia-sky/50 hover:border-eigenia-sky"
      )}
    >
      <Handle
        type="target"
        position={Position.Top}
        id="signal"
        className="!h-3 !w-3 !border-white !bg-eigenia-sky"
      />
      <div className="flex items-center gap-2">
        <HardwarePartSvgIcon
          kind={spec?.svg_icon_kind}
          color={spec?.color_hex}
          className="h-9 w-12 shrink-0"
        />
        <div className="min-w-0">
          <div className="truncate font-mono text-[11px] font-bold text-white">
            {attachment.label}
          </div>
          <div className="font-mono text-[9px] text-eigenia-muted">
            {dims[0]}×{dims[1]}×{dims[2]} mm {spec?.i2c_address ? `· I2C ${spec.i2c_address}` : ""}
          </div>
        </div>
      </div>
      <div className="mt-2 space-y-1 border-t border-white/10 pt-1.5 font-mono text-[9px]">
        {(spec?.wires || []).map((w, idx) => (
          <div key={idx} className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1 text-white">
              <span
                className="inline-block h-2 w-2 rounded-full"
                style={{ backgroundColor: w.color }}
              />
              {w.from}
            </span>
            <span className="text-eigenia-sky">
              {w.to_role === "signal"
                ? attachment.pin
                : w.to_role === "secondary"
                ? attachment.secondary_pin || "P20"
                : w.to_role}
            </span>
          </div>
        ))}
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

  const runConnectionAttempt = useCallback(
    async (att: MicrobitAttachment, targetPin: string) => {
      setChecking(true);
      try {
        const result = await validateInterfaceConnection({
          board_id: boardId,
          accessory_id: att.accessory_id,
          target_pin: targetPin,
          target_role: "signal",
          attachment_id: att.id,
          existing_attachments: attachments,
        });
        setVerdict({ attId: att.id, attLabel: att.label, pin: targetPin, result });
        if (result.allowed) {
          onCommitConnection(att.id, targetPin, result.auto_secondary_pin ?? att.secondary_pin);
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
      onSelectAttachment(att.id);
      setSelectedKind("part");
      setCandidatePin(pinId);
      void runConnectionAttempt(att, pinId);
    },
    [attachments, onSelectAttachment, runConnectionAttempt]
  );

  const handleSelectPin = useCallback((pinId: string) => {
    setSelectedPinId(pinId);
    setSelectedKind("pin");
    setCandidatePin(pinId);
  }, []);

  const { nodes, edges } = useMemo(() => {
    const builtNodes: Node[] = [
      {
        id: "board-root",
        type: "controller",
        position: { x: 220, y: 15 },
        data: {
          board,
          usedPins: wiring.used_pins || [],
          selectedPinId: selectedKind === "pin" ? selectedPinId : null,
          isSelected: selectedKind === "board",
          onSelectPin: handleSelectPin,
        },
      },
    ];
    const builtEdges: Edge[] = [];

    attachments.forEach((att, idx) => {
      const spec = accessories.find((a) => a.id === att.accessory_id);
      const col = idx % 3;
      const row = Math.floor(idx / 3);
      const isAttSelected = selectedKind === "part" && selectedAttachment?.id === att.id;
      const isPinHighlighted =
        selectedKind === "pin" && (att.pin === selectedPinId || att.secondary_pin === selectedPinId);
      const highlight = isAttSelected || isPinHighlighted || selectedKind === "board";

      builtNodes.push({
        id: att.id,
        type: "part",
        position: { x: 20 + col * 255, y: 345 + row * 195 },
        data: { attachment: att, spec, isSelected: isAttSelected },
      });

      const primaryColor = spec?.wires?.[0]?.color || "#38bdf8";
      builtEdges.push({
        id: `edge-${att.id}-sig`,
        source: "board-root",
        sourceHandle: `pin-${att.pin}`,
        target: att.id,
        targetHandle: "signal",
        label: `${att.pin} (${spec?.protocol || "SIG"})`,
        animated: highlight,
        style: {
          stroke: primaryColor,
          strokeWidth: highlight ? 3 : 1.5,
          opacity: highlight ? 1 : 0.35,
        },
        labelStyle: { fill: "#e2e8f0", fontSize: 10, fontFamily: "monospace" },
        labelBgStyle: { fill: "#0f172a", fillOpacity: 0.92 },
        markerEnd: { type: MarkerType.ArrowClosed, color: primaryColor },
      });

      if (att.secondary_pin) {
        builtEdges.push({
          id: `edge-${att.id}-sec`,
          source: "board-root",
          sourceHandle: `pin-${att.secondary_pin}`,
          target: att.id,
          targetHandle: "signal",
          label: `${att.secondary_pin}`,
          style: {
            stroke: "#facc15",
            strokeWidth: highlight ? 2.2 : 1.2,
            strokeDasharray: "4 3",
            opacity: highlight ? 1 : 0.35,
          },
          labelStyle: { fill: "#facc15", fontSize: 9, fontFamily: "monospace" },
          labelBgStyle: { fill: "#0f172a", fillOpacity: 0.9 },
        });
      }
    });

    return { nodes: builtNodes, edges: builtEdges };
  }, [
    accessories,
    attachments,
    board,
    handleSelectPin,
    selectedAttachment?.id,
    selectedKind,
    selectedPinId,
    wiring.used_pins,
  ]);

  return (
    <div className="flex flex-col overflow-hidden rounded-lg border border-white/10 bg-[#070b14]">
      {/* Schematic Status Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 bg-eigenia-shell/95 px-3 py-1.5 font-mono text-[10px]">
        <div className="flex items-center gap-2">
          {wiring.ok ? (
            <Badge variant="sky">
              <CheckCircle2 className="h-3 w-3" /> NETLIST VERIFIED
            </Badge>
          ) : (
            <Badge variant="fault">
              <AlertTriangle className="h-3 w-3" /> {wiring.conflicts.length} PIN CONFLICT(S)
            </Badge>
          )}
          <span className="text-eigenia-muted">
            Click any item to inspect · Drag board pin → module port to test &amp; connect
          </span>
        </div>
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
              <span className="text-[10px] text-white">Suggested valid interface(s):</span>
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

      {/* Interactive ReactFlow Schematic Canvas */}
      <div className="h-[390px] w-full">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          onConnect={handleConnect}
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
          proOptions={{ hideAttribution: true }}
        >
          <Background color="#1e293b" gap={18} />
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
            Click the controller board, any pin, or any attached module to highlight its nets and inspect capabilities.
          </div>
        )}
      </div>
    </div>
  );
}
