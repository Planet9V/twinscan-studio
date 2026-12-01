import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import type { BoardId, MicrobitAccessorySpec, MicrobitTrigger } from "@/lib/microbitApi";

/**
 * Generates a high-DPI matte dark-slate ESD engineering workbench mat texture
 * with 10 mm major and 2 mm minor drafting lines and millimeter origin crosshairs.
 */
export function createWorkbenchGridTexture(): THREE.CanvasTexture {
  const size = 1024;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d")!;

  // Matte anti-static ESD mat base
  ctx.fillStyle = "#0b111d";
  ctx.fillRect(0, 0, size, size);

  // Subtle micro-grain noise for realistic matte silicone mat finish
  ctx.fillStyle = "rgba(255,255,255,0.014)";
  for (let i = 0; i < 4000; i++) {
    const x = (i * 73) % size;
    const y = (i * 137) % size;
    ctx.fillRect(x, y, 2, 2);
  }

  // Minor grid (2 mm subdivisions)
  const stepMinor = size / 40;
  ctx.strokeStyle = "rgba(56, 189, 248, 0.06)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let i = 0; i <= 40; i++) {
    const p = i * stepMinor;
    ctx.moveTo(p, 0);
    ctx.lineTo(p, size);
    ctx.moveTo(0, p);
    ctx.lineTo(size, p);
  }
  ctx.stroke();

  // Major grid (10 mm lines)
  const stepMajor = size / 8;
  ctx.strokeStyle = "rgba(56, 189, 248, 0.16)";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  for (let i = 0; i <= 8; i++) {
    const p = i * stepMajor;
    ctx.moveTo(p, 0);
    ctx.lineTo(p, size);
    ctx.moveTo(0, p);
    ctx.lineTo(size, p);
  }
  ctx.stroke();

  // Crisp drafting tick marks at intersections
  ctx.strokeStyle = "rgba(224, 90, 16, 0.35)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(size / 2 - 14, size / 2);
  ctx.lineTo(size / 2 + 14, size / 2);
  ctx.moveTo(size / 2, size / 2 - 14);
  ctx.lineTo(size / 2, size / 2 + 14);
  ctx.stroke();

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(4, 4);
  tex.anisotropy = 8;
  return tex;
}

