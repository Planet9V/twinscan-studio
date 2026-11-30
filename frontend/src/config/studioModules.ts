export type StudioModuleId =
  | "robot_ops"
  | "spatial_twin"
  | "hardware_cad"
  | "ai_cognition"
  | "core_system";

export type StudioPresetId =
  | "guided_starter"
  | "hardware_maker"
  | "robot_operator"
  | "spatial_scanner"
  | "full_studio";

export interface StudioSubmoduleDef {
  id: string;
  label: string;
  shortLabel: string;
  route: string | null;
  kind: "route" | "feature";
  description: string;
  iconName: string;
}

export interface StudioModuleDef {
  id: StudioModuleId;
  title: string;
  shortTitle: string;
  tagline: string;
  howItWorks: string;
  hardwareNote: string;
  locked?: boolean;
  requiresRobotPolling: boolean;
  submodules: StudioSubmoduleDef[];
}

export interface StudioPresetDef {
  id: StudioPresetId;
  label: string;
  description: string;
  activeModules: StudioModuleId[];
  activeSubmodules: string[];
}

export const STUDIO_MODULES: StudioModuleDef[] = [
  {
    id: "robot_ops",
    title: "Robot Ops & Telemetry",
    shortTitle: "Robot Ops",
    tagline: "Drive PuppyPi live, run patrol or autonomous explore, and record/replay MCAP telemetry.",
    howItWorks:
      "Connects over ROSBridge and SSH with a 0.5s dead-man safety switch while capturing synchronized LiDAR, pose, battery, and PolicyGate frames into portable .mcap files.",
    hardwareNote: "Simulator Built-In · Robot LAN Optional",
    requiresRobotPolling: true,
    submodules: [
      {
        id: "control",
        label: "Drive & FPV",
        shortLabel: "Drive",
        route: "/control",
        kind: "route",
        description: "Live FPV drive pad, gait/stance presets, and body action groups.",
        iconName: "gamepad",
      },
      {
        id: "patrol",
        label: "Waypoint Patrol",
        shortLabel: "Patrol",
        route: "/patrol",
        kind: "route",
        description: "Multi-waypoint autonomous route planner with 5-sector LiDAR guard.",
        iconName: "route",
      },
      {
        id: "explore",
        label: "Explore & Map",
        shortLabel: "Explore",
        route: "/explore",
        kind: "route",
        description: "Frontier exploration with auto dark-zone scanning and battery RTH.",
        iconName: "compass",
      },
      {
        id: "playback",
        label: "Telemetry Playback (.mcap)",
        shortLabel: "Playback",
        route: "/playback",
        kind: "route",
        description: "Scrub synchronized LiDAR frames, waveforms, PolicyGate pins, and export .mcap.",
        iconName: "play",
      },
      {
        id: "telemetry_recorder",
        label: "Live Telemetry Recorder",
        shortLabel: "Recorder",
        route: null,
        kind: "feature",
        description: "Capture live/simulator telemetry streams into gzipped JSONL and Foxglove .mcap.",
        iconName: "activity",
      },
    ],
  },
  {
    id: "spatial_twin",
    title: "3D Spatial Twin & SLAM",
    shortTitle: "Spatial 3D",
    tagline: "Scan real rooms into metric 3D .glb meshes, run live SLAM, and fuse multi-cam Overwatch.",
    howItWorks:
      "Anchors Depth Anything V2 textures to denoised LD19 360° LiDAR rays and triangulates multi-camera targets onto an overhead floor BEV stage.",
    hardwareNote: "LiDAR / Webcam / Simulator",
    requiresRobotPolling: true,
    submodules: [
      {
        id: "twin",
        label: "Rooms & 3D Map",
        shortLabel: "Rooms 3D",
        route: "/twin",
        kind: "route",
        description: "Dual Three.js + Babylon.js 3D room twins, 2D radar & .glb export.",
        iconName: "radar",
      },
      {
        id: "slam",
        label: "SLAM Mapping",
        shortLabel: "SLAM",
        route: "/slam",
        kind: "route",
        description: "Live ROS 2 occupancy-grid SLAM and 1-click export to 3D Twin.",
        iconName: "map",
      },
      {
        id: "room_studio",
        label: "Room Twin Studio",
        shortLabel: "Room Studio",
        route: "/room-studio",
        kind: "route",
        description: "Photo-to-3D PBR room composer with AI vision boxing and Next-Best-View coach.",
        iconName: "layers",
      },
      {
        id: "overwatch",
        label: "Overwatch Cameras",
        shortLabel: "Overwatch",
        route: "/overwatch",
        kind: "route",
        description: "Multi-camera WebRTC + Pi 5 4K stage, GDOP advisor & homography calibration.",
        iconName: "crosshair",
      },
    ],
  },
  {
    id: "hardware_cad",
    title: "Hardware, EDA & Fabrication",
    shortTitle: "Hardware & CAD",
    tagline: "Wire Pi 5 / micro:bit circuits, design split-lid CAD enclosures, and export 2-layer PCB Gerbers.",
    howItWorks:
      "Unifies KiCad-style ERC wiring checks, manifold3d + build123d CSG CAD (.STEP/.3MF), 2-layer RS-274X Gerber/KiCad PCB layout, and USB device flashing.",
    hardwareNote: "Zero Hardware Required · USB Optional",
    requiresRobotPolling: false,
    submodules: [
      {
        id: "microbit",
        label: "Hardware & CAD Lab",
        shortLabel: "CAD Lab",
        route: "/microbit",
        kind: "route",
        description: "5-stage Electronics, ERC Schematic, 3D Caliper, Split-Lid CAD & AI Copilot.",
        iconName: "cpu",
      },
      {
        id: "pcb_fabrication",
        label: "Carrier PCB & Gerber Fab",
        shortLabel: "PCB Fab",
        route: null,
        kind: "feature",
        description: "2-layer carrier PCB auto-router, DRC, RS-274X Gerber ZIP & KiCad .kicad_pcb.",
        iconName: "zap",
      },
      {
        id: "architect",
        label: "Lab Architect",
        shortLabel: "Architect",
        route: "/architect",
        kind: "route",
        description: "Human-AI multi-board system co-design canvas across 6 hardware envelopes.",
        iconName: "sparkles",
      },
      {
        id: "flash",
        label: "Device Flasher",
        shortLabel: "Flasher",
        route: "/flash",
        kind: "route",
        description: "Unified OS & firmware flasher for Pi OS, ROS 2, ESP32, and micro:bit.",
        iconName: "harddrive",
      },
    ],
  },
  {
    id: "ai_cognition",
    title: "AI Vision, Voice & Knowledge",
    shortTitle: "AI & Knowledge",
    tagline: "Run local YOLO11n/Face ID, offline Piper/Whisper voice assistant, and Neo4j + pgvector graph search.",
    howItWorks:
      "Runs local Docker AI inference (zero required cloud streaming) with 28 MCP/Agent tools and Neo4j G_CPDT + pgvector hybrid retrieval.",
    hardwareNote: "Webcam / Audio / Local Docker AI",
    requiresRobotPolling: false,
    submodules: [
      {
        id: "vision",
        label: "AI Vision & People",
        shortLabel: "Vision",
        route: "/vision",
        kind: "route",
        description: "YOLO11n objects, YuNet/SFace face recognition, Spatial Memory & Sentry.",
        iconName: "scanface",
      },
      {
        id: "voice",
        label: "Voice & OX",
        shortLabel: "Voice",
        route: "/voice",
        kind: "route",
        description: "Offline Piper TTS, faster-whisper wake word, and OpenClaw MCP bridge.",
        iconName: "mic",
      },
      {
        id: "graph",
        label: "Knowledge Graph",
        shortLabel: "Graph",
        route: "/graph",
        kind: "route",
        description: "Interactive Neo4j 5 G_CPDT topology and pgvector semantic search.",
        iconName: "network",
      },
    ],
  },
  {
    id: "core_system",
    title: "Core System & Governance",
    shortTitle: "System",
    tagline: "Mission Control overview, Fleet BOM/SBOM, PolicyGate security audit, Settings & Docs.",
    howItWorks:
      "Provides encrypted API key management, PolicyGate JIT approval tracking, tamper-evident SHA-256 audit verification, and onboarding.",
    hardwareNote: "Always Active",
    locked: true,
    requiresRobotPolling: false,
    submodules: [
      {
        id: "mission",
        label: "Mission Control",
        shortLabel: "Mission",
        route: "/",
        kind: "route",
        description: "Live workspace overview, quick launch cards, and fleet status.",
        iconName: "dashboard",
      },
      {
        id: "catalog",
        label: "Fleet & Parts",
        shortLabel: "Parts",
        route: "/catalog",
        kind: "route",
        description: "Pi 5 PMIC telemetry, CycloneDX SBOM, and package inventory.",
        iconName: "cpu",
      },
      {
        id: "policy_audit",
        label: "PolicyGate Audit & JIT",
        shortLabel: "PolicyGate",
        route: null,
        kind: "feature",
        description: "Risk-tiered AI tool airlock, JIT leases, and SHA-256 hash-chained audit logs.",
        iconName: "shield",
      },
      {
        id: "config",
        label: "Settings & Secrets",
        shortLabel: "Settings",
        route: "/config",
        kind: "route",
        description: "Fernet-encrypted OpenRouter keys, ROS 1/2 switching & storage health.",
        iconName: "settings",
      },
      {
        id: "wiki",
        label: "Wiki & Setup",
        shortLabel: "Wiki",
        route: "/wiki",
        kind: "route",
        description: "4-step onboarding wizard, guides, and field troubleshooting.",
        iconName: "book",
      },
      {
        id: "welcome",
        label: "Showcase",
        shortLabel: "Showcase",
        route: "/welcome",
        kind: "route",
        description: "Interactive 3D PuppyPi hero showcase and Early Bird Maker pass.",
        iconName: "rocket",
      },
    ],
  },
];

