"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Circle,
  Download,
  Pause,
  Play,
  RotateCcw,
  Sparkles,
  Square,
  Trash2,
  Upload,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Slider } from "@/components/ui/slider";
import {
  createSampleTelemetryRecording,
  deleteTelemetryRecording,
  fetchTelemetryFrames,
  getExportJsonlUrl,
  getExportMcapUrl,
  importTelemetryFile,
  listTelemetryRecordings,
  startTelemetryRecording,
  stopTelemetryRecording,
  type TelemetryFrame,
  type TelemetryRecorderStatus,
  type TelemetrySessionMeta,
} from "@/lib/telemetryApi";
import { cn } from "@/lib/utils";

function formatDuration(ms: number): string {
  const secs = Math.max(0, ms / 1000);
  const mins = Math.floor(secs / 60);
  const rem = (secs % 60).toFixed(1).padStart(4, "0");
  return `${mins}:${rem}`;
}

function buildSparklinePath(values: Array<number | null | undefined>, w: number, h: number): string {
  const valid = values.filter((v): v is number => typeof v === "number" && Number.isFinite(v));
  if (valid.length < 2) return "";
  const min = Math.min(...valid);
  const max = Math.max(...valid);
  const span = Math.max(1e-3, max - min);
  const pts: string[] = [];
  values.forEach((val, idx) => {
    if (typeof val !== "number" || !Number.isFinite(val)) return;
    const x = (idx / Math.max(1, values.length - 1)) * w;
    const y = h - 4 - ((val - min) / span) * (h - 8);
    pts.push(`${pts.length === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`);
  });
  return pts.join(" ");
}