/** High-DPI procedural BBC micro:bit v2.2 PCB front silkscreen texture. */
export function createMicrobitFrontTexture(): THREE.CanvasTexture {
  const w = 1024;
  const h = 834;
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d")!;

  // Matte-black FR4 solder mask
  ctx.fillStyle = "#111622";
  ctx.fillRect(0, 0, w, h);

  // Diagonal copper-under-mask subtle trace pattern
  ctx.strokeStyle = "rgba(38, 52, 76, 0.55)";
  ctx.lineWidth = 4;
  for (let i = 0; i < 16; i++) {
    ctx.beginPath();
    ctx.moveTo(140 + i * 48, 610);
    ctx.lineTo(140 + i * 48, 760);
    ctx.stroke();
  }

  // Colorful micro:bit v2.2 geometric top-left silkscreen accent
  ctx.strokeStyle = "#38bdf8";
  ctx.lineWidth = 10;
  ctx.beginPath();
  ctx.moveTo(56, 130);
  ctx.lineTo(190, 52);
  ctx.lineTo(295, 118);
  ctx.stroke();

  ctx.strokeStyle = "#e05a10";
  ctx.lineWidth = 7;
  ctx.beginPath();
  ctx.moveTo(745, 76);
  ctx.lineTo(950, 140);
  ctx.stroke();

  // Button A & B silkscreen labels
  ctx.fillStyle = "#f8fafc";
  ctx.font = "bold 56px ui-monospace, SFMono-Regular, monospace";
  ctx.textAlign = "center";
  ctx.fillText("A", 142, 315);
  ctx.fillText("B", 882, 315);

  // LED matrix frame silkscreen
  ctx.strokeStyle = "rgba(248, 250, 252, 0.35)";
  ctx.lineWidth = 3;
  ctx.strokeRect(272, 238, 480, 344);

  // Bottom edge pad labels (0, 1, 2, 3V, GND)
  ctx.fillStyle = "#f8fafc";
  ctx.font = "bold 40px ui-monospace, SFMono-Regular, monospace";
  const labels = [
    { txt: "0", x: 164 },
    { txt: "1", x: 336 },
    { txt: "2", x: 512 },
    { txt: "3V", x: 688 },
    { txt: "GND", x: 860 },
  ];
  for (const lb of labels) {
    ctx.fillText(lb.txt, lb.x, 650);
  }

  // Mic indicator silkscreen
  ctx.fillStyle = "#cbd5e1";
  ctx.font = "bold 24px ui-monospace, monospace";
  ctx.fillText("MIC", 740, 175);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

/** High-DPI procedural Hiwonder / Sensor breakout PCB silkscreen texture. */
export function createModulePcbTexture(
  title: string,
  subtitle: string,
  boardHex = "#0c1d36",
  accentHex = "#38bdf8"
): THREE.CanvasTexture {
  const w = 512;
  const h = 256;
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d")!;

  ctx.fillStyle = boardHex;
  ctx.fillRect(0, 0, w, h);

  // Crisp PCB border silkscreen
  ctx.strokeStyle = "rgba(248, 250, 252, 0.45)";
  ctx.lineWidth = 4;
  ctx.strokeRect(10, 10, w - 20, h - 20);

  // Subtle copper traces
  ctx.strokeStyle = "rgba(255,255,255,0.08)";
  ctx.lineWidth = 3;
  for (let i = 0; i < 6; i++) {
    ctx.beginPath();
    ctx.moveTo(40 + i * 75, 22);
    ctx.lineTo(40 + i * 75, h - 22);
    ctx.stroke();
  }

  // Accent stripe
  ctx.fillStyle = accentHex;
  ctx.fillRect(14, 14, w - 28, 10);

  // Silkscreen markings
  ctx.fillStyle = "#f8fafc";
  ctx.font = "bold 26px ui-monospace, SFMono-Regular, monospace";
  ctx.textAlign = "left";
  ctx.fillText(title.slice(0, 22), 26, 62);

  ctx.fillStyle = "#94a3b8";
  ctx.font = "bold 18px ui-monospace, SFMono-Regular, monospace";
  ctx.fillText(subtitle.slice(0, 28), 26, 228);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

/** Enable shadows recursively on any procedural hardware assembly. */
export function enableShadows(obj: THREE.Object3D): void {
  obj.traverse((child) => {
    if (child instanceof THREE.Mesh) {
      child.castShadow = true;
      child.receiveShadow = true;
    }
  });
}

/** Shared high-end physical materials for studio hardware realism. */
export function createStudioMaterials() {
  return {
    enigGold: new THREE.MeshPhysicalMaterial({
      color: 0xeab308,
      metalness: 0.94,
      roughness: 0.16,
      clearcoat: 0.3,
    }),
    brushedSteel: new THREE.MeshPhysicalMaterial({
      color: 0xcbd5e1,
      metalness: 0.9,
      roughness: 0.24,
    }),
    darkIcPlastic: new THREE.MeshPhysicalMaterial({
      color: 0x151b26,
      metalness: 0.08,
      roughness: 0.55,
      clearcoat: 0.15,
    }),
    whiteJst: new THREE.MeshPhysicalMaterial({
      color: 0xf1f5f9,
      metalness: 0.02,
      roughness: 0.38,
      clearcoat: 0.2,
    }),
    blackDupont: new THREE.MeshPhysicalMaterial({
      color: 0x0f172a,
      metalness: 0.05,
      roughness: 0.45,
    }),
  };
}

/**
 * Builds a photorealistic 1:1 mm (1 unit = 10 mm) controller board lying flat
 * on the engineering workbench (Y = up, X = width, Z = length).
 */
export function buildPbrControllerBoard(
  boardId: BoardId
): {
  group: THREE.Group;
  ledMeshes: THREE.Mesh[][];
  interactiveMeshes: THREE.Object3D[];
} {
  const group = new THREE.Group();
  const ledMeshes: THREE.Mesh[][] = [];
  const interactiveMeshes: THREE.Object3D[] = [];
  const mats = createStudioMaterials();

  if (
    boardId === "xiao_mg24_sense" ||
    boardId === "xiao_esp32s3" ||
    boardId === "xiao_esp32s3_sense" ||
    boardId === "xiao_nrf52840"
  ) {
    const isEsp32S3 = boardId === "xiao_esp32s3" || boardId === "xiao_esp32s3_sense";
    const isSenseCam = boardId === "xiao_esp32s3_sense";
    const isNrf = boardId === "xiao_nrf52840";
    const title = isSenseCam
      ? "XIAO ESP32S3 SENSE"
      : isEsp32S3
        ? "XIAO ESP32S3"
        : isNrf
          ? "XIAO nRF52840"
          : "XIAO MG24";
    const subtitle = isSenseCam
      ? "OV2640 CAM + MIC + BLE"
      : isEsp32S3
        ? "X004IJNBVP · BLE+WIFI"
        : isNrf
          ? "nRF52840 SENSE · BLE"
          : "EFR32MG24 · MATTER";
    const accent = isSenseCam ? "#ec4899" : isEsp32S3 ? "#f97316" : isNrf ? "#38bdf8" : "#22d3ee";
    const pcbTex = createModulePcbTexture(title, subtitle, "#0b0f17", accent);
    const pcbMat = new THREE.MeshPhysicalMaterial({
      map: pcbTex,
      roughness: 0.25,
      metalness: 0.12,
      clearcoat: 0.85,
      clearcoatRoughness: 0.12,
    });
    const pcb = new THREE.Mesh(new RoundedBoxGeometry(2.1, 0.16, 1.78, 3, 0.04), pcbMat);
    pcb.position.y = isEsp32S3 ? 0.42 : 0.08;
    group.add(pcb);

    // USB-C receptacle (brushed steel shell overhanging left edge)
    const usbc = new THREE.Mesh(new RoundedBoxGeometry(0.74, 0.31, 0.89, 2, 0.06), mats.brushedSteel);
    usbc.position.set(-0.78, (isEsp32S3 ? 0.65 : 0.31), 0);
    group.add(usbc);

    // Silver RF Shield Can (ESP32-S3 / EFR32MG24 / nRF52840 + BLE/WiFi antenna)
    const rfCan = new THREE.Mesh(new RoundedBoxGeometry(0.92, 0.22, 1.05, 2, 0.03), mats.brushedSteel);
    rfCan.position.set(0.28, (isEsp32S3 ? 0.61 : 0.27), 0);
    group.add(rfCan);

    // On XIAO ESP32S3, include tiny u.FL antenna connector; on Sense add stacked camera + PDM mic board
    if (isEsp32S3) {
      const ufl = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.12, 16), mats.enigGold);
      ufl.position.set(0.86, 0.56, 0.32);
      group.add(ufl);
    }
    if (isSenseCam) {
      const senseBoard = new THREE.Mesh(new RoundedBoxGeometry(1.92, 0.14, 1.68, 2, 0.03), mats.darkIcPlastic);
      senseBoard.position.set(0, 0.86, 0);
      const camHousing = new THREE.Mesh(new RoundedBoxGeometry(0.84, 0.42, 0.84, 2, 0.04), mats.darkIcPlastic);
      camHousing.position.set(0.24, 1.12, 0);
      const lensBarrel = new THREE.Mesh(
        new THREE.CylinderGeometry(0.32, 0.34, 0.24, 24),
        mats.brushedSteel
      );
      lensBarrel.position.set(0.24, 1.42, 0);
      const lensGlass = new THREE.Mesh(
        new THREE.CylinderGeometry(0.2, 0.2, 0.06, 20),
        new THREE.MeshPhysicalMaterial({ color: 0x0ea5e9, metalness: 0.2, roughness: 0.05, clearcoat: 1.0 })
      );
      lensGlass.position.set(0.24, 1.54, 0);
      const pdmMic = new THREE.Mesh(new RoundedBoxGeometry(0.35, 0.12, 0.28, 1, 0.02), mats.brushedSteel);
      pdmMic.position.set(-0.55, 0.99, 0.44);
      group.add(senseBoard, camHousing, lensBarrel, lensGlass, pdmMic);
    }

    // IMU / Boot chip + User Amber LED & Power Green LED
    const imu = new THREE.Mesh(new RoundedBoxGeometry(0.28, 0.08, 0.24, 2, 0.02), mats.darkIcPlastic);
    imu.position.set(-0.22, (isEsp32S3 ? 0.54 : 0.2), 0.42);
    const pwrLed = new THREE.Mesh(
      new RoundedBoxGeometry(0.12, 0.06, 0.08, 1, 0.01),
      new THREE.MeshStandardMaterial({ color: 0x22c55e, emissive: 0x16a34a, emissiveIntensity: 1.6 })
    );
    pwrLed.position.set(-0.28, (isEsp32S3 ? 0.53 : 0.19), -0.45);
    const usrLed = new THREE.Mesh(
      new RoundedBoxGeometry(0.12, 0.06, 0.08, 1, 0.01),
      new THREE.MeshStandardMaterial({ color: 0xf59e0b, emissive: 0xd97706, emissiveIntensity: 1.3 })
    );
    usrLed.position.set(-0.1, (isEsp32S3 ? 0.53 : 0.19), -0.45);
    group.add(imu, pwrLed, usrLed);

    // 7+7 Castellated 2.54mm Gold Side Header Pins (with pre-soldered downward legs for X004IJNBVP!)
    for (let i = 0; i < 7; i++) {
      const px = -0.76 + i * 0.254;
      for (const pz of [-0.82, 0.82]) {
        const pad = new THREE.Mesh(new RoundedBoxGeometry(0.13, 0.19, 0.18, 2, 0.02), mats.enigGold);
        pad.position.set(px, (isEsp32S3 ? 0.44 : 0.1), pz);
        const hdrPin = new THREE.Mesh(
          new THREE.CylinderGeometry(0.028, 0.028, isEsp32S3 ? 0.96 : 0.56, 8),
          mats.enigGold
        );
        hdrPin.position.set(px, (isEsp32S3 ? 0.48 : 0.34), pz * 0.92);
        group.add(pad, hdrPin);
      }
    }

    enableShadows(group);
    return { group, ledMeshes, interactiveMeshes };
  }

  if (boardId === "esp32_cam_ov2640") {
    // 40.5 x 27.0 x 1.6 mm Aideepen ESP32-CAM with OV2640 + microSD + SMA antenna
    const pcbTex = createModulePcbTexture("ESP32-CAM OV2640", "ESP32-S · 2MP CAM + SD", "#0b0f17", "#38bdf8");
    const pcbMat = new THREE.MeshPhysicalMaterial({
      map: pcbTex,
      roughness: 0.25,
      metalness: 0.12,
      clearcoat: 0.85,
    });
    const pcb = new THREE.Mesh(new RoundedBoxGeometry(4.05, 0.16, 2.7, 3, 0.05), pcbMat);
    pcb.position.y = 0.08;
    const rfCan = new THREE.Mesh(new RoundedBoxGeometry(1.45, 0.28, 1.35, 2, 0.03), mats.brushedSteel);
    rfCan.position.set(1.05, 0.28, 0.2);
    const sdSlot = new THREE.Mesh(new RoundedBoxGeometry(1.42, 0.18, 1.5, 2, 0.03), mats.brushedSteel);
    sdSlot.position.set(-1.15, 0.22, -0.35);
    const camBox = new THREE.Mesh(new RoundedBoxGeometry(0.86, 0.48, 0.86, 2, 0.04), mats.darkIcPlastic);
    camBox.position.set(-0.25, 0.4, 0.15);
    const camLens = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.34, 0.26, 24), mats.brushedSteel);
    camLens.position.set(-0.25, 0.74, 0.15);
    const lensGlass = new THREE.Mesh(
      new THREE.CylinderGeometry(0.2, 0.2, 0.06, 20),
      new THREE.MeshPhysicalMaterial({ color: 0x0ea5e9, roughness: 0.05, clearcoat: 1.0 })
    );
    lensGlass.position.set(-0.25, 0.87, 0.15);
    const flashLed = new THREE.Mesh(
      new RoundedBoxGeometry(0.32, 0.12, 0.32, 1, 0.02),
      new THREE.MeshStandardMaterial({ color: 0xfef3c7, emissive: 0xfde047, emissiveIntensity: 0.55 })
    );
    flashLed.position.set(-0.35, 0.22, 0.82);
    const smaJack = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.14, 0.45, 14), mats.enigGold);
    smaJack.rotation.z = Math.PI / 2;
    smaJack.position.set(2.15, 0.25, 0.65);
    const whip = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.14, 3.2, 14), mats.darkIcPlastic);
    whip.rotation.x = Math.PI / 4;
    whip.position.set(2.38, 1.3, 1.65);
    group.add(pcb, rfCan, sdSlot, camBox, camLens, lensGlass, flashLed, smaJack, whip);
    enableShadows(group);
    return { group, ledMeshes, interactiveMeshes };
  }

  if (boardId === "rpi_zero2w") {
    // 65.0 x 30.0 x 1.4 mm Raspberry Pi Zero 2 W PCB
    const pcbTex = createModulePcbTexture("Raspberry Pi Zero 2 W", "RP3A0-AU · 40-PIN GPIO", "#0d4a25", "#4ade80");
    const pcbMat = new THREE.MeshPhysicalMaterial({
      map: pcbTex,
      roughness: 0.24,
      metalness: 0.08,
      clearcoat: 0.9,
      clearcoatRoughness: 0.12,
    });
    const pcb = new THREE.Mesh(new RoundedBoxGeometry(6.5, 0.14, 3.0, 3, 0.05), pcbMat);
    pcb.position.y = 0.07;
    group.add(pcb);

    // RP3A0 SiP package + Wi-Fi metal shield
    const sip = new THREE.Mesh(new RoundedBoxGeometry(1.4, 0.16, 1.4, 2, 0.03), mats.darkIcPlastic);
    sip.position.set(-0.4, 0.22, 0.15);
    const wifiCan = new THREE.Mesh(new RoundedBoxGeometry(1.1, 0.18, 0.85, 2, 0.03), mats.brushedSteel);
    wifiCan.position.set(1.5, 0.23, 0.1);
    const miniHdmi = new THREE.Mesh(new RoundedBoxGeometry(1.1, 0.32, 0.75, 2, 0.04), mats.brushedSteel);
    miniHdmi.position.set(-2.0, 0.3, 1.05);
    const microUsb1 = new THREE.Mesh(new RoundedBoxGeometry(0.75, 0.24, 0.55, 2, 0.03), mats.brushedSteel);
    microUsb1.position.set(0.6, 0.26, 1.2);
    const microUsb2 = new THREE.Mesh(new RoundedBoxGeometry(0.75, 0.24, 0.55, 2, 0.03), mats.brushedSteel);
    microUsb2.position.set(2.1, 0.26, 1.2);
    group.add(sip, wifiCan, miniHdmi, microUsb1, microUsb2);

    // 40-pin GPIO header along back edge
    const hdrBase = new THREE.Mesh(new RoundedBoxGeometry(5.1, 0.22, 0.52, 2, 0.03), mats.darkIcPlastic);
    hdrBase.position.set(0, 0.25, -1.1);
    group.add(hdrBase);
    for (let i = 0; i < 20; i++) {
      for (let row = 0; row < 2; row++) {
        const pin = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.62, 8), mats.enigGold);
        pin.position.set(-2.4 + i * 0.254, 0.48, -1.22 + row * 0.254);
        group.add(pin);
      }
    }

    for (const [hx, hz] of [[-2.9, -1.15], [2.9, -1.15], [-2.9, 1.15], [2.9, 1.15]]) {
      const ring = new THREE.Mesh(new THREE.TorusGeometry(0.2, 0.045, 10, 20), mats.enigGold);
      ring.rotation.x = Math.PI / 2;
      ring.position.set(hx, 0.15, hz);
      group.add(ring);
    }

    enableShadows(group);
    return { group, ledMeshes, interactiveMeshes };
  }

  if (boardId === "rpi5_16gb" || boardId === "rpi4_8gb" || boardId === "universal_pi") {
    // 85.0 x 56.0 x 1.6 mm Raspberry Pi 5 / 4B / Universal 40-Pin Pi SBC PCB
    const title =
      boardId === "rpi4_8gb"
        ? "Raspberry Pi 4B 8GB"
        : boardId === "universal_pi"
          ? "Universal 40-Pin Pi"
          : "Raspberry Pi 5 16GB";
    const sub =
      boardId === "rpi4_8gb"
        ? "BCM2711 · 40-PIN GPIO"
        : boardId === "universal_pi"
          ? "LINUX SBC · 40-PIN GPIO"
          : "BCM2712 · RP1 · 40-PIN GPIO";
    const accent = boardId === "universal_pi" ? "#38bdf8" : "#22c55e";
    const mask = boardId === "universal_pi" ? "#0f3460" : "#0d4a25";
    const pcbTex = createModulePcbTexture(title, sub, mask, accent);
    const pcbMat = new THREE.MeshPhysicalMaterial({
      map: pcbTex,
      roughness: 0.24,
      metalness: 0.08,
      clearcoat: 0.9,
      clearcoatRoughness: 0.12,
    });
    const pcb = new THREE.Mesh(new RoundedBoxGeometry(8.5, 0.16, 5.6, 3, 0.05), pcbMat);
    pcb.position.y = 0.08;
    group.add(pcb);

    // BCM2712 brushed aluminum heatspreader + RP1 die
    const soc = new THREE.Mesh(new RoundedBoxGeometry(1.75, 0.22, 1.75, 2, 0.04), mats.brushedSteel);
    soc.position.set(-1.1, 0.27, 0.15);
    const rp1 = new THREE.Mesh(new RoundedBoxGeometry(1.05, 0.14, 1.05, 2, 0.03), mats.darkIcPlastic);
    rp1.position.set(1.15, 0.23, 0.45);
    group.add(soc, rp1);

    // Dual USB 3.0 (blue tongue), USB 2.0, Gigabit Ethernet brushed steel cages
    const eth = new THREE.Mesh(new RoundedBoxGeometry(2.1, 1.35, 1.55, 2, 0.05), mats.brushedSteel);
    eth.position.set(3.25, 0.83, 1.75);
    const usb3 = new THREE.Mesh(new RoundedBoxGeometry(1.75, 1.5, 1.32, 2, 0.05), mats.brushedSteel);
    usb3.position.set(3.4, 0.9, 0.0);
    const usb2 = new THREE.Mesh(new RoundedBoxGeometry(1.75, 1.5, 1.32, 2, 0.05), mats.brushedSteel);
    usb2.position.set(3.4, 0.9, -1.75);
    group.add(eth, usb3, usb2);

    // 40-pin dual-row gold GPIO header
    const hdrBase = new THREE.Mesh(new RoundedBoxGeometry(5.1, 0.25, 0.52, 2, 0.03), mats.darkIcPlastic);
    hdrBase.position.set(-0.65, 0.28, -2.35);
    group.add(hdrBase);
    for (let i = 0; i < 20; i++) {
      for (let row = 0; row < 2; row++) {
        const pin = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.65, 8), mats.enigGold);
        pin.position.set(-3.05 + i * 0.254, 0.52, -2.47 + row * 0.254);
        group.add(pin);
      }
    }

    // 4 brass-rimmed M2.5 mounting holes
    for (const [hx, hz] of [[-3.9, -2.45], [1.9, -2.45], [-3.9, 2.45], [1.9, 2.45]]) {
      const ring = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.05, 10, 20), mats.enigGold);
      ring.rotation.x = Math.PI / 2;
      ring.position.set(hx, 0.17, hz);
      group.add(ring);
    }

    enableShadows(group);
    return { group, ledMeshes, interactiveMeshes };
  }

  if (boardId === "puppypi_pro") {
    const deckMat = new THREE.MeshPhysicalMaterial({
      color: 0x161e2e,
      roughness: 0.32,
      metalness: 0.45,
      clearcoat: 0.4,
    });
    const deck = new THREE.Mesh(new RoundedBoxGeometry(9.6, 0.35, 6.2, 3, 0.12), deckMat);
    deck.position.y = 1.6;
    group.add(deck);

    // Anodized orange side rails
    const railMat = new THREE.MeshPhysicalMaterial({ color: 0xe05a10, metalness: 0.72, roughness: 0.25 });
    for (const z of [-2.95, 2.95]) {
      const rail = new THREE.Mesh(new RoundedBoxGeometry(9.2, 0.26, 0.22, 2, 0.05), railMat);
      rail.position.set(0, 1.4, z);
      group.add(rail);
    }

    // 4 Quadruped legs
    const legMat = new THREE.MeshPhysicalMaterial({ color: 0x334155, metalness: 0.6, roughness: 0.3 });
    for (const [lx, lz] of [[-3.4, -2.4], [3.4, -2.4], [-3.4, 2.4], [3.4, 2.4]]) {
      const leg = new THREE.Mesh(new RoundedBoxGeometry(0.45, 1.6, 0.45, 2, 0.08), legMat);
      leg.position.set(lx, 0.8, lz);
      group.add(leg);
    }

    // LD19 LiDAR Turret on top
    const lidarBase = new THREE.Mesh(new RoundedBoxGeometry(2.2, 0.55, 2.2, 3, 0.1), mats.darkIcPlastic);
    lidarBase.position.set(-1.2, 2.05, 0);
    const lidarDrum = new THREE.Mesh(
      new THREE.CylinderGeometry(0.95, 1.0, 0.72, 32),
      new THREE.MeshPhysicalMaterial({ color: 0x0f172a, metalness: 0.4, roughness: 0.2, clearcoat: 0.8 })
    );
    lidarDrum.position.set(-1.2, 2.68, 0);
    const lidarRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.96, 0.04, 12, 32),
      new THREE.MeshStandardMaterial({ color: 0x22d3ee, emissive: 0x06b6d4, emissiveIntensity: 1.4 })
    );
    lidarRing.rotation.x = Math.PI / 2;
    lidarRing.position.set(-1.2, 2.72, 0);
    group.add(lidarBase, lidarDrum, lidarRing);

    // WonderEcho AI Voice Box
    const aiBox = new THREE.Mesh(
      new RoundedBoxGeometry(2.3, 0.85, 1.6, 3, 0.12),
      new THREE.MeshPhysicalMaterial({ color: 0x312e81, metalness: 0.2, roughness: 0.3, clearcoat: 0.6 })
    );
    aiBox.position.set(2.2, 2.2, 0);
    group.add(aiBox);

    enableShadows(group);
    return { group, ledMeshes, interactiveMeshes };
  }

  // Default: Photorealistic BBC micro:bit v2.2 (51.6 x 42.0 x 1.6 mm PCB)
  const frontTex = createMicrobitFrontTexture();
  const pcbMatTop = new THREE.MeshPhysicalMaterial({
    map: frontTex,
    roughness: 0.22,
    metalness: 0.08,
    clearcoat: 0.92,
    clearcoatRoughness: 0.1,
  });
  const pcbMatSide = new THREE.MeshPhysicalMaterial({
    color: 0x111622,
    roughness: 0.35,
    metalness: 0.1,
    clearcoat: 0.5,
  });

  const pcb = new THREE.Mesh(
    new RoundedBoxGeometry(5.16, 0.16, 4.2, 3, 0.05),
    pcbMatSide
  );
  pcb.position.y = 0.08;
  group.add(pcb);

  // High-DPI silkscreen top decal plane (flush above PCB)
  const topFace = new THREE.Mesh(new THREE.PlaneGeometry(5.1, 4.14), pcbMatTop);
  topFace.rotation.x = -Math.PI / 2;
  topFace.position.y = 0.165;
  group.add(topFace);

  // 4 Top LEGO / M3 Mounting Holes (ENIG gold rings)
  for (const [hx, r] of [[-2.4, 0.24], [-1.6, 0.16], [1.6, 0.16], [2.4, 0.24]]) {
    const holeRing = new THREE.Mesh(new THREE.TorusGeometry(r, 0.04, 10, 24), mats.enigGold);
    holeRing.rotation.x = Math.PI / 2;
    holeRing.position.set(hx, 0.17, -1.65);
    group.add(holeRing);
  }

  // 5x5 SMD LED Matrix with recessed housings & glowing emitter domes
  for (let r = 0; r < 5; r++) {
    const row: THREE.Mesh[] = [];
    for (let c = 0; c < 5; c++) {
      const led = new THREE.Mesh(
        new RoundedBoxGeometry(0.24, 0.09, 0.24, 2, 0.04),
        new THREE.MeshStandardMaterial({
          color: 0x331118,
          emissive: 0x000000,
          emissiveIntensity: 0,
          roughness: 0.2,
        })
      );
      led.position.set(-0.96 + c * 0.48, 0.2, -0.78 + r * 0.42);
      group.add(led);
      row.push(led);
    }
    ledMeshes.push(row);
  }

  // Tactile Push Buttons A & B (Clickable 3D Triggers!)
  for (const b of [
    { x: -1.86, trigger: "button_a" as MicrobitTrigger },
    { x: 1.86, trigger: "button_b" as MicrobitTrigger },
  ]) {
    const base = new THREE.Mesh(new RoundedBoxGeometry(0.62, 0.18, 0.62, 2, 0.05), mats.brushedSteel);
    base.position.set(b.x, 0.25, 0.08);
    base.userData = { virtualTrigger: b.trigger };
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.19, 0.21, 0.22, 24), mats.darkIcPlastic);
    cap.position.set(b.x, 0.41, 0.08);
    cap.userData = { virtualTrigger: b.trigger };
    group.add(base, cap);
    interactiveMeshes.push(base, cap);
  }

  // Gold Capacitive Touch Logo (Clickable!)
  const logo = new THREE.Mesh(new RoundedBoxGeometry(1.12, 0.07, 0.52, 3, 0.03), mats.enigGold);
  logo.position.set(0, 0.2, -1.5);
  logo.userData = { virtualTrigger: "logo_touch" as MicrobitTrigger };
  group.add(logo);
  interactiveMeshes.push(logo);

  // Micro-USB brushed steel shell & white JST battery connector (top edge)
  const usb = new THREE.Mesh(new RoundedBoxGeometry(0.76, 0.28, 0.52, 2, 0.04), mats.brushedSteel);
  usb.position.set(0, 0.3, -1.92);
  const jst = new THREE.Mesh(new RoundedBoxGeometry(0.72, 0.46, 0.58, 2, 0.05), mats.whiteJst);
  jst.position.set(1.52, 0.39, -1.78);
  group.add(usb, jst);

  enableShadows(group);
  return { group, ledMeshes, interactiveMeshes };
}

