"use client";

import React, { useMemo, useState } from "react";
import { GripVertical, HelpCircle, Plus, Search, Trash2, Move } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type {
  BoardId,
  MicrobitAccessorySpec,
  MicrobitAttachment,
  MicrobitPinSpec,
} from "@/lib/microbitApi";
import { cn } from "@/lib/utils";

/** Crisp blueprint-style SVG hardware icon for each physical board/sensor module. */
export function HardwarePartSvgIcon({
  kind,
  color = "#38bdf8",
  className = "h-10 w-12",
}: {
  kind?: string;
  color?: string;
  className?: string;
}): React.JSX.Element {
  switch (kind) {
    case "temp_hum":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="4" y="6" width="56" height="32" rx="4" fill="#0f172a" stroke={color} strokeWidth="2" />
          <circle cx="11" cy="22" r="3.5" stroke="#94a3b8" strokeWidth="1.5" />
          <circle cx="53" cy="22" r="3.5" stroke="#94a3b8" strokeWidth="1.5" />
          <rect x="22" y="13" width="16" height="18" rx="2" fill="#e2e8f0" stroke="#38bdf8" strokeWidth="1.5" />
          <line x1="25" y1="18" x2="35" y2="18" stroke="#0284c7" strokeWidth="1.5" />
          <line x1="25" y1="22" x2="35" y2="22" stroke="#0284c7" strokeWidth="1.5" />
          <line x1="25" y1="26" x2="35" y2="26" stroke="#0284c7" strokeWidth="1.5" />
          <rect x="41" y="16" width="6" height="12" rx="1" fill="#f8fafc" />
        </svg>
      );
    case "touch_pad":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="4" y="8" width="56" height="28" rx="4" fill="#0f172a" stroke={color} strokeWidth="2" />
          <circle cx="11" cy="22" r="3.2" stroke="#94a3b8" strokeWidth="1.5" />
          <circle cx="53" cy="22" r="3.2" stroke="#94a3b8" strokeWidth="1.5" />
          <circle cx="30" cy="22" r="9.5" fill="#f59e0b" fillOpacity="0.22" stroke="#f59e0b" strokeWidth="2" />
          <circle cx="30" cy="22" r="4.5" stroke="#fbbf24" strokeWidth="1.5" />
          <circle cx="44" cy="17" r="2" fill="#22c55e" />
        </svg>
      );
    case "ultrasonic":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="4" y="8" width="56" height="28" rx="4" fill="#064e3b" stroke={color} strokeWidth="2" />
          <circle cx="20" cy="22" r="9.5" fill="#cbd5e1" stroke="#10b981" strokeWidth="2.2" />
          <circle cx="20" cy="22" r="5" fill="#0f172a" />
          <circle cx="44" cy="22" r="9.5" fill="#cbd5e1" stroke="#10b981" strokeWidth="2.2" />
          <circle cx="44" cy="22" r="5" fill="#0f172a" />
          <circle cx="32" cy="13" r="2" fill="#94a3b8" />
        </svg>
      );
    case "led_matrix":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="3" y="6" width="58" height="32" rx="3" fill="#0f172a" stroke={color} strokeWidth="2" />
          <rect x="7" y="10" width="23" height="24" rx="1.5" fill="#1e293b" stroke="#475569" strokeWidth="1" />
          <rect x="34" y="10" width="23" height="24" rx="1.5" fill="#1e293b" stroke="#475569" strokeWidth="1" />
          {[0, 1, 2, 3].map((r) =>
            [0, 1, 2, 3].map((c) => (
              <React.Fragment key={`${r}-${c}`}>
                <circle cx={11 + c * 5} cy={14 + r * 5} r="1.4" fill="#ef4444" />
                <circle cx={38 + c * 5} cy={14 + r * 5} r="1.4" fill="#ef4444" />
              </React.Fragment>
            ))
          )}
        </svg>
      );
    case "lidar":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="14" y="6" width="36" height="32" rx="4" fill="#0f172a" stroke={color} strokeWidth="2" />
          <circle cx="32" cy="22" r="11" fill="#1e293b" stroke="#22d3ee" strokeWidth="2" />
          <circle cx="32" cy="22" r="5" fill="#06b6d4" fillOpacity="0.4" />
          <line x1="32" y1="22" x2="41" y2="15" stroke="#22d3ee" strokeWidth="1.8" />
        </svg>
      );
    case "ai_box":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="8" y="6" width="48" height="32" rx="6" fill="#1e1b4b" stroke={color} strokeWidth="2" />
          <circle cx="24" cy="22" r="8" stroke="#a78bfa" strokeWidth="1.5" strokeDasharray="2 2" />
          <circle cx="24" cy="22" r="3" fill="#c4b5fd" />
          <rect x="38" y="14" width="12" height="16" rx="2" fill="#312e81" stroke="#8b5cf6" strokeWidth="1.2" />
          <circle cx="44" cy="19" r="1.5" fill="#22d3ee" />
          <circle cx="44" cy="25" r="1.5" fill="#22d3ee" />
        </svg>
      );
    case "servo":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="14" y="10" width="34" height="24" rx="3" fill="#1d4ed8" stroke={color} strokeWidth="2" />
          <rect x="8" y="16" width="6" height="12" rx="1" fill="#1e40af" />
          <rect x="48" y="16" width="6" height="12" rx="1" fill="#1e40af" />
          <circle cx="24" cy="22" r="5" fill="#f8fafc" stroke="#94a3b8" strokeWidth="1.5" />
          <rect x="22" y="19" width="22" height="6" rx="3" fill="#f8fafc" stroke="#cbd5e1" strokeWidth="1.2" />
        </svg>
      );
    case "neopixel":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="4" y="14" width="56" height="16" rx="3" fill="#0f172a" stroke={color} strokeWidth="2" />
          {["#ef4444", "#f97316", "#facc15", "#22c55e", "#06b6d4", "#3b82f6", "#a855f7"].map((c, i) => (
            <rect key={c} x={8 + i * 7.2} y="18" width="5" height="8" rx="1" fill={c} />
          ))}
        </svg>
      );
    case "speaker":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <circle cx="32" cy="22" r="16" fill="#0f172a" stroke={color} strokeWidth="2" />
          <circle cx="32" cy="22" r="11" stroke="#475569" strokeWidth="1.5" />
          <circle cx="32" cy="22" r="5" fill={color} fillOpacity="0.5" stroke={color} strokeWidth="1.5" />
        </svg>
      );
    case "oled":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="10" y="6" width="44" height="32" rx="3" fill="#0f172a" stroke={color} strokeWidth="2" />
          <rect x="14" y="12" width="36" height="20" rx="1.5" fill="#020617" stroke="#22d3ee" strokeWidth="1.5" />
          <line x1="18" y1="18" x2="40" y2="18" stroke="#38bdf8" strokeWidth="1.8" />
          <line x1="18" y1="24" x2="32" y2="24" stroke="#38bdf8" strokeWidth="1.5" />
        </svg>
      );
    case "power":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="8" y="10" width="44" height="24" rx="4" fill="#0f172a" stroke={color} strokeWidth="2" />
          <rect x="52" y="16" width="5" height="12" rx="1.5" fill={color} />
          <rect x="13" y="15" width="9" height="14" rx="1.5" fill="#10b981" fillOpacity="0.85" />
          <rect x="25" y="15" width="9" height="14" rx="1.5" fill="#10b981" fillOpacity="0.85" />
          <path d="M43 14L38 22H42L39 30L46 21H42L43 14Z" fill="#facc15" />
        </svg>
      );
    case "imu_breakout":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="10" y="9" width="44" height="26" rx="4" fill="#1e1b4b" stroke={color} strokeWidth="2" />
          <circle cx="16" cy="15" r="2.2" fill="#facc15" />
          <circle cx="48" cy="15" r="2.2" fill="#facc15" />
          <rect x="25" y="16" width="14" height="12" rx="2" fill="#0f172a" stroke="#a78bfa" strokeWidth="1.5" />
          <path d="M20 30L32 22L44 30" stroke="#38bdf8" strokeWidth="1.5" strokeLinecap="round" />
          <circle cx="32" cy="12" r="2" fill="#22d3ee" />
        </svg>
      );
    case "audio_amp":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="6" y="11" width="32" height="22" rx="3" fill="#0f172a" stroke={color} strokeWidth="2" />
          <rect x="14" y="17" width="14" height="10" rx="1.5" fill="#1e293b" stroke="#38bdf8" strokeWidth="1.3" />
          <path d="M38 22H44" stroke="#f97316" strokeWidth="2" />
          <circle cx="51" cy="22" r="9" fill="#0f172a" stroke="#f97316" strokeWidth="2" />
          <circle cx="51" cy="22" r="3.5" fill="#f97316" fillOpacity="0.55" />
        </svg>
      );
    case "voice_module":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="10" y="6" width="44" height="32" rx="4" fill="#0f172a" stroke={color} strokeWidth="2" />
          <rect x="23" y="4" width="18" height="6" rx="1.5" fill="#94a3b8" />
          <rect x="22" y="15" width="20" height="14" rx="2" fill="#1e293b" stroke="#f59e0b" strokeWidth="1.4" />
          <path d="M16 28V16M48 28V16" stroke="#facc15" strokeWidth="1.8" strokeDasharray="3 2" />
        </svg>
      );
    case "round_display":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <circle cx="32" cy="22" r="17" fill="#090d16" stroke={color} strokeWidth="2" />
          <circle cx="32" cy="22" r="12" fill="#020617" stroke="#22d3ee" strokeWidth="1.6" />
          <path d="M27 17H37M25 22H39M28 27H36" stroke="#38bdf8" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      );
    case "fsr_strip":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="6" y="14" width="52" height="16" rx="3" fill="#1e293b" stroke={color} strokeWidth="2" />
          <rect x="16" y="17" width="34" height="10" rx="1.5" fill="#d97706" fillOpacity="0.4" stroke="#f59e0b" strokeWidth="1.3" />
          <rect x="8" y="18" width="5" height="3" fill="#facc15" />
          <rect x="8" y="23" width="5" height="3" fill="#facc15" />
        </svg>
      );
    case "coin_cell_holder":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="6" y="9" width="52" height="26" rx="4" fill="#0f172a" stroke={color} strokeWidth="2" />
          <circle cx="22" cy="22" r="8.5" fill="#e2e8f0" stroke="#64748b" strokeWidth="1.5" />
          <circle cx="42" cy="22" r="8.5" fill="#e2e8f0" stroke="#64748b" strokeWidth="1.5" />
          <line x1="18" y1="22" x2="26" y2="22" stroke="#0f172a" strokeWidth="1.6" />
          <line x1="22" y1="18" x2="22" y2="26" stroke="#0f172a" strokeWidth="1.6" />
        </svg>
      );
    case "cable_loop":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <circle cx="34" cy="22" r="14" stroke="#cbd5e1" strokeWidth="3" strokeDasharray="3 1" />
          <rect x="13" y="18" width="12" height="8" rx="2" fill="#475569" stroke={color} strokeWidth="1.6" />
        </svg>
      );
    case "resistor_10k":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <line x1="4" y1="22" x2="60" y2="22" stroke="#cbd5e1" strokeWidth="2.2" />
          <rect x="18" y="14" width="28" height="16" rx="6" fill="#d97706" stroke={color} strokeWidth="1.6" />
          <rect x="23" y="14" width="3" height="16" fill="#78350f" />
          <rect x="29" y="14" width="3" height="16" fill="#0f172a" />
          <rect x="35" y="14" width="3" height="16" fill="#f97316" />
          <rect x="40" y="14" width="2.5" height="16" fill="#facc15" />
        </svg>
      );
    case "microsd":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <path d="M18 7H46V37H18V20L15 17V12L18 9V7Z" fill="#0f172a" stroke={color} strokeWidth="2" />
          <rect x="24" y="14" width="16" height="8" rx="1" fill="#dc2626" />
          <rect x="24" y="25" width="16" height="6" rx="1" fill="#334155" />
        </svg>
      );
    case "rpi_touch_35":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="6" y="6" width="52" height="32" rx="4" fill="#0f172a" stroke={color} strokeWidth="2" />
          <rect x="11" y="10" width="42" height="24" rx="2" fill="#020617" stroke="#38bdf8" strokeWidth="1.5" />
          <circle cx="32" cy="22" r="5" stroke="#22d3ee" strokeWidth="1.5" />
        </svg>
      );
    case "usb_hub":
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="14" y="12" width="44" height="20" rx="4" fill="#334155" stroke={color} strokeWidth="2" />
          <path d="M4 22H14" stroke="#94a3b8" strokeWidth="3" />
          <rect x="21" y="18" width="7" height="8" rx="1" fill="#0ea5e9" />
          <rect x="31" y="18" width="7" height="8" rx="1" fill="#0ea5e9" />
          <rect x="41" y="18" width="11" height="8" rx="1" fill="#475569" />
        </svg>
      );
    default:
      return (
        <svg viewBox="0 0 64 44" className={className} fill="none">
          <rect x="8" y="8" width="48" height="28" rx="4" fill="#0f172a" stroke={color} strokeWidth="2" />
          <rect x="22" y="15" width="20" height="14" rx="2" fill="#1e293b" stroke="#94a3b8" strokeWidth="1.5" />
          <circle cx="14" cy="14" r="2" fill="#facc15" />
          <circle cx="50" cy="14" r="2" fill="#facc15" />
          <circle cx="14" cy="30" r="2" fill="#facc15" />
          <circle cx="50" cy="30" r="2" fill="#facc15" />
        </svg>
      );
  }
}

