"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, BookOpen, CheckCircle2, Compass, Layers, SlidersHorizontal } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  TopologyFlowCanvas,
  type TopologyEdgeSpec,
  type TopologyNodeSpec,
} from "@/components/ui/TopologyFlowCanvas";
import type { StudioModuleId } from "@/config/studioModules";
import { useStudioModules } from "@/context/StudioModuleContext";

export interface WikiSiteTreeFlowProps {
  onOpenWikiPage?: (slug: string) => void;
}

interface SiteNodeDetail {
  id: string;
  route: string | null;
  moduleId: StudioModuleId | null;
  moduleLabel: string;
  label: string;
  subtitle: string;
  category: string;
  metric: string;
  status: "ok" | "warning" | "idle";
  x: number;
  y: number;
  description: string;
  queryTabs: string[];
  apiPrefixes: string[];
  wikiSlug: string;
}

const SITE_NODES: SiteNodeDetail[] = [
  // Column 1: Module 1 — Core System & Governance (core_system, 5 routes)
  {
    id: "route-welcome",
    route: "/welcome",
    moduleId: "core_system",
    moduleLabel: "Core System",
    label: "Maker Showcase",
    subtitle: "/welcome",
    category: "Core System",
    metric: "3D + Early Bird",
    status: "ok",
    x: 20,
    y: 20,
    description:
      "Full-bleed interactive PuppyPi Pro 3D showcase, React Flow architecture explorer, and First-50 Early Bird Maker Founders reservation.",
    queryTabs: [],
    apiPrefixes: ["/api/early-bird/*"],
    wikiSlug: "00-introduction",
  },
  {
    id: "route-home",
    route: "/",
    moduleId: "core_system",
    moduleLabel: "Core System",
    label: "Mission Control",
    subtitle: "/ (Command Home)",
    category: "Core System",
    metric: "5 Profiles",
    status: "ok",
    x: 20,
    y: 135,
    description:
      "Fleet overview, 1-click Workspace Profile & Module Switcher, PuppyPi LAN discovery, live robot cards, room coverage metrics, and spatial alerts.",
    queryTabs: [],
    apiPrefixes: ["/api/studio/modules", "/api/robots/*", "/api/spaces/*"],
    wikiSlug: "04-user-directions",
  },
  {
    id: "route-catalog",
    route: "/catalog",
    moduleId: "core_system",
    moduleLabel: "Core System",
    label: "Fleet BOM & SBOM",
    subtitle: "/catalog",
    category: "Core System",
    metric: "3D Pi 5 Twin",
    status: "ok",
    x: 20,
    y: 250,
    description:
      "3D Raspberry Pi 5 BOM Twin + React Flow USB/PMIC Bus Graph, CycloneDX SBOM, Safe Updates with Docker rollback, and 1-click Pi 5 log cleanup.",
    queryTabs: ["?focus=ld19_lidar_module"],
    apiPrefixes: ["/api/robots/*/hardware-diagnostics", "/api/robots/*/updates/*", "/api/robots/*/maintenance/*"],
    wikiSlug: "05-admin-guide",
  },
  {
    id: "route-config",
    route: "/config",
    moduleId: "core_system",
    moduleLabel: "Core System",
    label: "Config & Admin",
    subtitle: "/config",
    category: "Core System",
    metric: "ROS 1 <-> 2 + Policy",
    status: "ok",
    x: 20,
    y: 365,
    description:
      "Fernet-encrypted OpenRouter key & 500+ model picker, PolicyGate audit verification, PuppyPi Wi-Fi/SSH/ROS 1↔2 auto-boot, and PostgreSQL 18 storage.",
    queryTabs: ["?tab=ai", "?tab=robot", "?tab=databases"],
    apiPrefixes: ["/api/admin/*", "/api/policy/*", "/api/studio/modules", "/api/robots/*/config/*"],
    wikiSlug: "05-admin-guide",
  },
  {
    id: "route-wiki",
    route: "/wiki",
    moduleId: "core_system",
    moduleLabel: "Core System",
    label: "Wiki & Wizard",
    subtitle: "/wiki",
    category: "Core System",
    metric: "4-Step Wizard",
    status: "ok",
    x: 20,
    y: 480,
    description:
      "Interactive 4-Step Maker Onboarding Wizard with 1-click Workspace Profile recommendations, live readiness probe, Markdown docs, 19-route site tree, and support FAQ.",
    queryTabs: ["?tab=wizard", "?tab=docs", "?tab=sitetree", "?tab=support"],
    apiPrefixes: ["/api/wiki/*", "/health"],
    wikiSlug: "08-site-tree",
  },

  // Column 2: Module 2 — Robot Ops & Telemetry (robot_ops, 4 routes)
  {
    id: "route-control",
    route: "/control",
    moduleId: "robot_ops",
    moduleLabel: "Robot Ops",
    label: "Robot Control & FPV",
    subtitle: "/control",
    category: "Robot Ops",
    metric: "0.5s Dead-Man",
    status: "ok",
    x: 280,
    y: 20,
    description:
      "Sticky live FPV camera & 0.5 s dead-man velocity pad paired with 38 verified PuppyPi ActionGroups, gait/servo sliders, RGB LEDs, OLED & buzzer.",
    queryTabs: ["?tab=actions", "?tab=motion", "?tab=peripherals"],
    apiPrefixes: ["/api/robots/*/control/*", "/api/robots/*/video/*"],
    wikiSlug: "04-user-directions",
  },
  {
    id: "route-patrol",
    route: "/patrol",
    moduleId: "robot_ops",
    moduleLabel: "Robot Ops",
    label: "Patrol & Explorer",
    subtitle: "/patrol",
    category: "Robot Ops",
    metric: "VFH + RTH",
    status: "ok",
    x: 280,
    y: 145,
    description:
      "2D waypoint patrol planner + Autonomous Frontier Dark-Zone Explorer, 5-sector LD19 obstacle guard, live FPV PiP, and low-battery Return-to-Home.",
    queryTabs: ["?tab=patrol", "?tab=explore"],
    apiPrefixes: ["/api/robots/*/patrol/*", "/api/robots/*/explore/*"],
    wikiSlug: "04-user-directions",
  },
  {
    id: "route-explore",
    route: "/explore",
    moduleId: "robot_ops",
    moduleLabel: "Robot Ops",
    label: "Autonomous Explore",
    subtitle: "/explore",
    category: "Robot Ops",
    metric: "Frontier Map",
    status: "ok",
    x: 280,
    y: 270,
    description:
      "Dedicated full-canvas frontier exploration workspace tracking coverage metrics, dark-zone targets, multi-pitch sweeps, and automatic 2S LiPo RTH.",
    queryTabs: [],
    apiPrefixes: ["/api/robots/*/explore/*", "/api/lidar/*"],
    wikiSlug: "04-user-directions",
  },
  {
    id: "route-playback",
    route: "/playback",
    moduleId: "robot_ops",
    moduleLabel: "Robot Ops",
    label: "Telemetry Playback",
    subtitle: "/playback",
    category: "Robot Ops",
    metric: "Foxglove .mcap",
    status: "ok",
    x: 280,
    y: 395,
    description:
      "Record live/simulator missions, scrub synchronized 2D LiDAR & trajectory frames at 0.25x–4x, inspect PolicyGate pins, and import/export .mcap files.",
    queryTabs: [],
    apiPrefixes: ["/api/telemetry/*", "/api/policy/*"],
    wikiSlug: "03-capabilities-guide",
  },

  // Column 3: Module 3 — 3D Spatial Twin & SLAM (spatial_twin, 4 routes)
  {
    id: "route-twin",
    route: "/twin",
    moduleId: "spatial_twin",
    moduleLabel: "Spatial 3D",
    label: "Spatial LiDAR Twin",
    subtitle: "/twin",
    category: "Spatial 3D",
    metric: "2D + 3D + .GLB",
    status: "ok",
    x: 540,
    y: 20,
    description:
      "Synchronized 2D LD19 Tactical Radar, 3D Three.js & Babylon.js 9 PBR Twin, Camera+LiDAR+Depth Anything V2 wall fusion, and 1-click Full-Room .glb export.",
    queryTabs: [],
    apiPrefixes: ["/api/lidar/*", "/api/spaces/*/reconstruct/*"],
    wikiSlug: "03-capabilities-guide",
  },
  {
    id: "route-slam",
    route: "/slam",
    moduleId: "spatial_twin",
    moduleLabel: "Spatial 3D",
    label: "SLAM Mapping Studio",
    subtitle: "/slam",
    category: "Spatial 3D",
    metric: "Occupancy Grid",
    status: "ok",
    x: 540,
    y: 145,
    description:
      "Live ROS 2 Humble Occupancy-Grid SLAM (slam_toolbox / hiwonder_slam) on LD19 360° LiDAR with mapped-area telemetry and 1-click Export to 3D Twin .glb.",
    queryTabs: [],
    apiPrefixes: ["/api/slam/*", "/api/lidar/*"],
    wikiSlug: "03-capabilities-guide",
  },
  {
    id: "route-room-studio",
    route: "/room-studio",
    moduleId: "spatial_twin",
    moduleLabel: "Spatial 3D",
    label: "Room Twin Studio",
    subtitle: "/room-studio",
    category: "Spatial 3D",
    metric: "Photo -> .GLB",
    status: "ok",
    x: 540,
    y: 270,
    description:
      "Full-bleed Three.js Photo-to-3D PBR .glb & 3DGS room composer with OpenRouter Vision object boxing, TransformControls, and Next-Best-View Ghost Coach.",
    queryTabs: [],
    apiPrefixes: ["/api/room-studio/*", "/api/spaces/*"],
    wikiSlug: "03-capabilities-guide",
  },
  {
    id: "route-overwatch",
    route: "/overwatch",
    moduleId: "spatial_twin",
    moduleLabel: "Spatial 3D",
    label: "Overwatch Cameras",
    subtitle: "/overwatch",
    category: "Spatial 3D",
    metric: "Multi-Cam BEV",
    status: "ok",
    x: 540,
    y: 395,
    description:
      "Multi-camera WebRTC + Pi 5 4K puller stage with Shapely dead-zone polygons, GDOP Placement Advisor, AprilTag solvePnP / 4-point floor homography, and ROI loupe.",
    queryTabs: [],
    apiPrefixes: ["/api/overwatch/*", "/api/vision/*"],
    wikiSlug: "03-capabilities-guide",
  },

  // Column 4: Module 4 — Hardware, EDA & Fabrication (hardware_cad, 3 routes)
  {
    id: "route-microbit",
    route: "/microbit",
    moduleId: "hardware_cad",
    moduleLabel: "Hardware & CAD",
    label: "Hardware & CAD Lab",
    subtitle: "/microbit",
    category: "Hardware & CAD",
    metric: "CAD + PCB + 28 Tools",
    status: "ok",
    x: 800,
    y: 50,
    description:
      "5-stage prototyping for micro:bit, Pi 5 & PuppyPi: ERC Schematic, manifold3d + build123d split-lid CAD (.STEP/.3MF), 2-layer Carrier PCB Gerbers/KiCad & 28-Tool Copilot.",
    queryTabs: [],
    apiPrefixes: ["/api/microbit/*", "/api/policy/*"],
    wikiSlug: "03-capabilities-guide",
  },
  {
    id: "route-architect",
    route: "/architect",
    moduleId: "hardware_cad",
    moduleLabel: "Hardware & CAD",
    label: "Lab Architect",
    subtitle: "/architect",
    category: "Hardware & CAD",
    metric: "5-Tier AI",
    status: "ok",
    x: 800,
    y: 195,
    description:
      "Human-AI hardware co-design with 5-tier creativity dial, 2D wiring + 3D assembly, Lab Inventory, auto fleet sync, and 100% cloud-free local camera bridges.",
    queryTabs: ["?tab=studio", "?tab=ideas", "?tab=inventory", "?tab=profiles", "?tab=blueprints"],
    apiPrefixes: ["/api/architect/*", "/api/inventory/*", "/api/devices/*"],
    wikiSlug: "03-capabilities-guide",
  },
  {
    id: "route-flash",
    route: "/flash",
    moduleId: "hardware_cad",
    moduleLabel: "Hardware & CAD",
    label: "Device Flasher",
    subtitle: "/flash",
    category: "Hardware & CAD",
    metric: "Pi / ESP32 / uBit",
    status: "ok",
    x: 800,
    y: 340,
    description:
      "Unified OS & firmware flasher for Raspberry Pi OS, ROS 2 Humble images, MicroPython, ESP32/ESPHome, and BBC micro:bit DAPLink USB targets.",
    queryTabs: [],
    apiPrefixes: ["/api/flasher/*", "/api/devices/*"],
    wikiSlug: "05-admin-guide",
  },

  // Column 5: Module 5 — AI Vision, Voice & Knowledge (ai_cognition, 3 routes)
  {
    id: "route-vision",
    route: "/vision",
    moduleId: "ai_cognition",
    moduleLabel: "AI & Knowledge",
    label: "AI Vision & Memory",
    subtitle: "/vision",
    category: "AI & Knowledge",
    metric: "YOLO + Face ID",
    status: "ok",
    x: 1060,
    y: 50,
    description:
      "YuNet + SFace 128-D face recognition, YOLO11n animals/objects, click-to-track, Line Follow v2, Bento/Grid/Line Spatial Memory Pro, and Sentry Guard.",
    queryTabs: ["?tab=live", "?tab=memory", "?tab=sentry"],
    apiPrefixes: ["/api/robots/*/ai-vision/*", "/api/people/*", "/api/spatial-memory/*"],
    wikiSlug: "03-capabilities-guide",
  },
  {
    id: "route-voice",
    route: "/voice",
    moduleId: "ai_cognition",
    moduleLabel: "AI & Knowledge",
    label: "Voice & OX",
    subtitle: "/voice",
    category: "AI & Knowledge",
    metric: "7-Stage Flow",
    status: "ok",
    x: 1060,
    y: 195,
    description:
      "Hands-free Hey OX wake word, Faster-Whisper STT, OpenRouter LLM personas, Piper/Edge neural TTS, WonderEcho Pro ALSA EQ, and OpenClaw MCP bridge.",
    queryTabs: ["?tab=studio", "?tab=chat", "?tab=personalities", "?tab=pipeline", "?tab=diagnostics"],
    apiPrefixes: ["/api/robots/*/voice/*", "/api/agent/*"],
    wikiSlug: "03-capabilities-guide",
  },
  {
    id: "route-graph",
    route: "/graph",
    moduleId: "ai_cognition",
    moduleLabel: "AI & Knowledge",
    label: "Knowledge Graph",
    subtitle: "/graph",
    category: "AI & Knowledge",
    metric: "G_CPDT + Vec",
    status: "ok",
    x: 1060,
    y: 340,
    description:
      "Interactive cyber-physical asset & dark-zone graph powered by Neo4j 5 and PostgreSQL 18 halfvec pgvector semantic search + RAG reindexing.",
    queryTabs: [],
    apiPrefixes: ["/api/spaces/*/graph", "/api/equipment/search", "/api/policy/knowledge/*"],
    wikiSlug: "01-onboarding-principal",
  },

  // Column 6: Backend Core Engines & Persistence (4 live subsystems)
  {
    id: "engine-rosbridge",
    route: null,
    moduleId: null,
    moduleLabel: "Backend Core",
    label: "ROS 2, SSH & MCAP",
    subtitle: "ROSBridge · LD19 · Flasher",
    category: "Backend",
    metric: "6.9 Hz /scan",
    status: "ok",
    x: 1320,
    y: 20,
    description:
      "Auto-attaching ROSBridge WebSocket client with type-mismatch watchdog, stdlib PTY SSH manager, LD19 deduplication, and Foxglove .mcap telemetry recorder.",
    queryTabs: [],
    apiPrefixes: ["/api/lidar/*", "/api/robots/*", "/api/slam/*", "/api/telemetry/*", "/api/flasher/*"],
    wikiSlug: "06-developer-guide",
  },
  {
    id: "engine-ai",
    route: null,
    moduleId: null,
    moduleLabel: "Backend Core",
    label: "AI, CAD & PolicyGate",
    subtitle: "28 Tools · PCB · Vision",
    category: "Backend",
    metric: "28-Tool Airlock",
    status: "ok",
    x: 1320,
    y: 155,
    description:
      "TwinScanToolRegistry (28 MCP/Agent tools) behind PolicyGate JIT airlock, YOLO11n/SFace/Depth V2, PcbExporter (RS-274X/KiCad), and Overwatch triangulation.",
    queryTabs: [],
    apiPrefixes: ["/api/microbit/*", "/api/policy/*", "/api/vision/*", "/api/overwatch/*", "/api/room-studio/*"],
    wikiSlug: "06-developer-guide",
  },
  {
    id: "engine-pg18",
    route: null,
    moduleId: null,
    moduleLabel: "Backend Core",
    label: "PostgreSQL 18",
    subtitle: "pgvector · RLS Audit · MCAP",
    category: "Storage",
    metric: "100% Local",
    status: "ok",
    x: 1320,
    y: 290,
    description:
      "Primary relational + vector + binary database storing rooms, Spatial Memory, SHA-256 hash-chained AuditStore, JIT leases, .mcap sessions, and Studio modules.",
    queryTabs: [],
    apiPrefixes: ["/api/files/*", "/api/telemetry/*", "/api/policy/*", "/api/studio/modules"],
    wikiSlug: "05-admin-guide",
  },
  {
    id: "engine-neo4j",
    route: null,
    moduleId: null,
    moduleLabel: "Backend Core",
    label: "Neo4j 5 Graph",
    subtitle: "G_CPDT + Hardware RAG",
    category: "Storage",
    metric: "Cypher Sync",
    status: "ok",
    x: 1320,
    y: 425,
    description:
      "Maintains Facility → Space → Equipment → Robot → DarkZone topology alongside Hardware/CAD compatibility edges for hybrid pgvector + Neo4j RAG.",
    queryTabs: [],
    apiPrefixes: ["/api/spaces/*/graph", "/api/admin/reconcile-neo4j", "/api/policy/knowledge/*"],
    wikiSlug: "01-onboarding-principal",
  },
];