/**
 * Builds a photorealistic 1:1 mm (1 unit = 10 mm) Hiwonder or prototyping accessory
 * lying flat on the engineering workbench with chamfered edges, silkscreen, and connectors.
 */
export function buildPbrAccessory(
  spec: MicrobitAccessorySpec,
  neopixelHex: string
): {
  group: THREE.Group;
  servoHorn?: THREE.Group;
  neopixelMats?: THREE.MeshStandardMaterial[];
  clickableTrigger?: THREE.Object3D;
} {
  const g = new THREE.Group();
  const mats = createStudioMaterials();
  const dims = spec.dimensions_mm || [32, 20, 10];
  const w = dims[0] / 10;
  const l = dims[1] / 10;
  const h = (dims[2] || 10) / 10;

  if (spec.id === "hiwonder_ultrasonic_v56") {
    // 45 x 20 x 15 mm Glowing Ultrasonic v5.6
    const tex = createModulePcbTexture("HIWONDER ULTRASONIC", "I2C 0x77 · RGB v5.6", "#063b2a", "#10b981");
    const pcb = new THREE.Mesh(
      new RoundedBoxGeometry(w, 0.18, l, 3, 0.05),
      new THREE.MeshPhysicalMaterial({ map: tex, roughness: 0.25, clearcoat: 0.85 })
    );
    pcb.position.y = 0.09;
    g.add(pcb);

    // Twin brushed-aluminum ultrasonic transducers + glowing RGB diffuser rings
    for (const tx of [-1.28, 1.28]) {
      const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.76, 0.78, 1.15, 32), mats.brushedSteel);
      barrel.position.set(tx, 0.74, 0);
      const meshInner = new THREE.Mesh(
        new THREE.CylinderGeometry(0.62, 0.62, 0.05, 24),
        new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.9 })
      );
      meshInner.position.set(tx, 1.31, 0);
      const rgbRing = new THREE.Mesh(
        new THREE.TorusGeometry(0.76, 0.075, 14, 32),
        new THREE.MeshStandardMaterial({
          color: 0x10b981,
          emissive: 0x10b981,
          emissiveIntensity: 1.5,
          roughness: 0.2,
        })
      );
      rgbRing.rotation.x = Math.PI / 2;
      rgbRing.position.set(tx, 1.22, 0);
      g.add(barrel, meshInner, rgbRing);
    }

    // 4-pin white PH2.0 JST connector
    const ph2 = new THREE.Mesh(new RoundedBoxGeometry(0.95, 0.42, 0.5, 2, 0.04), mats.whiteJst);
    ph2.position.set(0, 0.36, -l * 0.34);
    g.add(ph2);

    enableShadows(g);
    return { group: g };
  }

  if (spec.id === "hiwonder_temp_hum_v11") {
    // 48 x 24 x 10.5 mm Temp & Humidity v1.1 (AHT10)
    const tex = createModulePcbTexture("TEMP & HUMIDITY v1.1", "AHT10 · I2C 0x38", "#0c2240", "#0ea5e9");
    const pcb = new THREE.Mesh(
      new RoundedBoxGeometry(w, 0.18, l, 3, 0.06),
      new THREE.MeshPhysicalMaterial({ map: tex, roughness: 0.25, clearcoat: 0.85 })
    );
    pcb.position.y = 0.09;
    const sensorHousing = new THREE.Mesh(new RoundedBoxGeometry(1.45, 0.65, 1.2, 3, 0.08), mats.whiteJst);
    sensorHousing.position.set(-0.35, 0.5, 0);
    // Ventilation slats on AHT10 sensor
    for (let i = -2; i <= 2; i++) {
      const slat = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.04, 0.09), mats.darkIcPlastic);
      slat.position.set(-0.35, 0.84, i * 0.2);
      g.add(slat);
    }
    const ph2 = new THREE.Mesh(new RoundedBoxGeometry(0.95, 0.44, 0.52, 2, 0.04), mats.whiteJst);
    ph2.position.set(1.45, 0.38, 0);
    g.add(pcb, sensorHousing, ph2);

    // LEGO mounting rings
    for (const hx of [-1.85, 1.85]) {
      const ring = new THREE.Mesh(new THREE.TorusGeometry(0.24, 0.04, 10, 20), mats.enigGold);
      ring.rotation.x = Math.PI / 2;
      ring.position.set(hx, 0.19, 0);
      g.add(ring);
    }
    enableShadows(g);
    return { group: g };
  }

  if (spec.id === "hiwonder_touch_sensor") {
    // 50 x 20 x 9 mm Touch Sensor (TTP223)
    const tex = createModulePcbTexture("HIWONDER TOUCH", "TTP223 CAPACITIVE", "#1e1b10", "#f59e0b");
    const pcb = new THREE.Mesh(
      new RoundedBoxGeometry(w, 0.18, l, 3, 0.06),
      new THREE.MeshPhysicalMaterial({ map: tex, roughness: 0.25, clearcoat: 0.85 })
    );
    pcb.position.y = 0.09;
    const pad = new THREE.Mesh(new THREE.CylinderGeometry(0.72, 0.72, 0.08, 32), mats.enigGold);
    pad.position.set(-0.4, 0.22, 0);
    pad.userData = { virtualTrigger: "touch_pad" as MicrobitTrigger };
    const statusLed = new THREE.Mesh(
      new THREE.SphereGeometry(0.11, 14, 14),
      new THREE.MeshStandardMaterial({ color: 0x22c55e, emissive: 0x22c55e, emissiveIntensity: 1.4 })
    );
    statusLed.position.set(0.95, 0.24, -0.45);
    const ph2 = new THREE.Mesh(new RoundedBoxGeometry(0.85, 0.42, 0.5, 2, 0.04), mats.whiteJst);
    ph2.position.set(1.65, 0.36, 0);
    g.add(pcb, pad, statusLed, ph2);
    enableShadows(g);
    return { group: g, clickableTrigger: pad };
  }

  if (spec.id === "hiwonder_led_matrix_8x16") {
    // 64 x 32 x 11 mm 8x16 LED Matrix (TM1640)
    const pcb = new THREE.Mesh(
      new RoundedBoxGeometry(w, 0.18, l, 3, 0.06),
      new THREE.MeshPhysicalMaterial({ color: 0x0f172a, roughness: 0.25, clearcoat: 0.85 })
    );
    pcb.position.y = 0.09;
    g.add(pcb);

    // Dual smoked-acrylic 8x8 dot matrix blocks
    const blockMat = new THREE.MeshPhysicalMaterial({ color: 0x1e293b, roughness: 0.18, clearcoat: 0.9 });
    const ledLitMat = new THREE.MeshStandardMaterial({
      color: 0xff3b4d,
      emissive: 0xef4444,
      emissiveIntensity: 1.35,
      roughness: 0.2,
    });
    const ledDimMat = new THREE.MeshStandardMaterial({ color: 0x451a1f, roughness: 0.5 });

    for (const bx of [-1.45, 1.45]) {
      const block = new THREE.Mesh(new RoundedBoxGeometry(2.65, 0.55, 2.65, 2, 0.05), blockMat);
      block.position.set(bx, 0.45, 0);
      g.add(block);
      for (let r = 0; r < 6; r++) {
        for (let c = 0; c < 6; c++) {
          const lit = (r === 1 && (c === 1 || c === 4)) || (r === 4 && c >= 1 && c <= 4);
          const dot = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.05, 12), lit ? ledLitMat : ledDimMat);
          dot.position.set(bx - 1.0 + c * 0.4, 0.74, -1.0 + r * 0.4);
          g.add(dot);
        }
      }
    }
    enableShadows(g);
    return { group: g };
  }

  if (spec.id === "sg90_servo") {
    // 22.5 x 11.8 x 31 mm SG90 Micro Servo
    const bodyMat = new THREE.MeshPhysicalMaterial({
      color: 0x1d4ed8,
      roughness: 0.2,
      metalness: 0.05,
      clearcoat: 0.9,
      transmission: 0.18,
    });
    const body = new THREE.Mesh(new RoundedBoxGeometry(2.25, 2.25, 1.18, 3, 0.08), bodyMat);
    body.position.y = 1.12;
    const ears = new THREE.Mesh(new RoundedBoxGeometry(3.2, 0.22, 1.18, 2, 0.04), bodyMat);
    ears.position.y = 1.68;
    const gearCap = new THREE.Mesh(new THREE.CylinderGeometry(0.54, 0.54, 0.45, 24), bodyMat);
    gearCap.position.set(-0.5, 2.42, 0);

    const hornPivot = new THREE.Group();
    hornPivot.position.set(-0.5, 2.7, 0);
    const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.2, 20), mats.whiteJst);
    const arm = new THREE.Mesh(new RoundedBoxGeometry(1.55, 0.14, 0.34, 2, 0.05), mats.whiteJst);
    arm.position.set(0.62, 0.03, 0);
    hornPivot.add(hub, arm);
    g.add(body, ears, gearCap, hornPivot);
    enableShadows(g);
    return { group: g, servoHorn: hornPivot };
  }

  if (spec.id === "neopixel_8") {
    const pcb = new THREE.Mesh(
      new RoundedBoxGeometry(5.2, 0.16, 1.0, 2, 0.04),
      new THREE.MeshPhysicalMaterial({ color: 0x0f172a, roughness: 0.25, clearcoat: 0.85 })
    );
    pcb.position.y = 0.08;
    g.add(pcb);
    const npMats: THREE.MeshStandardMaterial[] = [];
    const col = new THREE.Color(neopixelHex || "#22d3ee");
    for (let i = 0; i < 8; i++) {
      const m = new THREE.MeshStandardMaterial({
        color: col,
        emissive: col,
        emissiveIntensity: 1.45,
        roughness: 0.18,
      });
      npMats.push(m);
      const housing = new THREE.Mesh(new RoundedBoxGeometry(0.48, 0.16, 0.48, 2, 0.04), mats.whiteJst);
      housing.position.set(-2.1 + i * 0.6, 0.22, 0);
      const emitter = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.05, 16), m);
      emitter.position.set(-2.1 + i * 0.6, 0.31, 0);
      g.add(housing, emitter);
    }
    enableShadows(g);
    return { group: g, neopixelMats: npMats };
  }

  if (spec.id === "oled_ssd1306") {
    const pcb = new THREE.Mesh(
      new RoundedBoxGeometry(2.7, 0.16, 2.78, 3, 0.05),
      new THREE.MeshPhysicalMaterial({ color: 0x0b2545, roughness: 0.24, clearcoat: 0.85 })
    );
    pcb.position.y = 0.08;
    const glass = new THREE.Mesh(
      new RoundedBoxGeometry(2.45, 0.14, 1.72, 2, 0.03),
      new THREE.MeshPhysicalMaterial({
        color: 0x020617,
        emissive: 0x0284c7,
        emissiveIntensity: 0.35,
        roughness: 0.06,
        clearcoat: 1.0,
      })
    );
    glass.position.set(0, 0.23, 0.15);
    g.add(pcb, glass);
    enableShadows(g);
    return { group: g };
  }

  // Realistic domain-specific procedural shapes driven by shape_hint
  const shapeHint = spec.shape_hint || spec.svg_icon_kind || "";
  if (shapeHint === "round_display") {
    const r = Math.max(1.4, Math.min(w, l) * 0.48);
    const bezel = new THREE.Mesh(
      new THREE.CylinderGeometry(r, r * 0.98, Math.max(0.45, h * 0.65), 36),
      mats.darkIcPlastic
    );
    bezel.position.y = Math.max(0.45, h * 0.65) * 0.5;
    const screen = new THREE.Mesh(
      new THREE.CylinderGeometry(r * 0.82, r * 0.82, 0.08, 36),
      new THREE.MeshPhysicalMaterial({
        color: 0x020617,
        emissive: 0x0284c7,
        emissiveIntensity: 0.42,
        roughness: 0.05,
        clearcoat: 1.0,
      })
    );
    screen.position.y = Math.max(0.45, h * 0.65) + 0.02;
    const jst = new THREE.Mesh(new RoundedBoxGeometry(0.65, 0.25, 0.42, 2, 0.03), mats.whiteJst);
    jst.position.set(r * 0.52, 0.22, -r * 0.52);
    g.add(bezel, screen, jst);
    enableShadows(g);
    return { group: g };
  }

  if (shapeHint === "speaker_round") {
    const r = Math.max(0.8, Math.min(w, l) * 0.48);
    const bodyH = Math.max(0.35, h * 0.72);
    const housing = new THREE.Mesh(
      new THREE.CylinderGeometry(r, r * 0.96, bodyH, 32),
      mats.darkIcPlastic
    );
    housing.position.y = bodyH * 0.5;
    const cone = new THREE.Mesh(
      new THREE.CylinderGeometry(r * 0.76, r * 0.35, 0.12, 28),
      new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.72, metalness: 0.05 })
    );
    cone.position.y = bodyH + 0.02;
    const dome = new THREE.Mesh(
      new THREE.SphereGeometry(r * 0.26, 20, 14, 0, Math.PI * 2, 0, Math.PI * 0.5),
      new THREE.MeshPhysicalMaterial({ color: 0xb45309, metalness: 0.65, roughness: 0.28 })
    );
    dome.position.y = bodyH + 0.06;
    const surround = new THREE.Mesh(
      new THREE.TorusGeometry(r * 0.84, Math.max(0.04, r * 0.06), 12, 32),
      mats.brushedSteel
    );
    surround.rotation.x = Math.PI / 2;
    surround.position.y = bodyH + 0.05;
    g.add(housing, cone, dome, surround);
    enableShadows(g);
    return { group: g };
  }

  if (shapeHint === "lipo_pouch") {
    const foil = new THREE.Mesh(
      new RoundedBoxGeometry(w, Math.max(0.35, h), l, 3, 0.12),
      new THREE.MeshPhysicalMaterial({ color: 0xcbd5e1, metalness: 0.78, roughness: 0.24, clearcoat: 0.4 })
    );
    foil.position.y = Math.max(0.35, h) * 0.5;
    const kapton = new THREE.Mesh(
      new RoundedBoxGeometry(w * 0.92, Math.max(0.36, h) + 0.04, l * 0.18, 2, 0.04),
      new THREE.MeshPhysicalMaterial({ color: 0xd97706, roughness: 0.2, transmission: 0.25, clearcoat: 0.9 })
    );
    kapton.position.set(0, Math.max(0.35, h) * 0.52, -l * 0.36);
    const jst = new THREE.Mesh(new RoundedBoxGeometry(0.58, 0.32, 0.45, 2, 0.04), mats.whiteJst);
    jst.position.set(0, Math.max(0.35, h) * 0.55, -l * 0.5 - 0.15);
    g.add(foil, kapton, jst);
    enableShadows(g);
    return { group: g };
  }

  if (shapeHint === "coin_cell_holder") {
    const tray = new THREE.Mesh(
      new RoundedBoxGeometry(w, Math.max(0.35, h * 0.78), l, 3, 0.1),
      mats.darkIcPlastic
    );
    tray.position.y = Math.max(0.35, h * 0.78) * 0.5;
    g.add(tray);
    const cellR = Math.min(w * 0.22, l * 0.42);
    for (const dx of [-w * 0.24, w * 0.24]) {
      const coin = new THREE.Mesh(
        new THREE.CylinderGeometry(cellR, cellR, 0.28, 28),
        new THREE.MeshPhysicalMaterial({ color: 0xe2e8f0, metalness: 0.9, roughness: 0.14 })
      );
      coin.position.set(dx, Math.max(0.35, h * 0.78) * 0.75, 0);
      const clip = new THREE.Mesh(
        new RoundedBoxGeometry(cellR * 1.4, 0.08, 0.35, 1, 0.02),
        mats.brushedSteel
      );
      clip.position.set(dx, Math.max(0.35, h * 0.78) + 0.08, 0);
      g.add(coin, clip);
    }
    enableShadows(g);
    return { group: g };
  }

  if (shapeHint === "aa_battery_holder") {
    const sled = new THREE.Mesh(
      new RoundedBoxGeometry(w, Math.max(0.8, h * 0.7), l, 2, 0.08),
      mats.darkIcPlastic
    );
    sled.position.y = Math.max(0.8, h * 0.7) * 0.5;
    g.add(sled);
    const cellMat = new THREE.MeshPhysicalMaterial({ color: 0x1e293b, metalness: 0.35, roughness: 0.25 });
    const copperCap = new THREE.MeshPhysicalMaterial({ color: 0xd97706, metalness: 0.85, roughness: 0.18 });
    for (const dz of [-l * 0.22, l * 0.22]) {
      const cell = new THREE.Mesh(new THREE.CylinderGeometry(0.65, 0.65, w * 0.86, 20), cellMat);
      cell.rotation.z = Math.PI / 2;
      cell.position.set(0, Math.max(0.8, h * 0.75), dz);
      const band = new THREE.Mesh(new THREE.CylinderGeometry(0.66, 0.66, w * 0.22, 20), copperCap);
      band.rotation.z = Math.PI / 2;
      band.position.set(w * 0.32, Math.max(0.8, h * 0.75), dz);
      g.add(cell, band);
    }
    enableShadows(g);
    return { group: g };
  }

  if (shapeHint === "fsr_strip") {
    const strip = new THREE.Mesh(
      new RoundedBoxGeometry(w, Math.max(0.14, h * 0.4), l, 2, 0.04),
      new THREE.MeshPhysicalMaterial({ color: 0x334155, roughness: 0.35, clearcoat: 0.7 })
    );
    strip.position.y = 0.08;
    const senseZone = new THREE.Mesh(
      new RoundedBoxGeometry(w * 0.72, 0.04, l * 0.68, 1, 0.02),
      new THREE.MeshStandardMaterial({ color: 0xd97706, metalness: 0.5, roughness: 0.3 })
    );
    senseZone.position.y = 0.17;
    const tab1 = new THREE.Mesh(new RoundedBoxGeometry(0.28, 0.06, 0.2, 1, 0.01), mats.enigGold);
    tab1.position.set(-w * 0.44, 0.17, -l * 0.2);
    const tab2 = tab1.clone();
    tab2.position.set(-w * 0.44, 0.17, l * 0.2);
    g.add(strip, senseZone, tab1, tab2);
    enableShadows(g);
    return { group: g };
  }

  if (shapeHint === "cable_loop") {
    const ferrule = new THREE.Mesh(new RoundedBoxGeometry(0.5, 0.35, 0.42, 2, 0.05), mats.brushedSteel);
    ferrule.position.y = 0.18;
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(Math.max(0.35, Math.min(w, l) * 0.36), 0.07, 12, 28),
      mats.brushedSteel
    );
    ring.rotation.x = Math.PI / 2;
    ring.position.set(0.25, 0.22, 0);
    g.add(ferrule, ring);
    enableShadows(g);
    return { group: g };
  }

  if (shapeHint === "pushbutton") {
    const base = new THREE.Mesh(new RoundedBoxGeometry(w * 0.85, h * 0.45, l * 0.85, 2, 0.06), mats.brushedSteel);
    base.position.y = h * 0.22;
    const cap = new THREE.Mesh(
      new THREE.CylinderGeometry(Math.min(w, l) * 0.28, Math.min(w, l) * 0.32, h * 0.55, 24),
      new THREE.MeshPhysicalMaterial({ color: 0xe05a10, roughness: 0.25, clearcoat: 0.6 })
    );
    cap.position.y = h * 0.65;
    g.add(base, cap);
    enableShadows(g);
    return { group: g };
  }

  // Generic photorealistic breakout module with silkscreen & PH2.0 connector
  const tex = createModulePcbTexture(spec.name.toUpperCase(), spec.protocol || "MODULE", "#101b2e", spec.color_hex || "#38bdf8");
  const pcb = new THREE.Mesh(
    new RoundedBoxGeometry(Math.max(1.5, w), 0.18, Math.max(1.2, l), 3, 0.06),
    new THREE.MeshPhysicalMaterial({ map: tex, roughness: 0.25, clearcoat: 0.85 })
  );
  pcb.position.y = 0.09;
  const ic = new THREE.Mesh(new RoundedBoxGeometry(0.75, 0.24, 0.75, 2, 0.04), mats.darkIcPlastic);
  ic.position.y = 0.3;
  const ph2 = new THREE.Mesh(new RoundedBoxGeometry(0.75, 0.38, 0.45, 2, 0.04), mats.whiteJst);
  ph2.position.set(Math.max(0.4, w * 0.28), 0.34, 0);
  g.add(pcb, ic, ph2);
  enableShadows(g);
  return { group: g };
}
