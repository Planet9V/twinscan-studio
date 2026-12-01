import { API_URL } from "./api";

export interface MicrobitPinSpec {
  id: string;
  label: string;
  pad_type: "ring" | "edge" | string;
  x_mm: number;
  capabilities: string[];
  voltage: string;
  max_ma: number;
  notes: string;
}

export interface MicrobitAccessoryWire {
  from: string;
  to_role: "signal" | "secondary" | "3V" | "GND" | string;
  color: string;
}

export type BoardId =
  | "xiao_esp32s3"
  | "xiao_esp32s3_sense"
  | "xiao_mg24_sense"
  | "xiao_nrf52840"
  | "esp32_cam_ov2640"
  | "microbit_v2"
  | "rpi5_16gb"
  | "rpi4_8gb"
  | "puppypi_pro"
  | "rpi_zero2w"
  | "universal_pi";

export interface BoardProfile {
  id: BoardId;
  name: string;
  short_name?: string;
  category?: string;
  deploy_mode?: "usb_arduino" | "usb_micropython" | "ssh_python" | "ssh_ros2" | string;
  usb_ids?: Record<string, string> | string;
  mcu: string;
  logic_v: number;
  has_5v_rail: boolean;
  language: string;
  pins: MicrobitPinSpec[];
  sensors: string[];
  wireless: string[];
  dimensions_mm?: [number, number, number];
  pcb_thickness_mm?: number;
  mass_g?: number;
  mounting_holes_mm?: number[][];
  svg_icon_kind?: string;
  in_stock?: boolean;
  on_hand_qty?: number;
  order_status?: string;
}

export interface MicrobitAccessorySpec {
  id: string;
  name: string;
  vendor?: string;
  category: string;
  color_hex: string;
  ic?: string;
  protocol?: string;
  i2c_address?: string | null;
  voltage_min_v?: number;
  voltage_max_v?: number;
  requires_5v?: boolean;
  allowed_signal_pins: string[];
  default_pin: string;
  secondary_pin: string | null;
  default_pins_by_board?: Record<string, { pin: string; secondary_pin?: string | null }>;
  needs_power: boolean;
  power_note: string;
  how_it_works?: string;
  wires: MicrobitAccessoryWire[];
  summary: string;
  dimensions_mm?: [number, number, number];
  mass_g?: number;
  mounting_holes_mm?: number[][];
  cutout_profile?: { face: string; w_mm: number; h_mm: number } | null;
  svg_icon_kind?: string;
  shape_hint?: string;
  enclosure_hints?: string[];
  vendor_url?: string;
  notes?: string;
  unit_cost_usd?: number;
  current_ma?: number;
  custom?: boolean;
  in_stock?: boolean;
  on_hand_qty?: number;
  order_status?: string;
}

export interface MicrobitAttachment {
  id: string;
  accessory_id: string;
  label: string;
  pin: string;
  secondary_pin?: string | null;
  position_mm?: [number, number, number];
  rotation_deg?: [number, number, number];
}

export type EnclosureStyle =
  | "box_with_lid"
  | "open_tray_cradle"
  | "snap_fit_case"
  | "desk_stand"
  | "mounting_plate_bracket";

export interface EnclosureConfig {
  enabled: boolean;
  style: EnclosureStyle;
  width_mm: number;
  length_mm: number;
  height_mm: number;
  wall_mm: number;
  clearance_mm: number;
  corner_radius_mm: number;
  floor_mm: number;
  standoff_height_mm: number;
  include_lid: boolean;
  lid_explode_mm: number;
  include_standoffs: boolean;
  include_vent_slots: boolean;
  include_cutouts: boolean;
  color_hex: string;
  center_mm?: [number, number, number];
  standoffs_mm?: Array<{ x_mm: number; y_mm: number; hole_d_mm?: number; source?: string }>;
  cutouts?: Array<{ label: string; face: string; x_mm: number; y_mm: number; w_mm: number; h_mm: number }>;
}

export type CustomShapeKind =
  | "box"
  | "cylinder"
  | "rounded_box"
  | "bracket_l"
  | "standoff_post"
  | "cutout_hole"
  | "photo_relief";

export interface Custom3DShape {
  id: string;
  name: string;
  kind: CustomShapeKind;
  size_mm: [number, number, number];
  position_mm: [number, number, number];
  rotation_deg: [number, number, number];
  color_hex: string;
  heightmap_b64?: string | null;
}