interface ComponentToolbarProps {
  boardId: BoardId;
  accessories: MicrobitAccessorySpec[];
  attachments: MicrobitAttachment[];
  pins: MicrobitPinSpec[];
  selectedAttachmentId: string | null;
  onAddAccessory: (acc: MicrobitAccessorySpec) => void;
  onSelectAttachment: (attId: string | null) => void;
  onRemoveAttachment: (attId: string) => void;
  onChangePin: (attId: string, pin: string) => void;
  onShowInfo: (accId: string | null) => void;
  infoAccId: string | null;
  onCreateCustomPart?: (payload: {
    name: string;
    category: string;
    dimensions_mm: [number, number, number];
    voltage_v: number;
    current_ma: number;
    unit_cost_usd: number;
    protocol: string;
    color_hex: string;
  }) => Promise<void>;
  onExtractDatasheet?: (payload: { filename: string; raw_text: string }) => Promise<void>;
  onDeleteCustomPart?: (partId: string) => Promise<void>;
}

const CATEGORIES = [
  { id: "all", label: "All" },
  { id: "on_hand", label: "On Hand" },
  { id: "hiwonder_kit", label: "Hiwonder Kit" },
  { id: "sensor", label: "Sensors" },
  { id: "robotics", label: "Robotics" },
  { id: "actuator", label: "Actuators" },
  { id: "display", label: "Displays" },
  { id: "audio", label: "Audio" },
  { id: "power", label: "Power & Battery" },
];

