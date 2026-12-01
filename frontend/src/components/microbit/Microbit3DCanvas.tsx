"use client";

import React, { useEffect, useImperativeHandle, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { OutlinePass } from "three/examples/jsm/postprocessing/OutlinePass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
import { SMAAPass } from "three/examples/jsm/postprocessing/SMAAPass.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { ViewHelper } from "three/examples/jsm/helpers/ViewHelper.js";
import { computeBoardCameraPreset, type CameraViewKind } from "@/lib/workspaceLayout";
import {
  buildPbrAccessory,
  buildPbrControllerBoard,
  createStudioMaterials,
  createWorkbenchGridTexture,
  enableShadows,
} from "@/components/microbit/PbrHardwareFactory";
import type {
  BoardId,
  CadFeature,
  Custom3DShape,
  EnclosureConfig,
  MicrobitAccessorySpec,
  MicrobitAttachment,
  MicrobitLiveSensors,
  MicrobitPinSpec,
  MicrobitTrigger,
  PrintMaterialSpec,
} from "@/lib/microbitApi";

export type RenderMaterialMode = "solid" | "translucent" | "wireframe";

export interface Microbit3DHandle {
  setView: (view: CameraViewKind) => void;
  fitView: () => void;
  zoomBy: (factor: number) => void;
  playMotionPulse: (kind: "lift" | "tilt_left" | "tilt_right" | "shake") => void;
}

interface Microbit3DCanvasProps {
  boardId?: BoardId;
  pins: MicrobitPinSpec[];
  accessories: MicrobitAccessorySpec[];
  attachments: MicrobitAttachment[];
  selectedPinId: string | null;
  selectedAttachmentId?: string | null;
  transformMode?: "translate" | "rotate";
  snapMm?: number;
  renderMode?: RenderMaterialMode;
  showWires?: boolean;
  showEnclosure?: boolean;
  enclosureConfig?: EnclosureConfig | null;
  customShapes?: Custom3DShape[];
  cadPreviewGlbUrl?: string | null;
  cadMaterial?: PrintMaterialSpec | null;
  selectedCadFeature?: CadFeature | null;
  sectionAxis?: "none" | "x" | "y" | "z";
  sectionPosMm?: number;
  printPlateMode?: boolean;
  printerBedMm?: [number, number, number];
  showOverhangHeatmap?: boolean;
  collidingPartIds?: string[];
  cadFeatures?: CadFeature[];
  selectedCadFeatureId?: string | null;
  liveSensors: MicrobitLiveSensors | null;
  liveTiltEnabled: boolean;
  ledIcon: string;
  simServoAngle: number;
  simNeopixelHex: string;
  onSelectPin: (pinId: string) => void;
  onSelectAttachment?: (attId: string | null) => void;
  onMoveAttachment?: (attId: string, positionMm: [number, number, number], rotationDeg: [number, number, number]) => void;
  onSelectCadFeature?: (featureId: string | null) => void;
  onMoveCadFeature?: (featureId: string, positionMm: [number, number, number]) => void;
  onVirtualTrigger: (trigger: MicrobitTrigger) => void;
  caliperMode?: boolean;
  onCaliperChange?: (m: { distMm: number; dxMm: number; dyMm: number; dzMm: number } | null) => void;
}

const LED_ICONS: Record<string, number[][]> = {
  HAPPY: [
    [0, 1, 0, 1, 0],
    [0, 1, 0, 1, 0],
    [0, 0, 0, 0, 0],
    [1, 0, 0, 0, 1],
    [0, 1, 1, 1, 0],
  ],
  HEART: [
    [0, 1, 0, 1, 0],
    [1, 1, 1, 1, 1],
    [1, 1, 1, 1, 1],
    [0, 1, 1, 1, 0],
    [0, 0, 1, 0, 0],
  ],
  SURPRISED: [
    [0, 1, 0, 1, 0],
    [0, 0, 0, 0, 0],
    [0, 0, 1, 0, 0],
    [0, 1, 0, 1, 0],
    [0, 0, 1, 0, 0],
  ],
  SAD: [
    [0, 1, 0, 1, 0],
    [0, 1, 0, 1, 0],
    [0, 0, 0, 0, 0],
    [0, 1, 1, 1, 0],
    [1, 0, 0, 0, 1],
  ],
  CONFUSED: [
    [0, 1, 0, 1, 0],
    [0, 0, 0, 0, 0],
    [0, 1, 0, 1, 0],
    [1, 0, 1, 0, 1],
    [0, 0, 0, 0, 0],
  ],
  ARROW_N: [
    [0, 0, 1, 0, 0],
    [0, 1, 1, 1, 0],
    [1, 0, 1, 0, 1],
    [0, 0, 1, 0, 0],
    [0, 0, 1, 0, 0],
  ],
  ARROW_E: [
    [0, 0, 1, 0, 0],
    [0, 0, 0, 1, 0],
    [1, 1, 1, 1, 1],
    [0, 0, 0, 1, 0],
    [0, 0, 1, 0, 0],
  ],
  ARROW_W: [
    [0, 0, 1, 0, 0],
    [0, 1, 0, 0, 0],
    [1, 1, 1, 1, 1],
    [0, 1, 0, 0, 0],
    [0, 0, 1, 0, 0],
  ],
  YES: [
    [0, 0, 0, 0, 0],
    [0, 0, 0, 0, 1],
    [0, 0, 0, 1, 0],
    [1, 0, 1, 0, 0],
    [0, 1, 0, 0, 0],
  ],
  NO: [
    [1, 0, 0, 0, 1],
    [0, 1, 0, 1, 0],
    [0, 0, 1, 0, 0],
    [0, 1, 0, 1, 0],
    [1, 0, 0, 0, 1],
  ],
};

/**
 * Studio-Grade PBR 3D Hardware CAD Viewport:
 * - RoomEnvironment Studio IBL + ACESFilmicToneMapping + 2K PCFSoftShadows
 * - EffectComposer: RenderPass -> OutlinePass -> UnrealBloomPass -> OutputPass -> SMAAPass
 * - Direct Workbench Plane Drag (Onshape/Flux.ai UX) with Magnetic Grid Snap & Smart Alignment Guides
 * - Live 60 FPS Silicone Jumper Wire Flexing with Molded Dupont/PH2.0 Connectors
 */
export const Microbit3DCanvas = React.forwardRef<Microbit3DHandle, Microbit3DCanvasProps>(
  function Microbit3DCanvas(
    {
      boardId = "microbit_v2",
      pins,
      accessories,
      attachments,
      selectedPinId,
      selectedAttachmentId = null,
      snapMm = 2.54,
      renderMode = "solid",
      showWires = true,
      showEnclosure = true,
      enclosureConfig = null,
      customShapes = [],
      cadPreviewGlbUrl = null,
      cadMaterial = null,
      selectedCadFeature = null,
      sectionAxis = "none",
      sectionPosMm = 0,
      printPlateMode = false,
      printerBedMm = [256, 256, 256],
      showOverhangHeatmap = false,
      collidingPartIds = [],
      cadFeatures = [],
      selectedCadFeatureId = null,
      liveSensors,
      liveTiltEnabled,
      ledIcon,
      simServoAngle,
      simNeopixelHex,
      onSelectPin,
      onSelectAttachment,
      onMoveAttachment,
      onSelectCadFeature,
      onMoveCadFeature,
      onVirtualTrigger,
      caliperMode = false,
      onCaliperChange,
    },
    ref
  ) {
    const mountRef = useRef<HTMLDivElement | null>(null);
    const sceneRef = useRef<THREE.Scene | null>(null);
    const envTexRef = useRef<THREE.Texture | null>(null);
    const lightsRef = useRef<{
      key: THREE.DirectionalLight;
      fill: THREE.DirectionalLight;
      rim: THREE.DirectionalLight;
      wireAmbient: THREE.AmbientLight;
    } | null>(null);
    const bloomPassRef = useRef<UnrealBloomPass | null>(null);
    const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
    const controlsRef = useRef<OrbitControls | null>(null);
    const outlinePassRef = useRef<OutlinePass | null>(null);
    const boardGroupRef = useRef<THREE.Group | null>(null);
    const ledMeshesRef = useRef<THREE.Mesh[][]>([]);
    const pinMeshesRef = useRef<Map<string, THREE.Mesh>>(new Map());
    const interactiveMeshesRef = useRef<THREE.Object3D[]>([]);
    const attachmentsGroupRef = useRef<THREE.Group | null>(null);
    const wiresGroupRef = useRef<THREE.Group | null>(null);
    const guidesGroupRef = useRef<THREE.Group | null>(null);
    const enclosureGroupRef = useRef<THREE.Group | null>(null);
    const cadSolidGroupRef = useRef<THREE.Group | null>(null);
    const cadGhostGroupRef = useRef<THREE.Group | null>(null);
    const cadEdgesGroupRef = useRef<THREE.Group | null>(null);
    const printPlateGroupRef = useRef<THREE.Group | null>(null);
    const cadFeatureGroupRef = useRef<THREE.Group | null>(null);
    const cadFeatureObjByIdRef = useRef<Map<string, THREE.Group>>(new Map());
    const caliperGroupRef = useRef<THREE.Group | null>(null);
    const caliperPointsRef = useRef<THREE.Vector3[]>([]);
    const clippingPlaneRef = useRef<THREE.Plane>(new THREE.Plane(new THREE.Vector3(0, -1, 0), 999));
    const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
    const attachmentObjByIdRef = useRef<Map<string, THREE.Group>>(new Map());
    const servoHornsRef = useRef<THREE.Group[]>([]);
    const neopixelMatsRef = useRef<THREE.MeshStandardMaterial[]>([]);
    const rebuildWiresRef = useRef<() => void>(() => { });

    const [dragReadout, setDragReadout] = useState<string | null>(null);
    const [cursorStyle, setCursorStyle] = useState<"default" | "grab" | "grabbing">("default");

    const snapMmRef = useRef(snapMm);
    snapMmRef.current = snapMm;
    const selectedIdRef = useRef(selectedAttachmentId);
    selectedIdRef.current = selectedAttachmentId;
    const onSelectPinRef = useRef(onSelectPin);
    onSelectPinRef.current = onSelectPin;
    const onSelectAttachmentRef = useRef(onSelectAttachment);
    onSelectAttachmentRef.current = onSelectAttachment;
    const onMoveAttachmentRef = useRef(onMoveAttachment);
    onMoveAttachmentRef.current = onMoveAttachment;
    const onSelectCadFeatureRef = useRef(onSelectCadFeature);
    onSelectCadFeatureRef.current = onSelectCadFeature;
    const onMoveCadFeatureRef = useRef(onMoveCadFeature);
    onMoveCadFeatureRef.current = onMoveCadFeature;
    const onVirtualTriggerRef = useRef(onVirtualTrigger);
    onVirtualTriggerRef.current = onVirtualTrigger;
    const caliperModeRef = useRef(caliperMode);
    caliperModeRef.current = caliperMode;
    const onCaliperChangeRef = useRef(onCaliperChange);
    onCaliperChangeRef.current = onCaliperChange;

    const targetRotRef = useRef<{ rx: number; rz: number }>({ rx: 0, rz: 0 });
    const targetServoRadRef = useRef<number>(0);
    const motionPulseRef = useRef<{ kind: string; t: number } | null>(null);

    const applyPresetToCamera = (view: CameraViewKind) => {
      const cam = cameraRef.current;
      const ctrl = controlsRef.current;
      if (!cam || !ctrl) return;
      const preset = computeBoardCameraPreset(boardId, view);
      cam.position.set(...preset.position);
      ctrl.target.set(...preset.target);
      ctrl.minDistance = preset.minDistance;
      ctrl.maxDistance = preset.maxDistance;
      ctrl.update();
    };

    const zoomCameraBy = (factor: number) => {
      const cam = cameraRef.current;
      const ctrl = controlsRef.current;
      if (!cam || !ctrl) return;
      const offset = cam.position.clone().sub(ctrl.target);
      const dist = offset.length();
      if (dist <= 0.001) return;
      const clamped = Math.max(ctrl.minDistance, Math.min(ctrl.maxDistance, dist * factor));
      offset.setLength(clamped);
      cam.position.copy(ctrl.target).add(offset);
      ctrl.update();
    };

    useImperativeHandle(ref, () => ({
      setView: (view) => applyPresetToCamera(view),
      fitView: () => applyPresetToCamera("iso"),
      zoomBy: (factor) => zoomCameraBy(factor),
      playMotionPulse: (kind) => {
        motionPulseRef.current = { kind, t: 0 };
      },
    }));

    useEffect(() => {
      targetServoRadRef.current = THREE.MathUtils.degToRad((simServoAngle - 90) * 1.0);
    }, [simServoAngle]);

    useEffect(() => {
      const col = new THREE.Color(simNeopixelHex || "#22d3ee");
      neopixelMatsRef.current.forEach((m) => {
        m.color.copy(col);
        m.emissive.copy(col);
      });
    }, [simNeopixelHex]);

    // Update 5x5 LED matrix dynamically
    useEffect(() => {
      const pat = LED_ICONS[ledIcon?.toUpperCase()] || LED_ICONS.HAPPY;
      const grid = ledMeshesRef.current;
      for (let r = 0; r < grid.length; r++) {
        for (let c = 0; c < grid[r].length; c++) {
          const lit = pat[r]?.[c] === 1;
          const mat = grid[r][c].material as THREE.MeshStandardMaterial;
          mat.color.setHex(lit ? 0xff2a3c : 0x331118);
          mat.emissive.setHex(lit ? 0xff1e32 : 0x000000);
          mat.emissiveIntensity = lit ? 1.8 : 0;
        }
      }
    }, [ledIcon]);

    useEffect(() => {
      if (!liveTiltEnabled || !liveSensors) {
        targetRotRef.current = { rx: 0, rz: 0 };
        return;
      }
      const ax = Math.max(-1024, Math.min(1024, liveSensors.ax || 0)) / 1024;
      const ay = Math.max(-1024, Math.min(1024, liveSensors.ay || 0)) / 1024;
      targetRotRef.current = { rx: ay * 0.55, rz: -ax * 0.55 };
    }, [liveSensors, liveTiltEnabled]);

    // 1. Studio PBR Scene, IBL, Soft Shadows, EffectComposer & Direct CAD Plane Drag
    useEffect(() => {
      const container = mountRef.current;
      if (!container) return;

      const width = Math.max(1, container.clientWidth);
      const height = Math.max(1, container.clientHeight);

      const scene = new THREE.Scene();
      scene.background = new THREE.Color("#070b14");
      scene.fog = new THREE.FogExp2("#070b14", 0.012);
      sceneRef.current = scene;

      const initPreset = computeBoardCameraPreset(boardId, "iso");
      const camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 160);
      camera.position.set(...initPreset.position);
      cameraRef.current = camera;

      const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
      renderer.setSize(width, height);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 0.92;
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFSoftShadowMap;
      renderer.localClippingEnabled = true;
      renderer.autoClear = false;
      rendererRef.current = renderer;
      container.innerHTML = "";
      container.appendChild(renderer.domElement);

      const viewHelper = new ViewHelper(camera, renderer.domElement);

      // Studio Softbox IBL Reflections (subtle, disabled completely in wireframe mode)
      const pmrem = new THREE.PMREMGenerator(renderer);
      const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
      envTexRef.current = envTex;
      scene.environment = envTex;
      scene.environmentIntensity = 0.45;

      // Balanced Glare-Free 3-Point Engineering Studio Lighting
      const keyLight = new THREE.DirectionalLight(0xfff7ed, 1.15);
      keyLight.position.set(9, 16, 10);
      keyLight.castShadow = true;
      keyLight.shadow.mapSize.set(2048, 2048);
      keyLight.shadow.camera.near = 2;
      keyLight.shadow.camera.far = 42;
      const d = 14;
      keyLight.shadow.camera.left = -d;
      keyLight.shadow.camera.right = d;
      keyLight.shadow.camera.top = d;
      keyLight.shadow.camera.bottom = -d;
      keyLight.shadow.bias = -0.0004;
      scene.add(keyLight);

      const fillLight = new THREE.DirectionalLight(0x38bdf8, 0.45);
      fillLight.position.set(-10, 8, -6);
      scene.add(fillLight);

      const rimLight = new THREE.DirectionalLight(0xe05a10, 0.3);
      rimLight.position.set(2, 6, -12);
      scene.add(rimLight);

      const wireAmbient = new THREE.AmbientLight(0xffffff, 0.25);
      scene.add(wireAmbient);
      lightsRef.current = { key: keyLight, fill: fillLight, rim: rimLight, wireAmbient };

      // 100% Matte Glare-Free ESD Engineering Workbench Mat (Y = 0 plane)
      const matTex = createWorkbenchGridTexture();
      const workbench = new THREE.Mesh(
        new THREE.PlaneGeometry(48, 48),
        new THREE.MeshStandardMaterial({
          map: matTex,
          roughness: 1.0,
          metalness: 0.0,
          envMapIntensity: 0.05,
        })
      );
      workbench.rotation.x = -Math.PI / 2;
      workbench.receiveShadow = true;
      scene.add(workbench);

      // Damped Studio OrbitControls (board-aware framing & screen-space CAD panning)
      const controls = new OrbitControls(camera, renderer.domElement);
      controls.enableDamping = true;
      controls.dampingFactor = 0.07;
      controls.screenSpacePanning = true;
      controls.zoomSpeed = 1.15;
      controls.maxPolarAngle = Math.PI * 0.485;
      controls.minDistance = initPreset.minDistance;
      controls.maxDistance = initPreset.maxDistance;
      controls.target.set(...initPreset.target);
      controls.update();
      controlsRef.current = controls;

      // Post-Processing Pipeline (RenderPass -> OutlinePass -> UnrealBloomPass -> OutputPass -> SMAAPass)
      const composer = new EffectComposer(renderer);
      const renderPass = new RenderPass(scene, camera);
      composer.addPass(renderPass);

      const outlinePass = new OutlinePass(new THREE.Vector2(width, height), scene, camera);
      outlinePass.edgeStrength = 3.2;
      outlinePass.edgeGlow = 0.45;
      outlinePass.edgeThickness = 1.4;
      outlinePass.visibleEdgeColor.set("#38bdf8");
      outlinePass.hiddenEdgeColor.set("#0ea5e9");
      composer.addPass(outlinePass);
      outlinePassRef.current = outlinePass;

      const bloomPass = new UnrealBloomPass(new THREE.Vector2(width, height), 0.12, 0.25, 0.96);
      composer.addPass(bloomPass);
      bloomPassRef.current = bloomPass;

      const outputPass = new OutputPass();
      composer.addPass(outputPass);

      const smaaPass = new SMAAPass();
      composer.addPass(smaaPass);

      // Build Photorealistic Controller Board lying flat on ESD mat
      interactiveMeshesRef.current = [];
      pinMeshesRef.current.clear();
      const builtBoard = buildPbrControllerBoard(boardId);
      boardGroupRef.current = builtBoard.group;
      ledMeshesRef.current = builtBoard.ledMeshes;
      interactiveMeshesRef.current.push(...builtBoard.interactiveMeshes);
      scene.add(builtBoard.group);

      // Clickable ENIG Gold Pin Pads along front/side edge of board
      const mats = createStudioMaterials();
      const isPi85 = boardId === "rpi5_16gb" || boardId === "rpi4_8gb" || boardId === "universal_pi";
      const isXiaoBoard =
        boardId === "xiao_mg24_sense" ||
        boardId === "xiao_esp32s3" ||
        boardId === "xiao_esp32s3_sense" ||
        boardId === "xiao_nrf52840";
      const padZ = isPi85
        ? 2.55
        : boardId === "rpi_zero2w"
          ? 1.35
          : isXiaoBoard
            ? 0.82
            : boardId === "esp32_cam_ov2640"
              ? 1.18
              : 1.85;
      for (const p of pins) {
        const isBig = !isXiaoBoard && boardId !== "esp32_cam_ov2640" && (p.pad_type === "ring" || boardId !== "microbit_v2");
        const padW = isXiaoBoard ? 0.14 : isBig ? 0.38 : 0.16;
        const padD = isXiaoBoard ? 0.28 : isBig ? 0.52 : 0.44;
        const pad = new THREE.Mesh(
          new RoundedBoxGeometry(padW, 0.18, padD, 2, 0.03),
          (p.pad_type === "power"
            ? new THREE.MeshPhysicalMaterial({ color: 0xef4444, metalness: 0.7, roughness: 0.2 })
            : p.pad_type === "ground"
              ? new THREE.MeshPhysicalMaterial({ color: 0x64748b, metalness: 0.8, roughness: 0.25 })
              : mats.enigGold.clone())
        );
        pad.position.set((p.x_mm || 0) / 10, 0.12, padZ);
        pad.userData = { pinId: p.id };
        pad.castShadow = true;
        builtBoard.group.add(pad);
        pinMeshesRef.current.set(p.id, pad);
        interactiveMeshesRef.current.push(pad);
      }

      const attGroup = new THREE.Group();
      attachmentsGroupRef.current = attGroup;
      scene.add(attGroup);

      const wiresGroup = new THREE.Group();
      wiresGroupRef.current = wiresGroup;
      scene.add(wiresGroup);

      const guidesGroup = new THREE.Group();
      guidesGroupRef.current = guidesGroup;
      scene.add(guidesGroup);

      const encGroup = new THREE.Group();
      enclosureGroupRef.current = encGroup;
      scene.add(encGroup);

      const cadSolidGroup = new THREE.Group();
      cadSolidGroupRef.current = cadSolidGroup;
      scene.add(cadSolidGroup);

      const cadGhostGroup = new THREE.Group();
      cadGhostGroupRef.current = cadGhostGroup;
      scene.add(cadGhostGroup);

      const cadEdgesGroup = new THREE.Group();
      cadEdgesGroupRef.current = cadEdgesGroup;
      scene.add(cadEdgesGroup);

      const printPlateGroup = new THREE.Group();
      printPlateGroupRef.current = printPlateGroup;
      scene.add(printPlateGroup);

      const cadFeatureGroup = new THREE.Group();
      cadFeatureGroupRef.current = cadFeatureGroup;
      scene.add(cadFeatureGroup);

      const caliperGroup = new THREE.Group();
      caliperGroupRef.current = caliperGroup;
      caliperPointsRef.current = [];
      scene.add(caliperGroup);

      // --- DIRECT CAD WORKBENCH PLANE DRAG + MAGNETIC SNAP + SMART ALIGNMENT GUIDES ---
      const raycaster = new THREE.Raycaster();
      const ndc = new THREE.Vector2();
      const dragPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
      const hitPoint = new THREE.Vector3();
      const dragOffset = new THREE.Vector3();

      let draggingObj: THREE.Group | null = null;
      let draggingId: string | null = null;
      let draggingKind: "attachment" | "cad_feature" | null = null;
      let hoveredObj: THREE.Group | null = null;
      let pointerDownPos = { x: 0, y: 0 };
      let didDragMove = false;

      const updateNdc = (e: PointerEvent) => {
        const rect = renderer.domElement.getBoundingClientRect();
        ndc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        ndc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      };

      const findAttachmentRoot = (obj: THREE.Object3D | null): THREE.Group | null => {
        let cur: THREE.Object3D | null = obj;
        while (cur) {
          if (cur.userData?.attachmentId && cur instanceof THREE.Group) return cur;
          cur = cur.parent;
        }
        return null;
      };

      const updateSmartGuides = (movingId: string, x: number, z: number): { x: number; z: number } => {
        guidesGroup.clear();
        const threshold = 0.16; // 1.6 mm magnetic alignment pull
        let sx = x;
        let sz = z;
        const refXs = [0]; // Controller board center X
        const refZs = [0]; // Controller board center Z
        attachmentObjByIdRef.current.forEach((o, id) => {
          if (id !== movingId) {
            refXs.push(o.position.x);
            refZs.push(o.position.z);
          }
        });

        for (const rx of refXs) {
          if (Math.abs(sx - rx) < threshold) {
            sx = rx;
            const geo = new THREE.BufferGeometry().setFromPoints([
              new THREE.Vector3(rx, 0.04, -12),
              new THREE.Vector3(rx, 0.04, 12),
            ]);
            guidesGroup.add(
              new THREE.Line(geo, new THREE.LineBasicMaterial({ color: 0x22d3ee, transparent: true, opacity: 0.85 }))
            );
            break;
          }
        }
        for (const rz of refZs) {
          if (Math.abs(sz - rz) < threshold) {
            sz = rz;
            const geo = new THREE.BufferGeometry().setFromPoints([
              new THREE.Vector3(-12, 0.04, rz),
              new THREE.Vector3(12, 0.04, rz),
            ]);
            guidesGroup.add(
              new THREE.Line(geo, new THREE.LineBasicMaterial({ color: 0xe05a10, transparent: true, opacity: 0.85 }))
            );
            break;
          }
        }
        return { x: sx, z: sz };
      };

      const findCadFeatureRoot = (obj: THREE.Object3D | null): THREE.Group | null => {
        let cur: THREE.Object3D | null = obj;
        while (cur) {
          if (cur.userData?.cadFeatureId && cur instanceof THREE.Group) return cur;
          cur = cur.parent;
        }
        return null;
      };

      const onPointerDown = (e: PointerEvent) => {
        if (e.button !== 0) return;
        pointerDownPos = { x: e.clientX, y: e.clientY };
        didDragMove = false;
        if (caliperModeRef.current) {
          return;
        }
        updateNdc(e);
        raycaster.setFromCamera(ndc, camera);

        // First check draggable CAD CUT/JOIN feature gizmos if visible
        const cadObjs = Array.from(cadFeatureObjByIdRef.current.values());
        if (cadObjs.length > 0) {
          const cadHits = raycaster.intersectObjects(cadObjs, true);
          if (cadHits.length > 0) {
            const cRoot = findCadFeatureRoot(cadHits[0].object);
            if (cRoot) {
              draggingObj = cRoot;
              draggingId = String(cRoot.userData.cadFeatureId);
              draggingKind = "cad_feature";
              controls.enabled = false;
              setCursorStyle("grabbing");
              onSelectCadFeatureRef.current?.(draggingId);
              dragPlane.setFromNormalAndCoplanarPoint(new THREE.Vector3(0, 1, 0), cRoot.position);
              if (raycaster.ray.intersectPlane(dragPlane, hitPoint)) {
                dragOffset.copy(cRoot.position).sub(hitPoint);
              }
              return;
            }
          }
        }

        const attObjs = Array.from(attachmentObjByIdRef.current.values());
        const hits = raycaster.intersectObjects(attObjs, true);
        if (hits.length > 0) {
          const root = findAttachmentRoot(hits[0].object);
          if (root) {
            draggingObj = root;
            draggingId = String(root.userData.attachmentId);
            draggingKind = "attachment";
            controls.enabled = false;
            setCursorStyle("grabbing");
            onSelectAttachmentRef.current?.(draggingId);
            dragPlane.setFromNormalAndCoplanarPoint(new THREE.Vector3(0, 1, 0), root.position);
            if (raycaster.ray.intersectPlane(dragPlane, hitPoint)) {
              dragOffset.copy(root.position).sub(hitPoint);
            }
            if (hits[0].object.userData?.virtualTrigger) {
              onVirtualTriggerRef.current(hits[0].object.userData.virtualTrigger as MicrobitTrigger);
            }
            return;
          }
        }
      };

      const onPointerMove = (e: PointerEvent) => {
        updateNdc(e);
        raycaster.setFromCamera(ndc, camera);

        if (draggingObj && draggingId) {
          if (Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y) > 3) {
            didDragMove = true;
          }
          if (raycaster.ray.intersectPlane(dragPlane, hitPoint)) {
            let nx = hitPoint.x + dragOffset.x;
            let nz = hitPoint.z + dragOffset.z;
            const step = e.altKey ? 0 : snapMmRef.current / 10;
            if (step > 0) {
              nx = Math.round(nx / step) * step;
              nz = Math.round(nz / step) * step;
            }
            const aligned = updateSmartGuides(draggingId, nx, nz);
            draggingObj.position.x = aligned.x;
            draggingObj.position.z = aligned.z;
            rebuildWiresRef.current();
            setDragReadout(
              `X: ${(aligned.x * 10).toFixed(1)} mm · Y: ${(-aligned.z * 10).toFixed(1)} mm${step > 0 ? ` (Snap ${snapMmRef.current}mm)` : " (Free)"}`
            );
          }
          return;
        }

        // Hover silhouette detection
        if (caliperModeRef.current) {
          return;
        }
        const attObjs = Array.from(attachmentObjByIdRef.current.values());
        const hits = raycaster.intersectObjects(attObjs, true);
        const root = hits.length > 0 ? findAttachmentRoot(hits[0].object) : null;
        if (root !== hoveredObj) {
          hoveredObj = root;
          setCursorStyle(root ? "grab" : "default");
          const selected = selectedIdRef.current ? attachmentObjByIdRef.current.get(selectedIdRef.current) : null;
          const outlined: THREE.Object3D[] = [];
          if (selected) outlined.push(selected);
          if (root && root !== selected) outlined.push(root);
          outlinePass.selectedObjects = outlined;
        }
      };

      const onPointerUp = (e: PointerEvent) => {
        if (draggingObj && draggingId) {
          controls.enabled = true;
          guidesGroup.clear();
          setDragReadout(null);
          setCursorStyle("grab");
          if (didDragMove) {
            const posMm: [number, number, number] = [
              Math.round(draggingObj.position.x * 100) / 10,
              Math.round(-draggingObj.position.z * 100) / 10,
              Math.round(draggingObj.position.y * 100) / 10,
            ];
            if (draggingKind === "cad_feature") {
              const origZ = Number(draggingObj.userData?.origZMm ?? posMm[2]);
              onMoveCadFeatureRef.current?.(draggingId, [posMm[0], posMm[1], origZ]);
            } else {
              const rotDeg: [number, number, number] = [
                Math.round(THREE.MathUtils.radToDeg(draggingObj.rotation.x)),
                Math.round(THREE.MathUtils.radToDeg(draggingObj.rotation.y)),
                Math.round(THREE.MathUtils.radToDeg(draggingObj.rotation.z)),
              ];
              onMoveAttachmentRef.current?.(draggingId, posMm, rotDeg);
            }
          }
          draggingObj = null;
          draggingId = null;
          draggingKind = null;
          return;
        }

        // Precision 3D surface picking when Caliper Mode is active
        if (caliperModeRef.current) {
          if (e.button !== 0) return;
          if (Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y) <= 5) {
            updateNdc(e);
            raycaster.setFromCamera(ndc, camera);
            const targets = [
              boardGroupRef.current,
              attachmentsGroupRef.current,
              cadSolidGroupRef.current,
              enclosureGroupRef.current,
            ].filter((g): g is THREE.Group => g !== null);
            const hits = raycaster.intersectObjects(targets, true);
            if (hits.length > 0 && caliperGroupRef.current) {
              const pt = hits[0].point.clone();
              const cg = caliperGroupRef.current;
              const pts = caliperPointsRef.current;
              if (pts.length === 0 || pts.length >= 2) {
                cg.clear();
                caliperPointsRef.current = [pt];
                const markerA = new THREE.Mesh(
                  new THREE.SphereGeometry(0.08, 20, 20),
                  new THREE.MeshStandardMaterial({
                    color: 0x22d3ee,
                    emissive: 0x22d3ee,
                    emissiveIntensity: 1.6,
                    roughness: 0.2,
                  })
                );
                markerA.position.copy(pt);
                cg.add(markerA);
                onCaliperChangeRef.current?.(null);
              } else {
                const ptA = pts[0];
                pts.push(pt);
                const markerB = new THREE.Mesh(
                  new THREE.SphereGeometry(0.08, 20, 20),
                  new THREE.MeshStandardMaterial({
                    color: 0xf97316,
                    emissive: 0xf97316,
                    emissiveIntensity: 1.6,
                    roughness: 0.2,
                  })
                );
                markerB.position.copy(pt);
                const lineGeo = new THREE.BufferGeometry().setFromPoints([ptA, pt]);
                const line = new THREE.Line(
                  lineGeo,
                  new THREE.LineBasicMaterial({ color: 0x22d3ee, depthTest: false })
                );
                line.renderOrder = 999;
                cg.add(markerB, line);

                // 1 Three.js unit = 10 mm; X -> CAD X, -Z -> CAD Y, Y -> CAD Z
                const dxMm = Math.round((pt.x - ptA.x) * 100) / 10;
                const dyMm = Math.round(-(pt.z - ptA.z) * 100) / 10;
                const dzMm = Math.round((pt.y - ptA.y) * 100) / 10;
                const distMm = Math.round(ptA.distanceTo(pt) * 100) / 10;
                onCaliperChangeRef.current?.({ distMm, dxMm, dyMm, dzMm });
              }
            }
          }
          return;
        }

        // Handle click on board buttons / touch logo / pins if not orbiting
        if (Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y) <= 5) {
          updateNdc(e);
          raycaster.setFromCamera(ndc, camera);
          const hits = raycaster.intersectObjects(interactiveMeshesRef.current, false);
          if (hits.length > 0) {
            const ud = hits[0].object.userData;
            if (ud?.virtualTrigger) {
              onVirtualTriggerRef.current(ud.virtualTrigger as MicrobitTrigger);
            } else if (ud?.pinId) {
              onSelectPinRef.current(String(ud.pinId));
            }
          } else {
            onSelectAttachmentRef.current?.(null);
          }
        }
      };

      const dom = renderer.domElement;
      dom.addEventListener("pointerdown", onPointerDown);
      window.addEventListener("pointermove", onPointerMove);
      window.addEventListener("pointerup", onPointerUp);

      const resizeObs = new ResizeObserver(() => {
        if (!container) return;
        const w = Math.max(1, container.clientWidth);
        const h = Math.max(1, container.clientHeight);
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        renderer.setSize(w, h);
        composer.setSize(w, h);
      });
      resizeObs.observe(container);

      let rafId = 0;
      const clock = new THREE.Clock();
      const animate = () => {
        rafId = requestAnimationFrame(animate);
        const dt = Math.min(0.05, clock.getDelta());

        let pulseY = 0;
        let pulseRz = 0;
        if (motionPulseRef.current) {
          motionPulseRef.current.t += dt;
          const t = motionPulseRef.current.t;
          if (t > 0.9) motionPulseRef.current = null;
          else if (motionPulseRef.current.kind === "lift") pulseY = Math.sin((t / 0.9) * Math.PI) * 1.1;
          else if (motionPulseRef.current.kind === "shake") pulseRz = Math.sin(t * 36) * 0.22 * (1 - t / 0.9);
          else if (motionPulseRef.current.kind === "tilt_left") pulseRz = Math.sin((t / 0.9) * Math.PI) * 0.45;
          else if (motionPulseRef.current.kind === "tilt_right") pulseRz = -Math.sin((t / 0.9) * Math.PI) * 0.45;
        }

        builtBoard.group.position.y += (pulseY - builtBoard.group.position.y) * 0.2;
        builtBoard.group.rotation.x += (targetRotRef.current.rx - builtBoard.group.rotation.x) * 0.14;
        builtBoard.group.rotation.z += (targetRotRef.current.rz + pulseRz - builtBoard.group.rotation.z) * 0.18;

        for (const horn of servoHornsRef.current) {
          horn.rotation.y += (targetServoRadRef.current - horn.rotation.y) * 0.16;
        }

        controls.update();
        renderer.clear();
        composer.render();
        viewHelper.render(renderer);
      };
      animate();

      return () => {
        cancelAnimationFrame(rafId);
        resizeObs.disconnect();
        dom.removeEventListener("pointerdown", onPointerDown);
        window.removeEventListener("pointermove", onPointerMove);
        window.removeEventListener("pointerup", onPointerUp);
        viewHelper.dispose();
        controls.dispose();
        pmrem.dispose();
        envTex.dispose();
        composer.dispose();
        renderer.dispose();
      };
    }, [boardId, pins]);

    // Clear 3D caliper measurement markers when caliperMode is disabled
    useEffect(() => {
      if (!caliperMode) {
        caliperGroupRef.current?.clear();
        caliperPointsRef.current = [];
        onCaliperChangeRef.current?.(null);
      }
    }, [caliperMode]);

    // Sync selected component outline highlight
    useEffect(() => {
      const op = outlinePassRef.current;
      if (!op) return;
      if (selectedAttachmentId) {
        const target = attachmentObjByIdRef.current.get(selectedAttachmentId);
        op.visibleEdgeColor.set("#e05a10");
        op.selectedObjects = target ? [target] : [];
      } else {
        op.visibleEdgeColor.set("#38bdf8");
        op.selectedObjects = [];
      }
    }, [selectedAttachmentId, attachments]);

    // Highlight selected board pin
    useEffect(() => {
      pinMeshesRef.current.forEach((mesh, pid) => {
        const mat = mesh.material as THREE.MeshPhysicalMaterial;
        if (pid === selectedPinId) {
          mat.emissive.setHex(0x22d3ee);
          mat.emissiveIntensity = 1.1;
        } else {
          mat.emissive.setHex(0x000000);
          mat.emissiveIntensity = 0;
        }
      });
    }, [selectedPinId]);

    // Build Photorealistic Placed Accessories + Molded Silicone Jumper Wires
    useEffect(() => {
      const group = attachmentsGroupRef.current;
      if (!group) return;
      group.clear();
      attachmentObjByIdRef.current.clear();
      servoHornsRef.current = [];
      neopixelMatsRef.current = [];

      const accById = new Map(accessories.map((a) => [a.id, a]));
      const pinXById = new Map(pins.map((p) => [p.id, p.x_mm / 10]));
      const dupontMat = createStudioMaterials().blackDupont;

      attachments.forEach((att, idx) => {
        const spec = accById.get(att.accessory_id);
        if (!spec) return;
        const spread = Math.max(1, attachments.length - 1);
        const fallbackX = attachments.length === 1 ? 0 : -3.2 + (idx / spread) * 6.4;
        const pos = att.position_mm;
        const xPos = pos && pos.length >= 3 ? pos[0] / 10 : fallbackX;
        const zPos = pos && pos.length >= 3 ? -pos[1] / 10 : 4.2 + (idx % 2) * 1.1;
        const yPos = pos && pos.length >= 3 ? Math.max(0, pos[2] / 10) : 0;

        const built = buildPbrAccessory(spec, simNeopixelHex);
        built.group.position.set(xPos, yPos, zPos);
        if (att.rotation_deg && att.rotation_deg.length >= 3) {
          built.group.rotation.set(
            THREE.MathUtils.degToRad(att.rotation_deg[0]),
            THREE.MathUtils.degToRad(att.rotation_deg[1]),
            THREE.MathUtils.degToRad(att.rotation_deg[2])
          );
        }
        built.group.userData = { attachmentId: att.id };
        if (collidingPartIds.includes(att.id)) {
          const box = new THREE.Box3().setFromObject(built.group);
          const sz = new THREE.Vector3();
          const ctr = new THREE.Vector3();
          box.getSize(sz);
          box.getCenter(ctr);
          const alertGeo = new THREE.BoxGeometry(Math.max(0.5, sz.x + 0.18), Math.max(0.4, sz.y + 0.18), Math.max(0.5, sz.z + 0.18));
          const alertEdges = new THREE.EdgesGeometry(alertGeo);
          const alertLine = new THREE.LineSegments(
            alertEdges,
            new THREE.LineBasicMaterial({ color: 0xef4444, transparent: true, opacity: 0.95 })
          );
          alertLine.position.set(ctr.x - xPos, ctr.y - yPos, ctr.z - zPos);
          built.group.add(alertLine);
        }
        group.add(built.group);
        attachmentObjByIdRef.current.set(att.id, built.group);
        if (built.servoHorn) servoHornsRef.current.push(built.servoHorn);
        if (built.neopixelMats) neopixelMatsRef.current.push(...built.neopixelMats);
        if (built.clickableTrigger) interactiveMeshesRef.current.push(built.clickableTrigger);
      });

      const rebuildWires = () => {
        const wg = wiresGroupRef.current;
        if (!wg) return;
        wg.clear();
        if (!showWires) return;

        attachments.forEach((att) => {
          const spec = accById.get(att.accessory_id);
          const obj = attachmentObjByIdRef.current.get(att.id);
          if (!spec || !obj) return;
          const bx = obj.position.x;
          const by = obj.position.y;
          const bz = obj.position.z;

          spec.wires.forEach((wire, wIdx) => {
            const targetPinId =
              wire.to_role === "signal"
                ? att.pin
                : wire.to_role === "secondary"
                  ? att.secondary_pin || spec.secondary_pin || "P2"
                  : wire.to_role;
            const startX = pinXById.get(targetPinId) ?? 0;
            const startZ =
              boardId === "rpi5_16gb" || boardId === "rpi4_8gb" || boardId === "universal_pi"
                ? 2.55
                : boardId === "rpi_zero2w"
                  ? 1.35
                  : boardId === "xiao_mg24_sense" ||
                    boardId === "xiao_esp32s3" ||
                    boardId === "xiao_esp32s3_sense" ||
                    boardId === "xiao_nrf52840"
                    ? 0.82
                    : boardId === "esp32_cam_ov2640"
                      ? 1.18
                      : 1.95;
            const start = new THREE.Vector3(startX, 0.24, startZ);
            const end = new THREE.Vector3(bx + (wIdx - 1) * 0.22, by + 0.34, bz - 0.5);

            // Molded Dupont connector boots at board & module terminals
            const boot1 = new THREE.Mesh(new RoundedBoxGeometry(0.18, 0.22, 0.32, 2, 0.03), dupontMat);
            boot1.position.copy(start);
            const boot2 = new THREE.Mesh(new RoundedBoxGeometry(0.18, 0.22, 0.32, 2, 0.03), dupontMat);
            boot2.position.copy(end);
            wg.add(boot1, boot2);

            const arcHeight = 0.75 + wIdx * 0.14;
            const mid1 = new THREE.Vector3(startX, arcHeight, start.z + (end.z - start.z) * 0.3);
            const mid2 = new THREE.Vector3(end.x, arcHeight * 0.9, start.z + (end.z - start.z) * 0.72);
            const curve = new THREE.CatmullRomCurve3([start, mid1, mid2, end]);
            const tube = new THREE.Mesh(
              new THREE.TubeGeometry(curve, 24, 0.048, 10, false),
              new THREE.MeshPhysicalMaterial({ color: wire.color, roughness: 0.32, clearcoat: 0.35 })
            );
            tube.castShadow = true;
            wg.add(tube);
          });
        });
      };

      rebuildWiresRef.current = rebuildWires;
      rebuildWires();
    }, [attachments, accessories, pins, showWires, boardId, collidingPartIds]); // eslint-disable-line react-hooks/exhaustive-deps

    // Render Draggable 3D CAD Feature Gizmos (CUT / JOIN / INTERSECT) when editing enclosure
    useEffect(() => {
      const cfg = cadFeatureGroupRef.current;
      if (!cfg) return;
      cfg.clear();
      cadFeatureObjByIdRef.current.clear();

      if (!showEnclosure || printPlateMode) return;
      const draggable = cadFeatures.filter((f) => f.enabled && f.kind !== "shell_enclosure");
      draggable.forEach((feat) => {
        const isSel = feat.id === selectedCadFeatureId;
        const w = Math.max(0.3, (feat.size_mm?.[0] || 15) / 10);
        const l = Math.max(0.3, (feat.size_mm?.[1] || 15) / 10);
        const h = Math.max(0.3, (feat.size_mm?.[2] || 10) / 10);
        const px = (feat.position_mm?.[0] || 0) / 10;
        const py = (feat.position_mm?.[2] || 0) / 10 + h * 0.5;
        const pz = -(feat.position_mm?.[1] || 0) / 10;

        const color =
          feat.operation === "cut" ? 0xf43f5e : feat.operation === "intersect" ? 0x38bdf8 : 0x10b981;
        const g = new THREE.Group();
        const geo = new THREE.BoxGeometry(w, h, l);
        const fill = new THREE.Mesh(
          geo,
          new THREE.MeshBasicMaterial({
            color,
            transparent: true,
            opacity: isSel ? 0.24 : 0.08,
            depthWrite: false,
          })
        );
        const edges = new THREE.LineSegments(
          new THREE.EdgesGeometry(geo),
          new THREE.LineBasicMaterial({
            color,
            transparent: true,
            opacity: isSel ? 0.95 : 0.45,
          })
        );
        g.add(fill, edges);
        g.position.set(px, py, pz);
        g.userData = { cadFeatureId: feat.id, origZMm: feat.position_mm?.[2] ?? 0 };
        cfg.add(g);
        cadFeatureObjByIdRef.current.set(feat.id, g);
      });
    }, [cadFeatures, selectedCadFeatureId, showEnclosure, printPlateMode]);

    // Render Parametric 3D-Printable Enclosure & Custom Shapes (1 unit = 10 mm, Y = up)
    useEffect(() => {
      const encGroup = enclosureGroupRef.current;
      if (!encGroup) return;
      encGroup.clear();

      const isWire = renderMode === "wireframe";
      const isTrans = renderMode === "translucent";

      if (showEnclosure && enclosureConfig?.enabled) {
        const w = (enclosureConfig.width_mm || 80) / 10;
        const l = (enclosureConfig.length_mm || 70) / 10;
        const h = (enclosureConfig.height_mm || 28) / 10;
        const wall = (enclosureConfig.wall_mm || 2.4) / 10;
        const floorH = (enclosureConfig.floor_mm || 2.4) / 10;
        const cx = ((enclosureConfig.center_mm?.[0] ?? 0) as number) / 10;
        const cz = -((enclosureConfig.center_mm?.[1] ?? 0) as number) / 10;

        const shellMat = new THREE.MeshPhysicalMaterial({
          color: new THREE.Color(enclosureConfig.color_hex || "#38bdf8"),
          roughness: 0.24,
          metalness: 0.05,
          clearcoat: 0.65,
          transparent: true,
          opacity: isTrans ? 0.24 : 0.62,
          wireframe: false,
        });

        // Base plate resting on ESD mat (y = 0)
        const baseMesh = new THREE.Mesh(new RoundedBoxGeometry(w, floorH, l, 3, 0.08), shellMat);
        baseMesh.position.set(cx, floorH * 0.5, cz);
        encGroup.add(baseMesh);

        if (enclosureConfig.style !== "mounting_plate_bracket") {
          const wallH =
            enclosureConfig.style === "open_tray_cradle" ? Math.max(0.6, (h - floorH) * 0.48) : h - floorH;
          const yMid = floorH + wallH * 0.5;
          const front = new THREE.Mesh(new RoundedBoxGeometry(w, wallH, wall, 2, 0.04), shellMat);
          front.position.set(cx, yMid, cz + (l - wall) * 0.5);
          const back = new THREE.Mesh(new RoundedBoxGeometry(w, wallH, wall, 2, 0.04), shellMat);
          back.position.set(cx, yMid, cz - (l - wall) * 0.5);
          const innerL = Math.max(0.2, l - 2 * wall);
          const left = new THREE.Mesh(new RoundedBoxGeometry(wall, wallH, innerL, 2, 0.04), shellMat);
          left.position.set(cx - (w - wall) * 0.5, yMid, cz);
          const right = new THREE.Mesh(new RoundedBoxGeometry(wall, wallH, innerL, 2, 0.04), shellMat);
          right.position.set(cx + (w - wall) * 0.5, yMid, cz);
          encGroup.add(front, back, left, right);
        }

        if (enclosureConfig.include_standoffs) {
          const stH = (enclosureConfig.standoff_height_mm || 5.0) / 10;
          const bossMat = new THREE.MeshPhysicalMaterial({
            color: 0xf59e0b,
            metalness: 0.65,
            roughness: 0.25,
            wireframe: isWire,
          });
          for (const st of enclosureConfig.standoffs_mm || []) {
            const boss = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.3, stH, 18), bossMat);
            boss.position.set((st.x_mm || 0) / 10, floorH + stH * 0.5, -(st.y_mm || 0) / 10);
            encGroup.add(boss);
          }
        }

        if (
          enclosureConfig.include_lid &&
          (enclosureConfig.style === "box_with_lid" || enclosureConfig.style === "snap_fit_case")
        ) {
          const explode = (enclosureConfig.lid_explode_mm || 0) / 10;
          const lidMat = new THREE.MeshPhysicalMaterial({
            color: 0x22d3ee,
            roughness: 0.16,
            clearcoat: 0.9,
            transparent: true,
            opacity: isTrans ? 0.18 : 0.38,
            wireframe: isWire,
          });
          const lid = new THREE.Mesh(new RoundedBoxGeometry(w, floorH, l, 3, 0.08), lidMat);
          lid.position.set(cx, h + floorH * 0.5 + explode, cz);
          encGroup.add(lid);
        }
      }

      for (const shp of customShapes || []) {
        const sx = (shp.size_mm?.[0] || 24) / 10;
        const sz = (shp.size_mm?.[1] || 24) / 10;
        const sy = (shp.size_mm?.[2] || 10) / 10;
        const px = (shp.position_mm?.[0] || 0) / 10;
        const pz = -(shp.position_mm?.[1] || 0) / 10;
        const py = (shp.position_mm?.[2] || 0) / 10;
        const mat = new THREE.MeshPhysicalMaterial({
          color: new THREE.Color(shp.color_hex || "#f97316"),
          roughness: 0.28,
          clearcoat: 0.5,
          transparent: isTrans,
          opacity: isTrans ? 0.45 : 0.95,
          wireframe: isWire,
        });
        let mesh: THREE.Object3D;
        if (shp.kind === "cylinder" || shp.kind === "standoff_post") {
          mesh = new THREE.Mesh(new THREE.CylinderGeometry(sx * 0.5, sx * 0.5, sy, 28), mat);
        } else if (shp.kind === "bracket_l") {
          const bg = new THREE.Group();
          const b1 = new THREE.Mesh(new RoundedBoxGeometry(sx, 0.24, sz, 2, 0.04), mat);
          b1.position.y = -sy * 0.5 + 0.12;
          const b2 = new THREE.Mesh(new RoundedBoxGeometry(sx, sy, 0.24, 2, 0.04), mat);
          b2.position.z = -sz * 0.5 + 0.12;
          bg.add(b1, b2);
          mesh = bg;
        } else {
          mesh = new THREE.Mesh(new RoundedBoxGeometry(sx, sy, sz, 3, 0.08), mat);
        }
        mesh.position.set(px, py + sy * 0.5, pz);
        encGroup.add(mesh);
      }

      enableShadows(encGroup);
    }, [enclosureConfig, customShapes, renderMode, showEnclosure]);

    // Stream EXACT manifold3d boolean-cut .GLB solid into the studio viewport with real material PBR!
    useEffect(() => {
      const solidGroup = cadSolidGroupRef.current;
      if (!solidGroup) return;
      solidGroup.clear();
      if (!showEnclosure || !cadPreviewGlbUrl) return;

      let cancelled = false;
      const loader = new GLTFLoader();
      const mat = cadMaterial;
      const isTrans = renderMode === "translucent" || (mat?.transmission ?? 0) > 0.1;
      const pbrMat = new THREE.MeshPhysicalMaterial({
        color: showOverhangHeatmap ? new THREE.Color("#ffffff") : new THREE.Color(mat?.color_hex || "#38bdf8"),
        vertexColors: showOverhangHeatmap,
        roughness: mat?.roughness ?? 0.35,
        metalness: mat?.metalness ?? 0.05,
        clearcoat: mat?.clearcoat ?? 0.3,
        transparent: isTrans,
        opacity: renderMode === "translucent" ? 0.38 : (mat?.transmission ?? 0) > 0.1 ? 0.72 : 0.96,
        clippingPlanes: sectionAxis !== "none" ? [clippingPlaneRef.current] : [],
        side: THREE.DoubleSide,
      });

      loader.load(
        cadPreviewGlbUrl,
        (gltf) => {
          if (cancelled || !cadSolidGroupRef.current) return;
          gltf.scene.traverse((obj) => {
            if (obj instanceof THREE.Mesh) {
              obj.material = pbrMat;
              obj.castShadow = true;
              obj.receiveShadow = true;
              if (renderMode === "wireframe") {
                obj.visible = false;
              }
            }
          });
          cadSolidGroupRef.current.clear();
          cadSolidGroupRef.current.add(gltf.scene);
          // Refresh clean CAD feature edges if in wireframe mode
          if (renderMode === "wireframe" && cadEdgesGroupRef.current) {
            gltf.scene.updateMatrixWorld(true);
            gltf.scene.traverse((obj) => {
              if (obj instanceof THREE.Mesh) {
                const line = new THREE.LineSegments(
                  new THREE.EdgesGeometry(obj.geometry, 26),
                  new THREE.LineBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.78 })
                );
                line.applyMatrix4(obj.matrixWorld);
                cadEdgesGroupRef.current?.add(line);
              }
            });
          }
        },
        undefined,
        () => {
          // silent fallback if preview not ready
        }
      );

      return () => {
        cancelled = true;
      };
    }, [cadPreviewGlbUrl, cadMaterial, showEnclosure, renderMode, showOverhangHeatmap, sectionAxis]);

    // Update live 3D Section-Cut Clipping Plane (X / Y / Z)
    useEffect(() => {
      const plane = clippingPlaneRef.current;
      const offset = sectionPosMm / 10;
      if (sectionAxis === "x") plane.set(new THREE.Vector3(-1, 0, 0), offset);
      else if (sectionAxis === "y") plane.set(new THREE.Vector3(0, 0, 1), offset);
      else if (sectionAxis === "z") plane.set(new THREE.Vector3(0, -1, 0), Math.max(0.1, offset));
      else plane.set(new THREE.Vector3(0, -1, 0), 999);

      cadSolidGroupRef.current?.traverse((obj) => {
        if (obj instanceof THREE.Mesh && obj.material instanceof THREE.Material) {
          obj.material.clippingPlanes = sectionAxis !== "none" ? [plane] : [];
          obj.material.needsUpdate = true;
        }
      });
    }, [sectionAxis, sectionPosMm]);

    // Print Plate Mode: render real printer build bed & hide electronics board/wires
    useEffect(() => {
      const pp = printPlateGroupRef.current;
      if (!pp) return;
      pp.clear();

      if (boardGroupRef.current) boardGroupRef.current.visible = !printPlateMode;
      if (attachmentsGroupRef.current) attachmentsGroupRef.current.visible = !printPlateMode;
      if (wiresGroupRef.current) wiresGroupRef.current.visible = !printPlateMode;

      if (printPlateMode) {
        const bw = (printerBedMm[0] || 256) / 10;
        const bl = (printerBedMm[1] || 256) / 10;
        const bh = (printerBedMm[2] || 256) / 10;

        // Textured golden-amber PEI print bed sheet
        const plate = new THREE.Mesh(
          new THREE.BoxGeometry(bw, 0.08, bl),
          new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.85, metalness: 0.25 })
        );
        plate.position.set(0, -0.04, 0);
        plate.receiveShadow = true;

        const border = new THREE.LineSegments(
          new THREE.EdgesGeometry(new THREE.BoxGeometry(bw, 0.08, bl)),
          new THREE.LineBasicMaterial({ color: 0xe05a10 })
        );
        border.position.set(0, 0.01, 0);

        const volCage = new THREE.LineSegments(
          new THREE.EdgesGeometry(new THREE.BoxGeometry(bw, bh, bl)),
          new THREE.LineBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.18 })
        );
        volCage.position.set(0, bh * 0.5, 0);

        pp.add(plate, border, volCage);
      }
    }, [printPlateMode, printerBedMm]);

    // Render translucent red/orange ghost cutter tool when editing a CUT/INTERSECT CAD feature
    useEffect(() => {
      const ghost = cadGhostGroupRef.current;
      if (!ghost) return;
      ghost.clear();
      if (!selectedCadFeature || !selectedCadFeature.enabled) return;
      if (selectedCadFeature.operation === "join") return;
      const [w, l, h] = selectedCadFeature.size_mm;
      const [px, py, pz] = selectedCadFeature.position_mm;
      const [rx, ry, rz] = selectedCadFeature.rotation_deg;
      const geo =
        selectedCadFeature.kind === "cylinder"
          ? new THREE.CylinderGeometry((w / 10) * 0.5, (w / 10) * 0.5, h / 10, 24)
          : new THREE.BoxGeometry(w / 10, h / 10, l / 10);
      const color = selectedCadFeature.operation === "cut" ? 0xef4444 : 0xa855f7;
      const mesh = new THREE.Mesh(
        geo,
        new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.24, depthWrite: false })
      );
      const edges = new THREE.LineSegments(
        new THREE.EdgesGeometry(geo, 20),
        new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.9 })
      );
      mesh.add(edges);
      mesh.position.set(px / 10, pz / 10 + (h / 10) * 0.5, -py / 10);
      mesh.rotation.set(THREE.MathUtils.degToRad(rx), THREE.MathUtils.degToRad(rz), THREE.MathUtils.degToRad(ry));
      ghost.add(mesh);
    }, [selectedCadFeature]);

    // Apply Solid / Translucent / Clean CAD Wireframe (EdgesGeometry, ZERO glare/bloom/triangles!)
    useEffect(() => {
      const scene = sceneRef.current;
      const lights = lightsRef.current;
      const bloom = bloomPassRef.current;
      const cadEdges = cadEdgesGroupRef.current;
      const isWire = renderMode === "wireframe";

      if (scene && lights) {
        if (isWire) {
          scene.environment = null;
          lights.key.intensity = 0;
          lights.fill.intensity = 0;
          lights.rim.intensity = 0;
          lights.wireAmbient.intensity = 0.65;
        } else {
          scene.environment = envTexRef.current;
          scene.environmentIntensity = 0.45;
          lights.key.intensity = 1.15;
          lights.fill.intensity = 0.45;
          lights.rim.intensity = 0.3;
          lights.wireAmbient.intensity = 0.25;
        }
      }
      if (bloom) {
        bloom.enabled = !isWire;
      }

      if (cadEdges) {
        cadEdges.clear();
      }

      const apply = (root: THREE.Object3D | null, edgeColor: number, opacity: number) => {
        if (!root) return;
        root.updateMatrixWorld(true);
        root.traverse((obj) => {
          if (obj instanceof THREE.Mesh && obj.material instanceof THREE.Material) {
            const m = obj.material as THREE.MeshStandardMaterial;
            if ("wireframe" in m) m.wireframe = false;
            if (isWire) {
              // Hide dense triangulated mesh faces; draw only crisp CAD feature edges (> 28 deg)
              obj.visible = false;
              if (cadEdges) {
                const edgesGeo = new THREE.EdgesGeometry(obj.geometry, 28);
                const line = new THREE.LineSegments(
                  edgesGeo,
                  new THREE.LineBasicMaterial({
                    color: edgeColor,
                    transparent: true,
                    opacity,
                  })
                );
                line.applyMatrix4(obj.matrixWorld);
                cadEdges.add(line);
              }
            } else {
              obj.visible = true;
              if (renderMode === "translucent") {
                m.transparent = true;
                m.opacity = 0.52;
              } else if (!m.transparent || m.opacity < 0.99) {
                m.opacity = 1.0;
              }
            }
          }
        });
      };

      apply(boardGroupRef.current, 0x94a3b8, 0.82);
      apply(attachmentsGroupRef.current, 0xe2e8f0, 0.88);
      apply(enclosureGroupRef.current, 0x38bdf8, 0.65);
      apply(cadSolidGroupRef.current, 0x38bdf8, 0.78);
    }, [renderMode, attachments, enclosureConfig, customShapes, showEnclosure, cadPreviewGlbUrl]);

    const cursorClass = caliperMode
      ? "cursor-crosshair"
      : cursorStyle === "grabbing"
        ? "cursor-grabbing"
        : cursorStyle === "grab"
          ? "cursor-grab"
          : "cursor-default";

    return (
      <div className={`relative h-full w-full ${cursorClass}`}>
        <div ref={mountRef} className="h-full w-full" />
        {/* Live Studio CAD Direct-Drag Readout Pill */}
        {dragReadout && (
          <div className="pointer-events-none absolute top-2 left-1/2 -translate-x-1/2 rounded-full border border-eigenia-sky/60 bg-slate-950/90 px-3 py-1 font-mono text-[10px] font-semibold text-eigenia-sky shadow-lg backdrop-blur">
            {dragReadout}
          </div>
        )}
        <div className="pointer-events-none absolute top-2 left-2 rounded border border-white/10 bg-slate-950/75 px-2 py-0.5 font-mono text-[9px] text-slate-300 backdrop-blur">
          {caliperMode
            ? "3D Caliper Mode · Click 2 Surfaces to Measure (mm)"
            : "Orbit: Drag · Pan: Right/Shift+Drag · Zoom: Scroll · Move Part: Drag"}
        </div>

        {/* Floating On-Canvas Camera & Manipulation Control Pod */}
        <div
          onPointerDown={(e) => e.stopPropagation()}
          className="absolute bottom-11 left-2.5 z-20 flex flex-wrap items-center gap-1 rounded-lg border border-white/15 bg-slate-950/85 p-1 font-mono text-[10px] text-slate-200 shadow-lg backdrop-blur-md"
        >
          <button
            type="button"
            onClick={() => zoomCameraBy(0.8)}
            title="Zoom In"
            className="rounded border border-white/10 bg-slate-900 px-2 py-0.5 font-bold hover:border-cyan-400 hover:text-cyan-300 cursor-pointer"
          >
            +
          </button>
          <button
            type="button"
            onClick={() => zoomCameraBy(1.25)}
            title="Zoom Out"
            className="rounded border border-white/10 bg-slate-900 px-2 py-0.5 font-bold hover:border-cyan-400 hover:text-cyan-300 cursor-pointer"
          >
            -
          </button>
          <button
            type="button"
            onClick={() => applyPresetToCamera("iso")}
            title="Fit active board to viewport"
            className="rounded border border-cyan-500/40 bg-cyan-950/60 px-2 py-0.5 font-semibold text-cyan-200 hover:bg-cyan-900/70 cursor-pointer"
          >
            Fit
          </button>
          {(["iso", "top", "front", "back"] as const).map((view) => (
            <button
              key={view}
              type="button"
              onClick={() => applyPresetToCamera(view)}
              className="rounded px-1.5 py-0.5 uppercase text-slate-300 hover:bg-white/10 hover:text-white cursor-pointer"
            >
              {view}
            </button>
          ))}
        </div>
      </div>
    );
  }
);