export interface LayoutEnvelope {
  min_mm: [number, number, number];
  max_mm: [number, number, number];
  center_mm: [number, number, number];
  size_mm: [number, number, number];
  standoffs_mm: Array<{ x_mm: number; y_mm: number; hole_d_mm?: number; source?: string }>;
  cutouts: Array<{ label: string; face: string; x_mm: number; y_mm: number; w_mm: number; h_mm: number }>;
}

export interface StlExportStats {
  triangle_count: number;
  vertex_count: number;
  volume_cm3: number;
  estimated_filament_g: number;
  estimated_print_min: number;
  bounding_box_mm: [number, number, number];
  is_watertight: boolean;
  units: string;
}

export interface ConnectionValidationResult {
  ok?: boolean;
  decision: "permit" | "warn" | "deny";
  allowed: boolean;
  title: string;
  reasons: string[];
  suggested_pins: string[];
  auto_secondary_pin?: string | null;
}

export type CadBooleanOp = "join" | "cut" | "intersect";
export type CadFeatureKind =
  | "shell_enclosure"
  | "box"
  | "rounded_box"
  | "cylinder"
  | "cone"
  | "sphere"
  | "torus"
  | "l_bracket"
  | "vent_grille_array"
  | "heat_set_boss"
  | "imported_mesh"
  | "photo_relief";

export interface CadFeature {
  id: string;
  name: string;
  kind: CadFeatureKind;
  operation: CadBooleanOp;
  enabled: boolean;
  size_mm: [number, number, number];
  position_mm: [number, number, number];
  rotation_deg: [number, number, number];
  wall_mm?: number;
  corner_radius_mm?: number;
  insert_size?: string;
  slot_count?: number;
  mesh_file_id?: string | null;
  mesh_filename?: string | null;
  scale?: number;
  heightmap_b64?: string | null;
  linked_attachment_id?: string | null;
}

export interface CadDocument {
  material_id: string;
  printer_id: string;
  nozzle_mm: number;
  infill_pct: number;
  apply_shrinkage: boolean;
  split_lid_enabled?: boolean;
  split_z_mm?: number;
  lid_explode_mm?: number;
  features: CadFeature[];
}

export interface PrintMaterialSpec {
  id: string;
  name: string;
  process: string;
  density_g_cm3: number;
  shrinkage_pct: number;
  hdt_c: number;
  min_wall_mm: number;
  max_overhang_deg: number;
  snap_tolerance_mm: number;
  nozzle_temp_c: number;
  bed_temp_c: number;
  cost_usd_per_kg: number;
  color_hex: string;
  roughness: number;
  metalness: number;
  clearcoat: number;
  transmission: number;
  notes: string;
}

export interface PrinterProfileSpec {
  id: string;
  name: string;
  bed_mm: [number, number, number];
  enclosed: boolean;
  toolheads?: number;
  firmware?: string;
}

export interface CadDfmReport {
  status: "pass" | "warn" | "fail";
  material?: PrintMaterialSpec;
  printer?: PrinterProfileSpec;
  is_watertight: boolean;
  triangle_count: number;
  vertex_count: number;
  bounding_box_mm: [number, number, number];
  volume_cm3: number;
  mass_g: number;
  estimated_cost_usd: number;
  estimated_print_min: number;
  overhang_pct: number;
  needs_supports: boolean;
  shrinkage_scale: number;
  feature_count?: number;
  feature_errors?: string[];
  errors: string[];
  warnings: string[];
}

export interface MicrobitWiringStep {
  step: string;
  accessory: string;
  from_pin: string;
  to_pin: string;
  color: string;
  instruction: string;
}

export interface MicrobitWiringValidation {
  ok: boolean;
  conflicts: string[];
  warnings: string[];
  used_pins: string[];
  wiring_steps: MicrobitWiringStep[];
}

export type MicrobitTrigger =
  | "lift"
  | "tilt_left"
  | "tilt_right"
  | "shake"
  | "button_a"
  | "button_b"
  | "logo_touch"
  | "pir_motion"
  | "touch_pad"
  | "ultrasonic_near"
  | "temp_high";