export function TelemetryPlaybackStudio(): React.JSX.Element {
  const [sessions, setSessions] = useState<TelemetrySessionMeta[]>([]);
  const [recStatus, setRecStatus] = useState<TelemetryRecorderStatus | null>(null);
  const [recName, setRecName] = useState("");
  const [activeId, setActiveId] = useState<string | null>(null);
  const [frames, setFrames] = useState<TelemetryFrame[]>([]);
  const [cursor, setCursor] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [loop, setLoop] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadSessionFrames = useCallback(async (sessionId: string) => {
    setBusy(true);
    setError(null);
    try {
      const res = await fetchTelemetryFrames(sessionId);
      setActiveId(sessionId);
      setFrames(res.frames);
      setCursor(0);
      setPlaying(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load frames");
    } finally {
      setBusy(false);
    }
  }, []);

  const refreshSessions = useCallback(
    async (selectId?: string) => {
      try {
        const res = await listTelemetryRecordings();
        setSessions(res.sessions);
        setRecStatus(res.status);
        const targetId = selectId ?? (activeId && res.sessions.some((s) => s.id === activeId) ? activeId : res.sessions[0]?.id);
        if (targetId && (selectId || targetId !== activeId)) {
          await loadSessionFrames(targetId);
        } else if (!targetId) {
          setActiveId(null);
          setFrames([]);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to list recordings");
      }
    },
    [activeId, loadSessionFrames]
  );

  useEffect(() => {
    void refreshSessions();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Poll recorder status only while actively recording
  useEffect(() => {
    if (!recStatus?.recording) return;
    const t = window.setInterval(() => {
      void listTelemetryRecordings().then((res) => setRecStatus(res.status)).catch(() => null);
    }, 1000);
    return () => window.clearInterval(t);
  }, [recStatus?.recording]);

  // Playback timer loop
  useEffect(() => {
    if (!playing || frames.length <= 1) return;
    const stepMs = Math.max(25, Math.round(100 / speed));
    const timer = window.setInterval(() => {
      setCursor((prev) => {
        if (prev + 1 >= frames.length) {
          if (loop) return 0;
          setPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, stepMs);
    return () => window.clearInterval(timer);
  }, [playing, frames.length, speed, loop]);

  // Keyboard shortcuts (Space, Left, Right)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA") return;
      if (e.code === "Space") {
        e.preventDefault();
        setPlaying((p) => !p);
      } else if (e.code === "ArrowRight") {
        setPlaying(false);
        setCursor((c) => Math.min(Math.max(0, frames.length - 1), c + 1));
      } else if (e.code === "ArrowLeft") {
        setPlaying(false);
        setCursor((c) => Math.max(0, c - 1));
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [frames.length]);

  const currentFrame = frames[cursor] ?? null;

  // Render synchronized 2D LiDAR & robot trajectory canvas
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    // Background + 1m metric grid
    ctx.fillStyle = "#0b0e14";
    ctx.fillRect(0, 0, w, h);
    const scale = 52; // px per meter
    const cx = w / 2;
    const cy = h / 2;

    ctx.strokeStyle = "rgba(148, 163, 184, 0.12)";
    ctx.lineWidth = 1;
    for (let m = -6; m <= 6; m++) {
      const gx = cx + m * scale;
      const gy = cy - m * scale;
      ctx.beginPath();
      ctx.moveTo(gx, 0);
      ctx.lineTo(gx, h);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, gy);
      ctx.lineTo(w, gy);
      ctx.stroke();
    }

    if (!currentFrame) {
      ctx.fillStyle = "#64748b";
      ctx.font = "13px monospace";
      ctx.textAlign = "center";
      ctx.fillText("Load a Demo Mission, import .mcap, or record live telemetry.", cx, cy);
      return;
    }

    // Trajectory trail up to cursor
    ctx.strokeStyle = "rgba(56, 189, 248, 0.6)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    let started = false;
    for (let i = 0; i <= cursor; i++) {
      const p = frames[i]?.pose;
      if (!p) continue;
      const sx = cx + p.x * scale;
      const sy = cy - p.y * scale;
      if (!started) {
        ctx.moveTo(sx, sy);
        started = true;
      } else {
        ctx.lineTo(sx, sy);
      }
    }
    ctx.stroke();

    // LiDAR scan points
    ctx.fillStyle = "#f97316";
    for (const pt of currentFrame.lidar_points ?? []) {
      const sx = cx + Number(pt[0]) * scale;
      const sy = cy - Number(pt[1]) * scale;
      ctx.fillRect(sx - 2, sy - 2, 4, 4);
    }

    // Detected clusters
    for (const cl of currentFrame.clusters ?? []) {
      const sx = cx + cl.x * scale;
      const sy = cy - cl.y * scale;
      ctx.strokeStyle = "#fbbf24";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(sx, sy, 9, 0, Math.PI * 2);
      ctx.stroke();
    }

    // Robot pose triangle
    const pose = currentFrame.pose ?? { x: 0, y: 0, yaw_deg: 0 };
    const rx = cx + pose.x * scale;
    const ry = cy - pose.y * scale;
    const rad = (pose.yaw_deg * Math.PI) / 180;
    ctx.save();
    ctx.translate(rx, ry);
    ctx.rotate(-rad);
    ctx.fillStyle = "#38bdf8";
    ctx.beginPath();
    ctx.moveTo(12, 0);
    ctx.lineTo(-8, -7);
    ctx.lineTo(-5, 0);
    ctx.lineTo(-8, 7);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }, [currentFrame, cursor, frames]);

  const timelineEvents = useMemo(() => {
    const out: Array<{ idx: number; ts_ms: number; topic: string; severity: string; message: string }> = [];
    frames.forEach((f, idx) => {
      if (f.kind === "event") {
        out.push({
          idx,
          ts_ms: f.ts_ms,
          topic: f.topic || "event",
          severity: f.severity || "info",
          message: JSON.stringify(f.payload || {}),
        });
      }
      for (const ev of f.events || []) {
        out.push({
          idx,
          ts_ms: f.ts_ms,
          topic: ev.topic,
          severity: ev.severity,
          message: ev.message,
        });
      }
    });
    return out;
  }, [frames]);

  const battPath = useMemo(
    () => buildSparklinePath(frames.map((f) => f.battery_v), 300, 56),
    [frames]
  );
  const frontPath = useMemo(
    () => buildSparklinePath(frames.map((f) => f.cardinal_m?.front ?? null), 300, 56),
    [frames]
  );
  const playheadPct = frames.length > 1 ? (cursor / (frames.length - 1)) * 100 : 0;

  const handleToggleRec = async () => {
    setError(null);
    if (recStatus?.recording) {
      const res = await stopTelemetryRecording();
      await refreshSessions(res.session.id);
    } else {
      const next = await startTelemetryRecording(recName);
      setRecStatus(next);
      setRecName("");
    }
  };

  const handleDemoMission = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await createSampleTelemetryRecording();
      await refreshSessions(res.session.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate demo mission");
    } finally {
      setBusy(false);
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const res = await importTelemetryFile(file);
      await refreshSessions(res.session.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed");
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  };

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      {/* Top Action & Recorder Bar */}
      <Card className="border-eigenia-sky/30 bg-eigenia-shell">
        <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <Badge variant="sky">MCAP v0 PLAYBACK</Badge>
              <Badge variant={recStatus?.recording ? "fault" : "neutral"}>
                {recStatus?.recording ? `● REC (${recStatus.frame_count} frames)` : "RECORDER STANDBY"}
              </Badge>
            </div>
            <h1 className="font-mono text-lg font-bold text-white">
              TELEMETRY RECORDER &amp; TIMELINE PLAYBACK STUDIO
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Input
              value={recName}
              onChange={(e) => setRecName(e.target.value)}
              placeholder="Optional recording name..."
              className="h-8 w-44 text-xs"
            />
            <Button
              size="sm"
              variant={recStatus?.recording ? "destructive" : "default"}
              onClick={() => void handleToggleRec()}
              className="gap-1.5 font-mono text-xs"
            >
              {recStatus?.recording ? <Square className="h-3.5 w-3.5" /> : <Circle className="h-3.5 w-3.5 fill-current" />}
              {recStatus?.recording ? "Stop & Save" : "Record Live"}
            </Button>
            <Button size="sm" variant="secondary" disabled={busy} onClick={() => void handleDemoMission()} className="gap-1.5 font-mono text-xs">
              <Sparkles className="h-3.5 w-3.5 text-eigenia-orange" />
              Load 15s Demo Mission
            </Button>
            <input
              ref={fileInputRef}
              type="file"
              accept=".mcap,.jsonl,.gz"
              onChange={(e) => void handleUpload(e)}
              className="hidden"
            />
            <Button size="sm" variant="outline" disabled={busy} onClick={() => fileInputRef.current?.click()} className="gap-1.5 font-mono text-xs">
              <Upload className="h-3.5 w-3.5" />
              Import .mcap
            </Button>
            {activeId && (
              <>
                <Button size="sm" variant="sky" asChild className="gap-1.5 font-mono text-xs">
                  <a href={getExportMcapUrl(activeId)} download>
                    <Download className="h-3.5 w-3.5" />
                    Export .mcap (Foxglove)
                  </a>
                </Button>
                <Button size="sm" variant="outline" asChild className="gap-1.5 font-mono text-xs">
                  <a href={getExportJsonlUrl(activeId)} download>
                    .jsonl
                  </a>
                </Button>
              </>
            )}
          </div>
        </CardContent>
      </Card>

      {error && (
        <div className="rounded-lg border border-eigenia-fault/50 bg-eigenia-fault/15 px-3 py-2 font-mono text-xs text-eigenia-fault">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Saved Sessions Sidebar */}
        <Card className="border-white/10 lg:col-span-3">
          <CardHeader className="pb-2">
            <CardTitle className="font-mono text-xs uppercase tracking-wider text-eigenia-sky">
              Recorded Sessions ({sessions.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="max-h-[460px] space-y-2 overflow-y-auto">
            {sessions.length === 0 ? (
              <p className="text-xs text-eigenia-muted">
                No recordings yet. Click <strong>Load 15s Demo Mission</strong> or start live recording.
              </p>
            ) : (
              sessions.map((s) => (
                <div
                  key={s.id}
                  onClick={() => void loadSessionFrames(s.id)}
                  className={cn(
                    "flex cursor-pointer items-start justify-between gap-2 rounded-lg border p-2.5 transition",
                    activeId === s.id
                      ? "border-eigenia-orange bg-eigenia-orange/15"
                      : "border-white/10 bg-eigenia-obsidian/60 hover:border-eigenia-sky/40"
                  )}
                >
                  <div className="min-w-0 space-y-1">
                    <div className="truncate font-mono text-xs font-bold text-white">{s.name}</div>
                    <div className="flex flex-wrap gap-1.5 font-mono text-[10px] text-eigenia-muted">
                      <span>{formatDuration(s.duration_ms)}</span>
                      <span>· {s.frame_count}f</span>
                      <span>· {s.event_count} evt</span>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      void deleteTelemetryRecording(s.id).then(() => refreshSessions());
                    }}
                    title="Delete recording"
                    className="text-slate-500 hover:text-eigenia-fault"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        {/* Center: 2D LiDAR + Trajectory Replay Canvas */}
        <Card className="border-white/10 lg:col-span-6">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="font-mono text-xs uppercase tracking-wider text-white">
              Synchronized 2D LiDAR &amp; Robot Trajectory
            </CardTitle>
            {currentFrame && (
              <span className="font-mono text-[11px] text-eigenia-sky">
                t = {formatDuration(currentFrame.ts_ms)} · x={currentFrame.pose?.x ?? 0}m y={currentFrame.pose?.y ?? 0}m · yaw={currentFrame.pose?.yaw_deg ?? 0}°
              </span>
            )}
          </CardHeader>
          <CardContent>
            <canvas
              ref={canvasRef}
              width={680}
              height={420}
              className="h-[380px] w-full rounded-xl border border-white/10 bg-[#0b0e14] object-contain"
            />
          </CardContent>
        </Card>

        {/* Right: Sparklines & PolicyGate / Safety Event Pins */}
        <Card className="border-white/10 lg:col-span-3">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-1.5 font-mono text-xs uppercase tracking-wider text-eigenia-amber">
              <Activity className="h-3.5 w-3.5" />
              Channel Waveforms &amp; Events
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {/* Battery Sparkline */}
            <div className="rounded-lg border border-white/10 bg-eigenia-obsidian/70 p-2">
              <div className="mb-1 flex justify-between font-mono text-[10px]">
                <span className="text-eigenia-muted">2S LiPo Battery</span>
                <span className="text-emerald-400">
                  {currentFrame?.battery_v != null ? `${currentFrame.battery_v.toFixed(2)} V` : "—"}
                </span>
              </div>
              <svg viewBox="0 0 300 56" className="h-14 w-full">
                {battPath && <path d={battPath} fill="none" stroke="#10b981" strokeWidth="1.8" />}
                <line x1={(playheadPct / 100) * 300} y1="0" x2={(playheadPct / 100) * 300} y2="56" stroke="#f97316" strokeWidth="1.5" />
              </svg>
            </div>

            {/* Front Clearance Sparkline */}
            <div className="rounded-lg border border-white/10 bg-eigenia-obsidian/70 p-2">
              <div className="mb-1 flex justify-between font-mono text-[10px]">
                <span className="text-eigenia-muted">Front Clearance</span>
                <span className="text-eigenia-sky">
                  {currentFrame?.cardinal_m?.front != null ? `${currentFrame.cardinal_m.front.toFixed(2)} m` : "—"}
                </span>
              </div>
              <svg viewBox="0 0 300 56" className="h-14 w-full">
                {frontPath && <path d={frontPath} fill="none" stroke="#38bdf8" strokeWidth="1.8" />}
                <line x1={(playheadPct / 100) * 300} y1="0" x2={(playheadPct / 100) * 300} y2="56" stroke="#f97316" strokeWidth="1.5" />
              </svg>
            </div>

            {/* Clickable Event Markers */}
            <div className="space-y-1.5">
              <div className="font-mono text-[10px] uppercase tracking-wider text-eigenia-muted">
                Event &amp; PolicyGate Pins ({timelineEvents.length})
              </div>
              <div className="max-h-48 space-y-1.5 overflow-y-auto pr-1">
                {timelineEvents.length === 0 ? (
                  <p className="text-[11px] text-slate-500">No discrete alerts recorded.</p>
                ) : (
                  timelineEvents.map((ev, i) => (
                    <button
                      key={`${ev.idx}-${i}`}
                      type="button"
                      onClick={() => {
                        setPlaying(false);
                        setCursor(ev.idx);
                      }}
                      className="flex w-full cursor-pointer items-start gap-2 rounded border border-white/10 bg-eigenia-obsidian/60 p-2 text-left text-[11px] hover:border-eigenia-sky/50"
                    >
                      <AlertTriangle
                        className={cn(
                          "mt-0.5 h-3.5 w-3.5 shrink-0",
                          ev.severity === "fault" ? "text-eigenia-fault" : ev.severity === "warn" ? "text-amber-400" : "text-eigenia-sky"
                        )}
                      />
                      <div className="min-w-0">
                        <div className="font-mono text-[10px] font-bold text-white">
                          {formatDuration(ev.ts_ms)} · {ev.topic}
                        </div>
                        <div className="text-[10px] text-slate-300">{ev.message}</div>
                      </div>
                    </button>
                  ))
                )}
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Bottom Transport Scrubber */}
      <Card className="border-white/10 bg-eigenia-shell">
        <CardContent className="space-y-3 p-4">
          <div className="relative">
            <Slider
              value={[cursor]}
              min={0}
              max={Math.max(0, frames.length - 1)}
              step={1}
              onValueChange={(vals) => {
                setPlaying(false);
                setCursor(vals[0] ?? 0);
              }}
              aria-label="Timeline scrubber"
            />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setPlaying(false);
                  setCursor((c) => Math.max(0, c - 1));
                }}
                disabled={frames.length === 0}
              >
                <ChevronLeft className="h-4 w-4" />
              </Button>
              <Button
                size="sm"
                onClick={() => setPlaying((p) => !p)}
                disabled={frames.length <= 1}
                className="gap-1.5 font-mono text-xs"
              >
                {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                {playing ? "Pause" : "Play"}
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setPlaying(false);
                  setCursor((c) => Math.min(Math.max(0, frames.length - 1), c + 1));
                }}
                disabled={frames.length === 0}
              >
                <ChevronRight className="h-4 w-4" />
              </Button>
              <Button
                size="sm"
                variant={loop ? "secondary" : "ghost"}
                onClick={() => setLoop((l) => !l)}
                className="gap-1 font-mono text-[11px]"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Loop
              </Button>
            </div>

            <div className="flex items-center gap-1.5">
              {[0.25, 0.5, 1, 2, 4].map((spd) => (
                <Button
                  key={spd}
                  size="sm"
                  variant={speed === spd ? "default" : "outline"}
                  onClick={() => setSpeed(spd)}
                  className="h-7 px-2 font-mono text-[11px]"
                >
                  {spd}x
                </Button>
              ))}
              <span className="ml-2 font-mono text-xs text-eigenia-muted">
                Frame {frames.length > 0 ? cursor + 1 : 0} / {frames.length}
              </span>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