const SITE_EDGES: TopologyEdgeSpec[] = [
  // Core System flow
  { id: "e-w-h", source: "route-welcome", target: "route-home", label: "Launch", status: "ok", animated: true },
  { id: "e-w-wk", source: "route-welcome", target: "route-wiki", label: "Wizard", status: "ok" },
  { id: "e-h-cat", source: "route-home", target: "route-catalog", status: "ok" },
  { id: "e-h-cfg", source: "route-home", target: "route-config", status: "ok" },
  { id: "e-cat-ros", source: "route-catalog", target: "engine-rosbridge", label: "Pi 5 SSH", status: "ok" },
  { id: "e-cfg-pg", source: "route-config", target: "engine-pg18", label: "Modules/Secrets", status: "ok" },

  // Robot Ops column
  { id: "e-h-ctrl", source: "route-home", target: "route-control", label: "Robot Ops", status: "ok" },
  { id: "e-ctrl-pat", source: "route-control", target: "route-patrol", status: "ok" },
  { id: "e-pat-exp", source: "route-patrol", target: "route-explore", status: "ok" },
  { id: "e-exp-pb", source: "route-explore", target: "route-playback", label: ".mcap", status: "ok" },
  { id: "e-ctrl-ros", source: "route-control", target: "engine-rosbridge", label: "cmd_vel", status: "ok", animated: true },
  { id: "e-pat-ros", source: "route-patrol", target: "engine-rosbridge", label: "VFH/RTH", status: "ok" },
  { id: "e-pb-pg", source: "route-playback", target: "engine-pg18", label: "/api/telemetry", status: "ok", animated: true },

  // Spatial 3D column
  { id: "e-h-twin", source: "route-home", target: "route-twin", label: "Spatial 3D", status: "ok" },
  { id: "e-slam-twin", source: "route-slam", target: "route-twin", label: "Export .glb", status: "ok", animated: true },
  { id: "e-twin-ros", source: "route-twin", target: "engine-rosbridge", label: "/scan", status: "ok", animated: true },
  { id: "e-slam-ros", source: "route-slam", target: "engine-rosbridge", label: "/api/slam", status: "ok" },
  { id: "e-rs-ai", source: "route-room-studio", target: "engine-ai", label: "Photo->3D", status: "ok" },
  { id: "e-ow-ai", source: "route-overwatch", target: "engine-ai", label: "GDOP/PnP", status: "ok" },

  // Hardware & CAD column
  { id: "e-h-ubit", source: "route-home", target: "route-microbit", label: "Hardware & CAD", status: "ok" },
  { id: "e-ubit-ai", source: "route-microbit", target: "engine-ai", label: "28 Tools + PCB", status: "ok", animated: true },
  { id: "e-ubit-pg", source: "route-microbit", target: "engine-pg18", label: "CAD / Gerbers", status: "ok" },
  { id: "e-arch-ai", source: "route-architect", target: "engine-ai", label: "Co-Design", status: "ok" },
  { id: "e-fl-ros", source: "route-flash", target: "engine-rosbridge", label: "/api/flasher", status: "ok" },

  // AI & Knowledge column
  { id: "e-h-vis", source: "route-home", target: "route-vision", label: "AI & Knowledge", status: "ok" },
  { id: "e-vis-ai", source: "route-vision", target: "engine-ai", label: "YOLO+SFace", status: "ok", animated: true },
  { id: "e-vis-pg", source: "route-vision", target: "engine-pg18", label: "Memory", status: "ok" },
  { id: "e-voi-ai", source: "route-voice", target: "engine-ai", label: "STT/LLM/TTS", status: "ok" },
  { id: "e-gr-neo", source: "route-graph", target: "engine-neo4j", label: "G_CPDT", status: "ok", animated: true },
  { id: "e-gr-pg", source: "route-graph", target: "engine-pg18", label: "pgvector", status: "ok" },
];