export interface MicrobitSimRule {
  trigger: MicrobitTrigger;
  led_icon: string;
  speak_text: string;
  sound_effect: string;
  servo_angle: number | null;
  neopixel_hex: string | null;
}

export interface MicrobitChatMessage {
  role: "user" | "assistant";
  text: string;
}

export interface DesignPartSpec {
  key: string;
  name: string;
  component_role?: string;
  spec: string;
  category: string;
  ic?: string;
  protocol: string;
  i2c_address?: string | null;
  dimensions_mm: [number, number, number];
  voltage_v: number;
  current_ma: number;
  battery_mah?: number | null;
  unit_cost_usd: number;
  qty: number;
  vendor?: string;
  vendor_url?: string | null;
  shape_hint?: string;
  enclosure_hints?: string[];
  default_pin?: string;
  secondary_pin?: string | null;
  color_hex?: string;
  summary?: string;
}

export interface DesignUnitSpec {
  unit_label: string;
  name: string;
  role: string;
  board_id: BoardId;
  board_alternatives?: string[];
  shape_style?: string;
  est_prototype_cost_usd: number;
  parts: DesignPartSpec[];
  misc_notes?: string[];
  enclosure_features?: string[];
}

export interface DesignEconomicsRow {
  sku: string;
  target_retail: string;
  est_cogs: string;
  gross_margin: string;
  strategic_role: string;
}

export interface DesignBlueprint {
  family_name: string;
  source_filename: string;
  units: DesignUnitSpec[];
  economics: DesignEconomicsRow[];
  inter_device_link?: string;
  warnings?: string[];
}

export interface ProductFamilyMeta {
  family_id: string;
  family_name: string;
  unit_label: string;
  unit_index: number;
  total_units: number;
  unit_role?: string;
  est_prototype_cost_usd?: number;
  inter_device_link?: string;
  misc_notes?: string[];
  economics?: DesignEconomicsRow[];
  source_filename?: string;
  sibling_project_ids?: string[];
}

export interface MicrobitProject {
  id: string;
  name: string;
  board_id?: BoardId;
  description: string;
  attachments: MicrobitAttachment[];
  sim_rules?: MicrobitSimRule[];
  enclosure_config?: EnclosureConfig;
  custom_shapes?: Custom3DShape[];
  cad_document?: CadDocument;
  envelope?: LayoutEnvelope;
  product_family?: ProductFamilyMeta | null;
  chat_history?: MicrobitChatMessage[];
  code: string;
  wiring: MicrobitWiringValidation;
  created_at: number;
  updated_at: number;
}

export interface MicrobitCatalog {
  ok: boolean;
  board: BoardProfile;
  boards?: Record<BoardId, BoardProfile>;
  pins: MicrobitPinSpec[];
  accessories: MicrobitAccessorySpec[];
  templates: Array<{ id: string; name: string; code: string }>;
}

export interface MicrobitHardwareStatus {
  ok: boolean;
  board_id?: BoardId | string;
  deploy_mode?: string;
  connected: boolean;
  usb_detected?: boolean;
  serial_port?: string | null;
  flash_drive?: boolean;
  host_ip?: string;
  host_name?: string;
  usb_ids?: string | null;
  webserial_supported?: boolean;
  bridge_cmd?: string;
  live?: Record<string, unknown> | null;
  error?: string;
}

export interface MicrobitLiveSensors {
  ax: number;
  ay: number;
  az: number;
  temp_c: number;
  light: number;
  sound: number;
  btn_a: boolean;
  btn_b: boolean;
  logo: boolean;
}

async function mbReq<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, init);
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      if (err?.detail) msg = String(err.detail);
    } catch {
      // keep status
    }
    throw new Error(msg);
  }
  return (await res.json()) as T;
}

export async function getMicrobitCatalog(): Promise<MicrobitCatalog> {
  return mbReq<MicrobitCatalog>("/api/microbit/catalog");
}

export async function listMicrobitProjects(): Promise<{ projects: MicrobitProject[] }> {
  return mbReq("/api/microbit/projects");
}