export function ComponentToolbar({
  boardId,
  accessories,
  attachments,
  pins,
  selectedAttachmentId,
  onAddAccessory,
  onSelectAttachment,
  onRemoveAttachment,
  onChangePin,
  onShowInfo,
  infoAccId,
  onCreateCustomPart,
  onExtractDatasheet,
  onDeleteCustomPart,
}: ComponentToolbarProps): React.JSX.Element {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [subTab, setSubTab] = useState<"library" | "placed">("library");
  const [showCustomForm, setShowCustomForm] = useState(false);
  const [dsText, setDsText] = useState("");
  const [dsName, setDsName] = useState("sensor_datasheet.txt");
  const [dsBusy, setDsBusy] = useState(false);
  const [cName, setCName] = useState("Custom Sensor");
  const [cCat, setCCat] = useState("sensor");
  const [cW, setCW] = useState(28);
  const [cL, setCL] = useState(20);
  const [cH, setCH] = useState(10);
  const [cVolt, setCVolt] = useState(3.3);
  const [cMa, setCMa] = useState(25);
  const [cCost, setCCost] = useState(5.5);
  const [cProto, setCProto] = useState("I2C");
  const [cColor, setCColor] = useState("#14b8a6");
  const [cSaving, setCSaving] = useState(false);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return accessories.filter((a) => {
      if (category === "on_hand" && !a.in_stock) return false;
      if (category !== "all" && category !== "on_hand" && a.category !== category) return false;
      if (!q) return true;
      return (
        a.name.toLowerCase().includes(q) ||
        (a.summary || "").toLowerCase().includes(q) ||
        (a.ic || "").toLowerCase().includes(q) ||
        (a.vendor || "").toLowerCase().includes(q)
      );
    });
  }, [accessories, category, search]);

  return (
    <div className="flex flex-col gap-2.5">
      {/* Mode switcher: Visual Library vs Placed Parts */}
      <div className="grid grid-cols-2 gap-1 rounded-md border border-white/10 bg-eigenia-obsidian p-1">
        <button
          type="button"
          onClick={() => setSubTab("library")}
          className={cn(
            "rounded px-2 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider transition",
            subTab === "library"
              ? "bg-eigenia-orange text-black"
              : "text-eigenia-muted hover:text-white"
          )}
        >
          Part Library ({accessories.length})
        </button>
        <button
          type="button"
          onClick={() => setSubTab("placed")}
          className={cn(
            "rounded px-2 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider transition",
            subTab === "placed"
              ? "bg-eigenia-sky text-black"
              : "text-eigenia-muted hover:text-white"
          )}
        >
          On Canvas ({attachments.length})
        </button>
      </div>

      {subTab === "library" ? (
        <div className="space-y-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-eigenia-muted" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search Hiwonder, I2C, servo..."
              className="h-7 pl-8 text-xs"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-1">
            <div className="flex flex-wrap gap-1">
              {CATEGORIES.map((cat) => (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => setCategory(cat.id)}
                  className={cn(
                    "rounded border px-2 py-0.5 font-mono text-[10px] transition",
                    category === cat.id
                      ? "border-eigenia-orange bg-eigenia-orange/20 text-eigenia-orange"
                      : "border-white/10 bg-eigenia-obsidian text-eigenia-muted hover:text-white"
                  )}
                >
                  {cat.label}
                </button>
              ))}
            </div>
            {onCreateCustomPart && (
              <Button
                size="sm"
                variant="outline"
                className="h-6 px-2 text-[10px]"
                onClick={() => setShowCustomForm((v) => !v)}
              >
                <Plus className="h-3 w-3" /> {showCustomForm ? "Close" : "Custom Part"}
              </Button>
            )}
          </div>

          {showCustomForm && onCreateCustomPart && (
            <div className="space-y-2 rounded-lg border border-eigenia-sky/30 bg-eigenia-obsidian p-2.5">
              <p className="font-mono text-[10px] font-semibold uppercase tracking-wider text-eigenia-sky">
                Create Custom Hardware Part (mm)
              </p>
              <Input
                value={cName}
                onChange={(e) => setCName(e.target.value)}
                placeholder="Part name (e.g. BME680, Camera, Speaker)"
                className="h-7 text-xs"
              />
              <div className="grid grid-cols-3 gap-1.5">
                <label className="space-y-0.5">
                  <span className="font-mono text-[9px] text-eigenia-muted">W (mm)</span>
                  <Input type="number" min={4} max={250} value={cW} onChange={(e) => setCW(Number(e.target.value))} className="h-7 text-xs" />
                </label>
                <label className="space-y-0.5">
                  <span className="font-mono text-[9px] text-eigenia-muted">L (mm)</span>
                  <Input type="number" min={4} max={250} value={cL} onChange={(e) => setCL(Number(e.target.value))} className="h-7 text-xs" />
                </label>
                <label className="space-y-0.5">
                  <span className="font-mono text-[9px] text-eigenia-muted">H (mm)</span>
                  <Input type="number" min={2} max={150} value={cH} onChange={(e) => setCH(Number(e.target.value))} className="h-7 text-xs" />
                </label>
              </div>
              <div className="grid grid-cols-3 gap-1.5">
                <label className="space-y-0.5">
                  <span className="font-mono text-[9px] text-eigenia-muted">Volts</span>
                  <Input type="number" step={0.1} min={1.8} max={24} value={cVolt} onChange={(e) => setCVolt(Number(e.target.value))} className="h-7 text-xs" />
                </label>
                <label className="space-y-0.5">
                  <span className="font-mono text-[9px] text-eigenia-muted">Peak mA</span>
                  <Input type="number" min={0} max={5000} value={cMa} onChange={(e) => setCMa(Number(e.target.value))} className="h-7 text-xs" />
                </label>
                <label className="space-y-0.5">
                  <span className="font-mono text-[9px] text-eigenia-muted">USD $</span>
                  <Input type="number" step={0.5} min={0} value={cCost} onChange={(e) => setCCost(Number(e.target.value))} className="h-7 text-xs" />
                </label>
              </div>
              <div className="grid grid-cols-3 gap-1.5">
                <select
                  value={cCat}
                  onChange={(e) => setCCat(e.target.value)}
                  className="h-7 rounded border border-white/10 bg-eigenia-shell px-1.5 text-[11px] text-white"
                >
                  <option value="sensor">Sensor</option>
                  <option value="actuator">Actuator</option>
                  <option value="display">Display</option>
                  <option value="audio">Audio</option>
                  <option value="power">Power</option>
                  <option value="helper">Helper</option>
                </select>
                <select
                  value={cProto}
                  onChange={(e) => setCProto(e.target.value)}
                  className="h-7 rounded border border-white/10 bg-eigenia-shell px-1.5 text-[11px] text-white"
                >
                  <option value="I2C">I2C</option>
                  <option value="Digital GPIO">GPIO</option>
                  <option value="PWM (50Hz)">PWM</option>
                  <option value="UART">UART</option>
                  <option value="SPI">SPI</option>
                </select>
                <input
                  type="color"
                  value={cColor}
                  onChange={(e) => setCColor(e.target.value)}
                  className="h-7 w-full cursor-pointer rounded border border-white/10 bg-eigenia-shell p-0.5"
                />
              </div>
              <Button
                size="sm"
                className="h-7 w-full text-xs"
                disabled={cSaving || !cName.trim()}
                onClick={async () => {
                  setCSaving(true);
                  try {
                    await onCreateCustomPart({
                      name: cName.trim(),
                      category: cCat,
                      dimensions_mm: [cW, cL, cH],
                      voltage_v: cVolt,
                      current_ma: cMa,
                      unit_cost_usd: cCost,
                      protocol: cProto,
                      color_hex: cColor,
                    });
                    setShowCustomForm(false);
                  } finally {
                    setCSaving(false);
                  }
                }}
              >
                {cSaving ? "Saving..." : "Save Custom Part to Library"}
              </Button>
              {onExtractDatasheet && (
                <div className="mt-2 flex flex-col gap-1.5 border-t border-white/10 pt-2">
                  <span className="font-mono text-[9px] uppercase tracking-wider text-eigenia-orange">
                    Or Paste Datasheet Spec Text (Auto-Extract)
                  </span>
                  <Input
                    value={dsName}
                    onChange={(e) => setDsName(e.target.value)}
                    placeholder="Filename (e.g. bme680_spec.txt)"
                    className="h-6 text-[11px]"
                  />
                  <textarea
                    value={dsText}
                    onChange={(e) => setDsText(e.target.value)}
                    rows={2}
                    placeholder="e.g. 25.4x25.4x4.5 mm, 3.3V, 12mA, I2C 0x77..."
                    className="w-full rounded border border-white/10 bg-eigenia-shell p-1.5 font-mono text-[10px] text-white"
                  />
                  <Button
                    size="sm"
                    variant="secondary"
                    className="h-6 w-full text-[10px]"
                    disabled={dsBusy || !dsText.trim()}
                    onClick={async () => {
                      setDsBusy(true);
                      try {
                        await onExtractDatasheet({ filename: dsName.trim() || "datasheet.txt", raw_text: dsText.trim() });
                        setDsText("");
                        setShowCustomForm(false);
                      } finally {
                        setDsBusy(false);
                      }
                    }}
                  >
                    {dsBusy ? "Extracting..." : "Datasheet -> Custom Part & Driver"}
                  </Button>
                </div>
              )}
            </div>
          )}

          <div className="max-h-[460px] space-y-1.5 overflow-y-auto pr-1">
            {filtered.map((acc) => {
              const dims = acc.dimensions_mm;
              const dimText = dims ? `${dims[0]}×${dims[1]}×${dims[2]} mm` : "Metric 3D";
              const isExpanded = infoAccId === acc.id;
              return (
                <div
                  key={acc.id}
                  draggable
                  onDragStart={(e) => {
                    e.dataTransfer.setData("text/plain", acc.id);
                    e.dataTransfer.effectAllowed = "copy";
                  }}
                  className="group rounded-lg border border-white/10 bg-eigenia-obsidian p-2 transition hover:border-eigenia-orange/60"
                >
                  <div className="flex items-start gap-2">
                    <div className="flex shrink-0 flex-col items-center gap-1 rounded border border-white/10 bg-eigenia-shell p-1">
                      <HardwarePartSvgIcon kind={acc.svg_icon_kind} color={acc.color_hex} className="h-9 w-12" />
                      <span className="font-mono text-[8px] text-eigenia-muted">{dimText}</span>
                    </div>

                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex items-start justify-between gap-1">
                        <div className="flex items-center gap-1 min-w-0">
                          <GripVertical className="h-3 w-3 shrink-0 text-eigenia-muted" />
                          <span className="truncate text-[11px] font-semibold text-white">
                            {acc.name}
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={() => onShowInfo(isExpanded ? null : acc.id)}
                          className="shrink-0 text-eigenia-muted hover:text-eigenia-sky"
                          title="Specs & wiring notes"
                        >
                          <HelpCircle className="h-3.5 w-3.5" />
                        </button>
                      </div>

                      <p className="line-clamp-2 text-[10px] leading-snug text-eigenia-muted">
                        {acc.summary}
                      </p>

                      <div className="flex flex-wrap items-center justify-between gap-1 pt-0.5">
                        <div className="flex flex-wrap gap-1">
                          <Badge variant={acc.requires_5v && boardId === "microbit_v2" ? "amber" : "neutral"}>
                            {acc.requires_5v ? "5V" : "3.3V"}
                          </Badge>
                          {acc.protocol && <Badge variant="sky">{acc.protocol}</Badge>}
                          {acc.in_stock && (
                            <Badge
                              variant="neutral"
                              className="border-emerald-500/40 bg-emerald-950/70 text-emerald-300"
                            >
                              On hand{acc.on_hand_qty && acc.on_hand_qty > 1 ? ` ×${acc.on_hand_qty}` : ""}
                            </Badge>
                          )}
                          {!acc.in_stock && acc.order_status && (
                            <Badge variant="amber">{acc.order_status}</Badge>
                          )}
                        </div>
                        <div className="flex items-center gap-1">
                          {acc.custom && onDeleteCustomPart && (
                            <Button
                              size="sm"
                              variant="ghost"
                              className="h-6 px-1.5 text-rose-400 hover:text-rose-300"
                              title="Delete custom part"
                              onClick={() => void onDeleteCustomPart(acc.id)}
                            >
                              <Trash2 className="h-3 w-3" />
                            </Button>
                          )}
                          <Button
                            size="sm"
                            variant="secondary"
                            className="h-6 px-2 text-[10px]"
                            onClick={() => onAddAccessory(acc)}
                          >
                            <Plus className="h-3 w-3" /> Place
                          </Button>
                        </div>
                      </div>
                    </div>
                  </div>

                  {isExpanded && (
                    <div className="mt-2 space-y-1 rounded border border-white/10 bg-eigenia-shell p-2 text-[10px] text-eigenia-muted">
                      <div className="font-mono text-white">
                        {acc.ic} · {dimText} {acc.mass_g ? `· ${acc.mass_g}g` : ""}
                      </div>
                      {acc.how_it_works && <p>{acc.how_it_works}</p>}
                      <p className="text-eigenia-amber">{acc.power_note}</p>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="max-h-[480px] space-y-1.5 overflow-y-auto pr-1">
          {attachments.length === 0 ? (
            <div className="rounded-lg border border-dashed border-white/15 bg-eigenia-obsidian p-4 text-center text-xs text-eigenia-muted">
              Drag any module from <b>Part Library</b> onto the 3D canvas or click <b>Place</b>.
            </div>
          ) : (
            attachments.map((att) => {
              const spec = accessories.find((a) => a.id === att.accessory_id);
              const isSelected = selectedAttachmentId === att.id;
              const pos = att.position_mm || [0, -35, 0];
              return (
                <div
                  key={att.id}
                  onClick={() => onSelectAttachment(isSelected ? null : att.id)}
                  className={cn(
                    "cursor-pointer rounded-lg border p-2 transition",
                    isSelected
                      ? "border-eigenia-orange bg-eigenia-orange/10"
                      : "border-white/10 bg-eigenia-obsidian hover:border-white/25"
                  )}
                >
                  <div className="flex items-center gap-2">
                    <HardwarePartSvgIcon
                      kind={spec?.svg_icon_kind}
                      color={spec?.color_hex}
                      className="h-7 w-10 shrink-0"
                    />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-1">
                        <span className="truncate text-[11px] font-semibold text-white">
                          {att.label}
                        </span>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            onRemoveAttachment(att.id);
                          }}
                          className="text-eigenia-muted hover:text-eigenia-fault"
                          title="Remove from canvas"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <div className="mt-1 flex items-center justify-between gap-1 font-mono text-[10px]">
                        <span className="flex items-center gap-1 text-eigenia-muted">
                          <Move className="h-2.5 w-2.5 text-eigenia-sky" />
                          ({pos[0]}, {pos[1]}) mm
                        </span>
                        <select
                          value={att.pin}
                          onClick={(e) => e.stopPropagation()}
                          onChange={(e) => onChangePin(att.id, e.target.value)}
                          className="rounded border border-white/15 bg-eigenia-shell px-1.5 py-0.5 font-mono text-[10px] text-white"
                        >
                          {pins.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.id}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      )}
    </div>
  );
}