export const ALL_MODULE_IDS: StudioModuleId[] = STUDIO_MODULES.map((m) => m.id);
export const ALL_SUBMODULE_IDS: string[] = STUDIO_MODULES.flatMap((m) => m.submodules.map((s) => s.id));

export const STUDIO_PRESETS: StudioPresetDef[] = [
  {
    id: "guided_starter",
    label: "Guided Starter",
    description: "Focused starter: Hardware & CAD Lab, Carrier PCB Fab, Drive/Playback Telemetry & Core System.",
    activeModules: ["hardware_cad", "robot_ops", "core_system"],
    activeSubmodules: [
      "microbit",
      "pcb_fabrication",
      "architect",
      "control",
      "playback",
      "telemetry_recorder",
      "mission",
      "catalog",
      "policy_audit",
      "config",
      "wiki",
      "welcome",
    ],
  },
  {
    id: "hardware_maker",
    label: "Hardware Maker",
    description: "Zero robot polling overhead: Hardware & CAD Lab, Schematic ERC, CSG CAD, Carrier PCB & Flasher.",
    activeModules: ["hardware_cad", "core_system"],
    activeSubmodules: [
      "microbit",
      "pcb_fabrication",
      "architect",
      "flash",
      "mission",
      "catalog",
      "policy_audit",
      "config",
      "wiki",
    ],
  },
  {
    id: "robot_operator",
    label: "Robot Operator",
    description: "Drive, Patrol, Autonomous Explore, Telemetry Playback (.mcap), Rooms 3D & SLAM.",
    activeModules: ["robot_ops", "spatial_twin", "core_system"],
    activeSubmodules: [
      "control",
      "patrol",
      "explore",
      "playback",
      "telemetry_recorder",
      "twin",
      "slam",
      "mission",
      "catalog",
      "policy_audit",
      "config",
      "wiki",
    ],
  },
  {
    id: "spatial_scanner",
    label: "Spatial Scanner",
    description: "Rooms & 3D Map, SLAM Mapping, Room Twin Studio, Overwatch Cameras & Playback.",
    activeModules: ["spatial_twin", "robot_ops", "core_system"],
    activeSubmodules: [
      "twin",
      "slam",
      "room_studio",
      "overwatch",
      "playback",
      "telemetry_recorder",
      "mission",
      "config",
      "wiki",
    ],
  },
  {
    id: "full_studio",
    label: "Full Studio",
    description: "Unlocks all 5 modules, all 19 routes, and every hardware, spatial, vision & voice capability.",
    activeModules: [...ALL_MODULE_IDS],
    activeSubmodules: [...ALL_SUBMODULE_IDS],
  },
];

export function findRouteModuleMatch(
  pathname: string
): { mod: StudioModuleDef; sub: StudioSubmoduleDef } | null {
  for (const mod of STUDIO_MODULES) {
    for (const sub of mod.submodules) {
      if (!sub.route) continue;
      if (sub.route === "/" ? pathname === "/" : pathname === sub.route || pathname.startsWith(`${sub.route}/`)) {
        return { mod, sub };
      }
    }
  }
  return null;
}