export async function createMicrobitProject(payload: {
  name: string;
  description?: string;
  board_id?: BoardId;
}): Promise<{ project: MicrobitProject }> {
  return mbReq("/api/microbit/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function updateMicrobitProject(
  projectId: string,
  payload: Partial<{
    name: string;
    board_id: BoardId;
    description: string;
    attachments: MicrobitAttachment[];
    enclosure_config: EnclosureConfig;
    custom_shapes: Custom3DShape[];
    cad_document: CadDocument;
    code: string;
  }>
): Promise<{ project: MicrobitProject }> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function autoFitProjectEnclosure(
  projectId: string
): Promise<{ ok: boolean; enclosure_config: EnclosureConfig; project: MicrobitProject }> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}/enclosure/auto-fit`, {
    method: "POST",
  });
}

export async function exportProjectEnclosureStl(
  projectId: string
): Promise<{ blob: Blob; filename: string; stats: StlExportStats | null }> {
  const res = await fetch(
    `${API_URL}/api/microbit/projects/${encodeURIComponent(projectId)}/enclosure/export.stl`,
    { method: "POST" }
  );
  if (!res.ok) {
    throw new Error(`STL export failed (HTTP ${res.status})`);
  }
  const blob = await res.blob();
  const disp = res.headers.get("Content-Disposition") || "";
  const match = disp.match(/filename="([^"]+)"/);
  const filename = match ? match[1] : `enclosure_${projectId}.stl`;
  let stats: StlExportStats | null = null;
  const rawStats = res.headers.get("X-STL-Stats");
  if (rawStats) {
    try {
      stats = JSON.parse(rawStats) as StlExportStats;
    } catch {
      stats = null;
    }
  }
  return { blob, filename, stats };
}

export async function createPhoto3DShape(
  projectId: string,
  payload: {
    name: string;
    image_b64: string;
    width_mm: number;
    length_mm: number;
    height_mm: number;
    invert?: boolean;
  }
): Promise<{ ok: boolean; shape: Custom3DShape; project: MicrobitProject }> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}/shapes/from-photo`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function validateInterfaceConnection(payload: {
  board_id: BoardId;
  accessory_id: string;
  target_pin: string;
  target_role?: string;
  attachment_id?: string | null;
  existing_attachments: MicrobitAttachment[];
}): Promise<ConnectionValidationResult> {
  return mbReq<ConnectionValidationResult>("/api/microbit/validate-connection", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function getCadMaterialsCatalog(): Promise<{
  ok: boolean;
  materials: PrintMaterialSpec[];
  printers: PrinterProfileSpec[];
}> {
  return mbReq("/api/microbit/cad/materials");
}

export async function generateProHardwareCase(
  projectId: string
): Promise<{ ok: boolean; dfm: CadDfmReport; project: MicrobitProject }> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}/cad/pro-case`, {
    method: "POST",
  });
}

export async function evaluateProjectCad(
  projectId: string
): Promise<{ ok: boolean; dfm: CadDfmReport }> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}/cad/evaluate`, {
    method: "POST",
  });
}

export async function importCadMeshFile(
  projectId: string,
  file: File,
  operation: CadBooleanOp = "join"
): Promise<{ ok: boolean; feature: CadFeature; project: MicrobitProject }> {
  const form = new FormData();
  form.append("file", file);
  form.append("operation", operation);
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}/cad/import-mesh`, {
    method: "POST",
    body: form,
  });
}

export function getCadPreviewGlbUrl(
  projectId: string,
  revision: number,
  opts?: { plate?: boolean; overhang?: boolean }
): string {
  const q = new URLSearchParams({ rev: String(revision) });
  if (opts?.plate) q.set("plate", "true");
  if (opts?.overhang) q.set("overhang", "true");
  return `${API_URL}/api/microbit/projects/${encodeURIComponent(projectId)}/cad/preview.glb?${q.toString()}`;
}

export async function addPhotoCadFeature(
  projectId: string,
  payload: {
    name: string;
    image_b64: string;
    operation: CadBooleanOp;
    width_mm: number;
    length_mm: number;
    height_mm: number;
    invert?: boolean;
  }
): Promise<{ ok: boolean; feature: CadFeature; project: MicrobitProject }> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}/cad/photo-feature`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function exportProjectCadFile(
  projectId: string,
  fmt: "3mf" | "stl" | "glb" | "step"
): Promise<{ blob: Blob; filename: string }> {
  const res = await fetch(
    `${API_URL}/api/microbit/projects/${encodeURIComponent(projectId)}/cad/export/${fmt}`,
    { method: "POST" }
  );
  if (!res.ok) throw new Error(`CAD ${fmt.toUpperCase()} export failed (HTTP ${res.status})`);
  const blob = await res.blob();
  const disp = res.headers.get("Content-Disposition") || "";
  const m = disp.match(/filename="([^"]+)"/);
  return { blob, filename: m ? m[1] : `cad_enclosure.${fmt}` };
}