export function WikiSiteTreeFlow({ onOpenWikiPage }: WikiSiteTreeFlowProps): React.JSX.Element {
  const [selectedId, setSelectedId] = useState<string>("route-twin");
  const { isRouteActive, activateRoute, setDrawerOpen } = useStudioModules();

  const flowNodes = useMemo<TopologyNodeSpec[]>(
    () =>
      SITE_NODES.map((n) => ({
        id: n.id,
        label: n.label,
        subtitle: n.subtitle,
        category: n.category,
        metric: n.metric,
        status: n.route && !isRouteActive(n.route) ? "idle" : n.status,
        x: n.x,
        y: n.y,
      })),
    [isRouteActive]
  );

  const selected = useMemo(
    () => SITE_NODES.find((n) => n.id === selectedId) ?? SITE_NODES[0],
    [selectedId]
  );

  const selectedRouteActive = selected.route ? isRouteActive(selected.route) : true;

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
      <div className="xl:col-span-8">
        <TopologyFlowCanvas
          title="Eigenia TwinScan — 19 Live Routes Across 5 Studio Modules & 4 Core Engines"
          nodes={flowNodes}
          edges={SITE_EDGES}
          selectedNodeId={selectedId}
          onSelectNode={setSelectedId}
          heightClassName="h-[640px]"
          legend={false}
        />
      </div>

      <div className="xl:col-span-4">
        <Card className="h-full border-eigenia-sky/35">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge variant="default">{selected.moduleLabel}</Badge>
                <Badge variant="sky">{selected.metric}</Badge>
              </div>
              {selected.route && (
                <Badge variant={selectedRouteActive ? "sky" : "amber"}>
                  {selectedRouteActive ? "Module Active" : "Module Off"}
                </Badge>
              )}
            </div>
            <CardTitle className="mt-2 flex items-center gap-2 text-base">
              <Compass className="h-4 w-4 text-eigenia-orange" />
              {selected.label}
            </CardTitle>
            <div className="font-mono text-xs text-eigenia-sky">{selected.subtitle}</div>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-xs leading-relaxed text-eigenia-ink">{selected.description}</p>

            {selected.queryTabs.length > 0 && (
              <div className="space-y-1.5">
                <div className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider text-eigenia-muted">
                  <Layers className="h-3 w-3 text-eigenia-orange" />
                  Deep-Link Tabs
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {selected.queryTabs.map((qt) => (
                    <Link
                      key={qt}
                      href={`${selected.route ?? "/"}${qt}`}
                      className="rounded border border-white/15 bg-eigenia-obsidian px-2 py-0.5 font-mono text-[10px] text-eigenia-sky hover:border-eigenia-orange hover:text-white"
                    >
                      {qt}
                    </Link>
                  ))}
                </div>
              </div>
            )}

            <div className="space-y-1.5">
              <div className="font-mono text-[10px] uppercase tracking-wider text-eigenia-muted">
                Backend API Prefixes
              </div>
              <div className="flex flex-wrap gap-1.5">
                {selected.apiPrefixes.map((api) => (
                  <span
                    key={api}
                    className="rounded border border-white/10 bg-eigenia-obsidian px-2 py-0.5 font-mono text-[10px] text-eigenia-ink"
                  >
                    {api}
                  </span>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 border-t border-white/10 pt-3">
              {selected.route && !selectedRouteActive && (
                <Button
                  size="sm"
                  variant="sky"
                  onClick={() => void activateRoute(selected.route!)}
                  className="w-full"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Activate {selected.moduleLabel} Route
                </Button>
              )}
              {selected.route && (
                <Button size="sm" variant="default" asChild className="flex-1">
                  <Link href={selected.route}>
                    Launch Workspace
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </Button>
              )}
              {onOpenWikiPage && (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => onOpenWikiPage(selected.wikiSlug)}
                  className="flex-1"
                >
                  <BookOpen className="h-3.5 w-3.5" />
                  Open Wiki Doc
                </Button>
              )}
              <Button
                size="sm"
                variant="outline"
                onClick={() => setDrawerOpen(true)}
                className="w-full"
              >
                <SlidersHorizontal className="h-3.5 w-3.5" />
                Manage Studio Modules
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
