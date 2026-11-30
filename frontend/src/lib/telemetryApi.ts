import { API_URL } from "@/lib/api";

export interface TelemetrySessionMeta {
  id: string;
  name: string;
  source_mode: string;
  started_at_ms: number;
  duration_ms: number;
  frame_count: number;
  event_count: number;
  size_bytes: number;
  topics: string[];
}

export interface TelemetryEventPin {
  topic: string;
  severity: "info" | "warn" | "fault" | string;
  message: string;
}

export interface TelemetryFrame {
  ts_ms: number;
  kind: "snapshot" | "event" | string;
  source_mode?: string;
  actual_hz?: number;
  battery_v?: number | null;
  pose?: { x: number; y: number; yaw_deg: number };
  cardinal_m?: {
    front?: number | null;
    right?: number | null;
    back?: number | null;
    left?: number | null;
  };
  lidar_points?: Array<[number, number]>;
  clusters?: Array<{ x: number; y: number; label: string }>;
  events?: TelemetryEventPin[];
  topic?: string;
  severity?: string;
  payload?: Record<string, unknown>;
}

export interface TelemetryRecorderStatus {
  recording: boolean;
  active_session_id: string | null;
  active_name: string;
  source_mode: string;
  frame_count: number;
  started_at_ms: number;
  session_count: number;
}

async function reqJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, init);
  if (!res.ok) {
    const msg = await res.text();
    throw new Error(`Telemetry API ${path} (${res.status}): ${msg}`);
  }
  return res.json() as Promise<T>;
}

export async function listTelemetryRecordings(): Promise<{
  sessions: TelemetrySessionMeta[];
  status: TelemetryRecorderStatus;
}> {
  return reqJson("/api/telemetry/recordings");
}

export async function startTelemetryRecording(name = ""): Promise<TelemetryRecorderStatus> {
  return reqJson("/api/telemetry/recordings/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
}

export async function stopTelemetryRecording(): Promise<{
  stopped: boolean;
  session: TelemetrySessionMeta;
}> {
  return reqJson("/api/telemetry/recordings/stop", { method: "POST" });
}

export async function createSampleTelemetryRecording(): Promise<{ session: TelemetrySessionMeta }> {
  return reqJson("/api/telemetry/recordings/sample", { method: "POST" });
}

export async function fetchTelemetryFrames(
  sessionId: string
): Promise<{ session: TelemetrySessionMeta; frames: TelemetryFrame[]; count: number }> {
  return reqJson(`/api/telemetry/recordings/${encodeURIComponent(sessionId)}/frames`);
}

export async function importTelemetryFile(file: File): Promise<{ session: TelemetrySessionMeta }> {
  const form = new FormData();
  form.append("file", file);
  return reqJson("/api/telemetry/recordings/import", {
    method: "POST",
    body: form,
  });
}

export async function deleteTelemetryRecording(sessionId: string): Promise<void> {
  await reqJson(`/api/telemetry/recordings/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
}

export function getExportMcapUrl(sessionId: string): string {
  return `${API_URL}/api/telemetry/recordings/${encodeURIComponent(sessionId)}/export.mcap`;
}

export function getExportJsonlUrl(sessionId: string): string {
  return `${API_URL}/api/telemetry/recordings/${encodeURIComponent(sessionId)}/export.jsonl`;
}