export interface PowerBudgetSummary {
  status: "pass" | "warn" | "fail";
  rows: Array<{ component: string; rail: string; normal_ma: number; peak_ma: number; basis: string }>;
  ext_3v3_peak_ma: number;
  rail_3v3_limit_ma: number;
  ext_5v_peak_ma: number;
  rail_5v_limit_ma: number;
  total_normal_ma: number;
  total_peak_ma: number;
  recommended_psu_ma: number;
  warnings: string[];
  battery_pack_name?: string | null;
  battery_mah?: number;
  estimated_runtime_typical_hr?: number | null;
  estimated_runtime_peak_hr?: number | null;
}

export interface PrototypeSummary {
  ok?: boolean;
  readiness: {
    overall: "pass" | "warn" | "fail";
    gates: Array<{ id: string; label: string; status: "pass" | "warn" | "fail"; detail: string }>;
    impact_alerts: string[];
    stale_enclosure?: boolean;
  };
  power_budget: PowerBudgetSummary;
  bom: {
    items: Array<{
      item_id: string;
      category: string;
      name: string;
      spec: string;
      qty: number;
      mass_g: number;
      unit_cost_usd: number;
      total_cost_usd: number;
      basis: string;
    }>;
    item_count: number;
    total_cost_usd: number;
    total_mass_g: number;
  };
  wire_cut_list: Array<{
    wire_id: string;
    from: string;
    to: string;
    color: string;
    awg: string;
    length_mm: number;
    connector: string;
  }>;
  dfm: CadDfmReport | null;
  bringup_checklist: Array<{ id: string; phase: string; text: string }>;
}

export async function getPrototypeSummary(projectId: string): Promise<PrototypeSummary> {
  return mbReq<PrototypeSummary>(`/api/microbit/projects/${encodeURIComponent(projectId)}/prototype/summary`);
}

export async function exportPrototypePackZip(
  projectId: string
): Promise<{ blob: Blob; filename: string }> {
  const res = await fetch(
    `${API_URL}/api/microbit/projects/${encodeURIComponent(projectId)}/prototype/export.zip`,
    { method: "POST" }
  );
  if (!res.ok) throw new Error(`Prototype Pack ZIP export failed (HTTP ${res.status})`);
  const blob = await res.blob();
  const disp = res.headers.get("Content-Disposition") || "";
  const m = disp.match(/filename="([^"]+)"/);
  return { blob, filename: m ? m[1] : `prototype_pack_${projectId}.zip` };
}

/**
 * Returns the URL for downloading the 1:1 SVG mounting drill template for a project.
 */
export function getMountingTemplateSvgUrl(projectId: string): string {
  return `${API_URL}/api/microbit/projects/${encodeURIComponent(projectId)}/prototype/template.svg`;
}

export interface CarrierPcbLayout {
  ok: boolean;
  board: {
    name: string;
    board_id: string;
    width_mm: number;
    height_mm: number;
    thickness_mm: number;
    layers: number;
    finish: string;
  };
  nets: Array<{ id: number; name: string }>;
  mounting_holes: Array<{ id: string; x_mm: number; y_mm: number; drill_mm: number; pad_mm: number }>;
  footprints: Array<{
    ref: string;
    value: string;
    footprint: string;
    x_mm: number;
    y_mm: number;
    width_mm: number;
    height_mm: number;
    layer: string;
    pads: Array<{
      num: string;
      pin: string;
      net: string;
      net_id: number;
      x_mm: number;
      y_mm: number;
      drill_mm: number;
      size_mm: number;
      shape: string;
    }>;
  }>;
  traces: Array<{
    net: string;
    net_id: number;
    layer: "F.Cu" | "B.Cu" | string;
    width_mm: number;
    x1_mm: number;
    y1_mm: number;
    x2_mm: number;
    y2_mm: number;
  }>;
  vias: Array<{ net: string; net_id: number; x_mm: number; y_mm: number; size_mm: number; drill_mm: number }>;
  drc: {
    status: "PASS" | "WARN" | "FAIL" | string;
    rules: Array<{ rule: string; limit: number; measured: number; status: string }>;
    stats: { footprints: number; pads: number; traces: number; vias: number; unrouted: number };
  };
}

export async function fetchProjectPcbLayout(projectId: string): Promise<CarrierPcbLayout> {
  return mbReq<CarrierPcbLayout>(`/api/microbit/projects/${encodeURIComponent(projectId)}/pcb/layout`);
}

export function getProjectGerbersZipUrl(projectId: string): string {
  return `${API_URL}/api/microbit/projects/${encodeURIComponent(projectId)}/pcb/gerbers.zip`;
}

export function getProjectKicadPcbUrl(projectId: string): string {
  return `${API_URL}/api/microbit/projects/${encodeURIComponent(projectId)}/pcb/kicad`;
}

export async function deleteMicrobitProject(projectId: string): Promise<{ ok: boolean }> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}`, { method: "DELETE" });
}

export async function generateMicrobitCode(
  projectId: string
): Promise<{ ok: boolean; code: string; project: MicrobitProject }> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}/generate-code`, {
    method: "POST",
  });
}

export function getFirmwareBundleZipUrl(projectId: string): string {
  return `${API_URL}/api/microbit/projects/${encodeURIComponent(projectId)}/firmware/platformio.zip`;
}

export async function getMicrobitHardwareStatus(
  boardId?: BoardId,
  hostRobotId?: string
): Promise<MicrobitHardwareStatus> {
  const q = new URLSearchParams();
  if (boardId) q.set("board_id", boardId);
  if (hostRobotId) q.set("host_robot_id", hostRobotId);
  const qs = q.toString();
  return mbReq<MicrobitHardwareStatus>(`/api/microbit/hardware/status${qs ? `?${qs}` : ""}`);
}

export async function deployMicrobitCode(
  code: string,
  opts?: {
    board_id?: BoardId;
    project_id?: string;
    project_name?: string;
    host_robot_id?: string;
    lease_id?: string;
  }
): Promise<{
  ok: boolean;
  board_id?: string;
  deploy_mode?: string;
  host_name?: string;
  download_url?: string;
  webserial_baud?: number;
  bridge_cmd?: string;
  upload?: string;
  boot?: string;
}> {
  return mbReq("/api/microbit/hardware/deploy", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code, ...(opts || {}) }),
  });
}

export async function readMicrobitSensors(): Promise<{ ok: boolean; sensors: MicrobitLiveSensors }> {
  return mbReq("/api/microbit/hardware/sensors");
}

export async function runMicrobitSelfTest(): Promise<{ ok: boolean; sensors: MicrobitLiveSensors }> {
  return mbReq("/api/microbit/hardware/self-test", { method: "POST" });
}

export interface CopilotToolStep {
  tool: string;
  decision: "permit" | "warn" | "step_up" | "deny";
  risk_tier: "read" | "mutate_sim" | "privileged_hw";
  summary: string;
  duration_ms: number;
  ok?: boolean;
}

export interface PendingApprovalRequest {
  tool: string;
  risk_tier: "privileged_hw";
  scope: string;
  ttl_seconds: number;
  resource_id?: string | null;
  reason: string;
}

export interface VisualCriticFinding {
  id: string;
  severity: "fault" | "amber" | "sky";
  title: string;
  detail: string;
  fix_action: string;
  fix_label: string;
}

export interface VisualCriticReport {
  ok: boolean;
  score_10: number;
  summary: string;
  findings: VisualCriticFinding[];
  provider: string;
}

export interface ResearchCitation {
  title: string;
  url: string;
  snippet: string;
}

export interface ResearchedComponentSpec {
  name: string;
  category: string;
  dimensions_mm: [number, number, number];
  voltage_v: number;
  current_ma: number;
  unit_cost_usd: number;
  protocol: string;
  i2c_address?: string | null;
  recommended_pin?: string;
  color_hex?: string;
  summary: string;
}

export interface ResearchCodeExample {
  language: string;
  filename: string;
  code: string;
}

export interface HardwareResearchReport {
  ok: boolean;
  query: string;
  board_id: string;
  mode: string;
  provider: string;
  model_used: string;
  summary: string;
  schematic_notes: string[];
  code_example: ResearchCodeExample;
  discovered_components: ResearchedComponentSpec[];
  citations: ResearchCitation[];
}

export interface ResearchModelOption {
  id: string;
  label: string;
  provider: string;
  description: string;
}

export async function getResearchModels(): Promise<{
  ok: boolean;
  models: ResearchModelOption[];
  providers: {
    openrouter_configured: boolean;
    perplexity_direct_configured: boolean;
    public_web_enabled: boolean;
  };
}> {
  return mbReq("/api/microbit/research/models");
}

export async function runProjectWebResearch(
  projectId: string,
  payload: {
    query: string;
    mode?: string;
    research_model?: string;
    auto_add?: boolean;
  }
): Promise<{
  ok: boolean;
  report: HardwareResearchReport;
  placed?: {
    ok: boolean;
    component?: MicrobitAccessorySpec;
    attachment?: MicrobitAttachment | null;
    verdict?: ConnectionValidationResult;
  } | null;
  accessories: MicrobitAccessorySpec[];
  project: MicrobitProject;
}> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}/research`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function addResearchedComponentToCanvas(
  projectId: string,
  component: ResearchedComponentSpec,
  pin?: string
): Promise<{
  ok: boolean;
  component?: MicrobitAccessorySpec;
  attachment?: MicrobitAttachment | null;
  verdict?: ConnectionValidationResult;
  accessories: MicrobitAccessorySpec[];
  project: MicrobitProject;
}> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}/research/add-component`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ component, pin: pin || undefined }),
  });
}

export async function chatWithMicrobitCopilot(
  projectId: string,
  message: string,
  canvasContext?: {
    view_mode?: string;
    render_mode?: string;
    selected_attachment_id?: string | null;
  },
  leaseId?: string | null,
  researchModel?: string | null
): Promise<{
  ok: boolean;
  assistant_reply: string;
  provider?: string;
  client_action?: "export_stl" | "deploy" | "refresh_cad" | "download_pack" | "refresh_catalog" | null;
  tool_trace?: CopilotToolStep[];
  pending_approvals?: PendingApprovalRequest[];
  research_report?: HardwareResearchReport | null;
  design_blueprint?: DesignBlueprint | null;
  accessories?: MicrobitAccessorySpec[];
  project: MicrobitProject;
}> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message,
      canvas_context: canvasContext,
      lease_id: leaseId || undefined,
      research_model: researchModel || undefined,
    }),
  });
}

export async function runProjectVisualReview(
  projectId: string,
  canvasImageB64?: string | null
): Promise<VisualCriticReport> {
  return mbReq<VisualCriticReport>(
    `/api/microbit/projects/${encodeURIComponent(projectId)}/copilot/visual-review`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ canvas_image_b64: canvasImageB64 || null }),
    }
  );
}

export async function createCustomPartFromDatasheet(payload: {
  filename: string;
  raw_text: string;
  image_b64?: string | null;
}): Promise<{
  ok: boolean;
  component: MicrobitAccessorySpec;
  driver_snippet: string;
  provider: string;
  accessories: MicrobitAccessorySpec[];
}> {
  return mbReq("/api/microbit/catalog/from-datasheet", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export interface CadCollisionItem {
  id: string;
  name: string;
  kind: "board" | "attachment";
  collides: boolean;
  overlap_volume_mm3: number;
  position_mm: [number, number, number];
  size_mm: [number, number, number];
  suggested_action: string;
}

export interface CadCollisionReport {
  ok: boolean;
  has_enclosure: boolean;
  collision_count: number;
  clear_count: number;
  total_overlap_mm3: number;
  colliding_ids: string[];
  items: CadCollisionItem[];
}

export async function getCadCollisions(
  projectId: string,
  clearanceMm = 0
): Promise<CadCollisionReport> {
  return mbReq<CadCollisionReport>(
    `/api/microbit/projects/${encodeURIComponent(projectId)}/cad/collisions?clearance_mm=${clearanceMm}`
  );
}

export async function autoClearCadCollisions(projectId: string): Promise<{
  ok: boolean;
  added_cuts: string[];
  before: CadCollisionReport;
  after: CadCollisionReport;
  dfm: CadDfmReport;
  project: MicrobitProject;
}> {
  return mbReq(`/api/microbit/projects/${encodeURIComponent(projectId)}/cad/auto-clear`, {
    method: "POST",
  });
}

export async function parseDesignText(payload: {
  filename?: string;
  content: string;
  use_ai?: boolean;
  enrich_web?: boolean;
}): Promise<{ ok: boolean; blueprint: DesignBlueprint }> {
  return mbReq("/api/microbit/design/parse", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function parseDesignFile(
  file: File,
  opts?: { use_ai?: boolean; enrich_web?: boolean }
): Promise<{ ok: boolean; blueprint: DesignBlueprint }> {
  const form = new FormData();
  form.append("file", file);
  form.append("use_ai", String(Boolean(opts?.use_ai)));
  form.append("enrich_web", String(Boolean(opts?.enrich_web)));
  return mbReq("/api/microbit/design/parse-file", {
    method: "POST",
    body: form,
  });
}

export async function buildDesignBlueprint(payload: {
  blueprint: DesignBlueprint;
  build_enclosures?: boolean;
  generate_firmware?: boolean;
}): Promise<{
  ok: boolean;
  family_id: string;
  family_name: string;
  created_projects: MicrobitProject[];
  accessories: MicrobitAccessorySpec[];
  summary: string;
}> {
  return mbReq("/api/microbit/design/build", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function createCustomComponent(payload: {
  name: string;
  category: string;
  dimensions_mm: [number, number, number];
  voltage_v: number;
  current_ma: number;
  unit_cost_usd: number;
  protocol: string;
  color_hex: string;
  i2c_address?: string;
  summary?: string;
}): Promise<{ ok: boolean; component: MicrobitAccessorySpec; accessories: MicrobitAccessorySpec[] }> {
  return mbReq("/api/microbit/catalog/custom", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function deleteCustomComponent(
  partId: string
): Promise<{ ok: boolean; removed: string; accessories: MicrobitAccessorySpec[] }> {
  return mbReq(`/api/microbit/catalog/custom/${encodeURIComponent(partId)}`, {
    method: "DELETE",
  });
}

export interface ShipwrightEnvelopeV2 {
  schema_version: "hardware.envelope/v2" | string;
  family_id: string;
  family_name: string;
  revision: { seq: number; sha256: string; source: string };
  decisions: Array<{ id: string; topic: string; unit_id?: string; choice: string; status: string }>;
  units: Array<{
    unit_id: string;
    project_id: string;
    name: string;
    board_id: string;
    product_family?: Record<string, unknown>;
    bom: Array<Record<string, unknown>>;
    wiring: Array<Record<string, unknown>>;
    erc: { ok: boolean; conflicts: string[]; warnings: string[] };
    mechanics: {
      printer_id: string;
      outer_dims_mm: number[];
      estimated_filament_g: number;
      filament_cost_usd: number;
      collision_count: number;
      toolhead_map: Record<string, string>;
    };
    unit_cost_rollup: {
      prototype_bom_usd: number;
      filament_cost_usd: number;
      total_prototype_unit_usd: number;
      fba_small_standard_compliant: boolean;
    };
  }>;
  economics: {
    total_prototype_cost_usd: number;
    total_filament_g: number;
    recommended_printer: string;
    sku_ladder: Array<{ sku: string; retail_usd: number; cogs_1k_usd: number; dtc_margin_pct: number }>;
  };
  claims: Array<Record<string, unknown>>;
}

export async function getShipwrightEnvelope(
  projectId: string,
  includeSiblings = true
): Promise<{ ok: boolean; envelope: ShipwrightEnvelopeV2 }> {
  return mbReq(
    `/api/integrations/shipwright/projects/${encodeURIComponent(projectId)}/envelope?include_siblings=${includeSiblings ? "true" : "false"}`
  );
}

export async function runShipwrightJob(
  jobType: "erc" | "cad" | "snapmaker_3mf" | "pcb" | "firmware",
  payload: {
    project_id: string;
    callback_url?: string;
    lease_id?: string;
    include_artifact_b64?: boolean;
    fmt?: string;
  }
): Promise<{
  ok: boolean;
  job_type: string;
  project_id: string;
  summary: Record<string, unknown>;
  artifact_filename?: string;
  artifact_bytes_len?: number;
  artifact_sha256?: string;
  artifact_b64?: string;
}> {
  return mbReq(`/api/integrations/shipwright/jobs/${encodeURIComponent(jobType)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}
