"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { Activity, Cpu, Radio, RefreshCw, Terminal, Thermometer, Waves, Sun } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type {
  MicrobitAttachment,
  MicrobitLiveSensors,
  MicrobitPinSpec,
  MicrobitTrigger,
} from "@/lib/microbitApi";
import { cn } from "@/lib/utils";

interface TelemetrySample {
  t: number;
  tempC: number;
  distCm: number;
  light: number;
}

interface VirtualSensorWorkbenchProps {
  attachments: MicrobitAttachment[];
  pins: MicrobitPinSpec[];
  simServoAngle: number;
  simNeopixelHex: string;
  liveSensors: MicrobitLiveSensors | null;
  hwConnected: boolean;
  consoleLog: string;
  onChangeServoAngle: (deg: number) => void;
  onVirtualTrigger: (trigger: MicrobitTrigger) => void;
  onPollHardwareSensors: () => void;
  onRunSelfTest: () => void;
  onClearConsole: () => void;
}

/** Interactive Virtual Sensor Sliders, Live Pin-State Logic Strip, Telemetry Plotter & USB Serial Console. */
export function VirtualSensorWorkbench({
  attachments,
  pins,
  simServoAngle,
  simNeopixelHex,
  liveSensors,
  hwConnected,
  consoleLog,
  onChangeServoAngle,
  onVirtualTrigger,
  onPollHardwareSensors,
  onRunSelfTest,
  onClearConsole,
}: VirtualSensorWorkbenchProps): React.JSX.Element {
  const [tempC, setTempC] = useState<number>(24);
  const [humidityPct, setHumidityPct] = useState<number>(48);
  const [distCm, setDistCm] = useState<number>(45);
  const [lightLvl, setLightLvl] = useState<number>(140);
  const [samples, setSamples] = useState<TelemetrySample[]>(() =>
    Array.from({ length: 24 }, (_, i) => ({
      t: i,
      tempC: 23 + Math.sin(i * 0.4) * 1.2,
      distCm: 45 + Math.cos(i * 0.3) * 6,
      light: 140,
    }))
  );
  const [autoPoll, setAutoPoll] = useState<boolean>(false);
  const lastTempHighRef = useRef<boolean>(false);
  const lastUltraNearRef = useRef<boolean>(false);

  // Sync live hardware sensor readings into the telemetry stream when available
  useEffect(() => {
    if (!liveSensors) return;
    setTempC(Math.round(liveSensors.temp_c));
    setLightLvl(Math.round(liveSensors.light));
    setSamples((prev) => [
      ...prev.slice(-29),
      {
        t: Date.now(),
        tempC: liveSensors.temp_c,
        distCm,
        light: liveSensors.light,
      },
    ]);
  }, [liveSensors]); // eslint-disable-line react-hooks/exhaustive-deps

  // Optional 2s hardware USB serial telemetry polling
  useEffect(() => {
    if (!autoPoll || !hwConnected) return;
    const id = window.setInterval(() => {
      onPollHardwareSensors();
    }, 2000);
    return () => window.clearInterval(id);
  }, [autoPoll, hwConnected, onPollHardwareSensors]);

  const pushSample = (nextTemp: number, nextDist: number, nextLight: number) => {
    setSamples((prev) => [
      ...prev.slice(-29),
      { t: Date.now(), tempC: nextTemp, distCm: nextDist, light: nextLight },
    ]);
  };

  const handleTempChange = (val: number) => {
    setTempC(val);
    pushSample(val, distCm, lightLvl);
    if (val >= 30 && !lastTempHighRef.current) {
      lastTempHighRef.current = true;
      onVirtualTrigger("temp_high");
    } else if (val < 29) {
      lastTempHighRef.current = false;
    }
  };

  const handleDistChange = (val: number) => {
    setDistCm(val);
    pushSample(tempC, val, lightLvl);
    if (val <= 20 && !lastUltraNearRef.current) {
      lastUltraNearRef.current = true;
      onVirtualTrigger("ultrasonic_near");
    } else if (val > 22) {
      lastUltraNearRef.current = false;
    }
  };

  const handleLightChange = (val: number) => {
    setLightLvl(val);
    pushSample(tempC, distCm, val);
  };

  // Build normalized SVG polyline paths for the 3-channel telemetry plotter
  const sparkPaths = useMemo(() => {
    const w = 260;
    const h = 58;
    const n = Math.max(2, samples.length);
    const toPath = (fn: (s: TelemetrySample) => number) =>
      samples
        .map((s, idx) => {
          const x = (idx / (n - 1)) * w;
          const norm = Math.max(0, Math.min(1, fn(s)));
          const y = h - 4 - norm * (h - 8);
          return `${x.toFixed(1)},${y.toFixed(1)}`;
        })
        .join(" ");
    return {
      temp: toPath((s) => (s.tempC + 10) / 60),
      dist: toPath((s) => s.distCm / 150),
      light: toPath((s) => s.light / 255),
    };
  }, [samples]);

  // Compute live pin-state logic badges for active pins
  const pinStates = useMemo(() => {
    const attByPin = new Map<string, MicrobitAttachment>();
    attachments.forEach((a) => {
      attByPin.set(a.pin, a);
      if (a.secondary_pin) attByPin.set(a.secondary_pin, a);
    });
    return pins.slice(0, 10).map((pin) => {
      const att = attByPin.get(pin.id);
      let state = "IDLE";
      let badgeVariant: "default" | "sky" | "amber" | "fault" | "neutral" = "neutral";
      if (pin.pad_type === "power" || pin.id === "3V" || pin.id === "5V") {
        state = pin.voltage || "3.3V";
        badgeVariant = "amber";
      } else if (pin.pad_type === "ground" || pin.id === "GND") {
        state = "0V GND";
        badgeVariant = "neutral";
      } else if (att) {
        if (att.accessory_id.includes("servo")) {
          state = `PWM ${simServoAngle}°`;
          badgeVariant = "default";
        } else if (att.accessory_id.includes("neopixel")) {
          state = `RGB ${simNeopixelHex}`;
          badgeVariant = "sky";
        } else if (att.accessory_id.includes("temp")) {
          state = `I2C ${tempC}°C`;
          badgeVariant = tempC >= 30 ? "fault" : "sky";
        } else if (att.accessory_id.includes("ultrasonic")) {
          state = `I2C ${distCm}cm`;
          badgeVariant = distCm <= 20 ? "fault" : "sky";
        } else {
          state = "ACTIVE";
          badgeVariant = "sky";
        }
      }
      return { pin, att, state, badgeVariant };
    });
  }, [attachments, pins, simServoAngle, simNeopixelHex, tempC, distCm]);

  return (
    <Card className="border-white/10 bg-slate-950/90">
      <CardHeader className="pb-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-1.5 text-xs font-semibold text-eigenia-sky">
            <Activity className="h-3.5 w-3.5" />
            Virtual Sensor Lab, Pin Logic & Live USB Serial Telemetry
          </CardTitle>
          <div className="flex items-center gap-1.5">
            <Badge variant={hwConnected ? "sky" : "neutral"}>
              {hwConnected ? "USB /dev/ttyACM0 ONLINE" : "VIRTUAL SIM MODE"}
            </Badge>
            <Button
              size="sm"
              variant="outline"
              className="h-6 px-2 font-mono text-[10px]"
              disabled={!hwConnected}
              onClick={() => setAutoPoll((v) => !v)}
            >
              <Radio className={cn("h-3 w-3", autoPoll && "animate-pulse text-emerald-400")} />
              {autoPoll ? "Stop Poll" : "Live Poll"}
            </Button>
            <Button
              size="sm"
              variant="outline"
              className="h-6 px-2 font-mono text-[10px]"
              disabled={!hwConnected}
              onClick={onPollHardwareSensors}
            >
              <RefreshCw className="h-3 w-3" /> Read USB
            </Button>
            <Button
              size="sm"
              variant="outline"
              className="h-6 px-2 font-mono text-[10px]"
              disabled={!hwConnected}
              onClick={onRunSelfTest}
            >
              Self-Test
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-3">
        {/* Virtual Sensor Environment Sliders */}
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
          <label className="space-y-1 rounded-md border border-white/10 bg-eigenia-obsidian p-2">
            <div className="flex items-center justify-between font-mono text-[10px]">
              <span className="flex items-center gap-1 text-rose-300">
                <Thermometer className="h-3 w-3" /> Temp
              </span>
              <span className={cn("font-semibold", tempC >= 30 ? "text-rose-400" : "text-white")}>
                {tempC}°C {tempC >= 30 ? "HIGH" : ""}
              </span>
            </div>
            <input
              type="range"
              min={-10}
              max={50}
              value={tempC}
              onChange={(e) => handleTempChange(Number(e.target.value))}
              className="w-full accent-rose-500"
            />
            <div className="flex justify-between font-mono text-[9px] text-eigenia-muted">
              <span>Humidity: {humidityPct}%</span>
              <button
                type="button"
                onClick={() => setHumidityPct((h) => (h >= 80 ? 35 : h + 15))}
                className="text-eigenia-sky hover:underline cursor-pointer"
              >
                +15% RH
              </button>
            </div>
          </label>

          <label className="space-y-1 rounded-md border border-white/10 bg-eigenia-obsidian p-2">
            <div className="flex items-center justify-between font-mono text-[10px]">
              <span className="flex items-center gap-1 text-cyan-300">
                <Waves className="h-3 w-3" /> Ultrasonic
              </span>
              <span className={cn("font-semibold", distCm <= 20 ? "text-amber-300" : "text-white")}>
                {distCm} cm {distCm <= 20 ? "NEAR" : ""}
              </span>
            </div>
            <input
              type="range"
              min={2}
              max={150}
              value={distCm}
              onChange={(e) => handleDistChange(Number(e.target.value))}
              className="w-full accent-cyan-400"
            />
            <div className="font-mono text-[9px] text-eigenia-muted">Triggers &lt;= 20 cm rule</div>
          </label>

          <label className="space-y-1 rounded-md border border-white/10 bg-eigenia-obsidian p-2">
            <div className="flex items-center justify-between font-mono text-[10px]">
              <span className="flex items-center gap-1 text-amber-300">
                <Sun className="h-3 w-3" /> Light
              </span>
              <span className="font-semibold text-white">{lightLvl} / 255</span>
            </div>
            <input
              type="range"
              min={0}
              max={255}
              value={lightLvl}
              onChange={(e) => handleLightChange(Number(e.target.value))}
              className="w-full accent-amber-400"
            />
            <div className="font-mono text-[9px] text-eigenia-muted">Ambient lux simulation</div>
          </label>

          <label className="space-y-1 rounded-md border border-white/10 bg-eigenia-obsidian p-2">
            <div className="flex items-center justify-between font-mono text-[10px]">
              <span className="flex items-center gap-1 text-eigenia-orange">
                <Cpu className="h-3 w-3" /> Servo PWM
              </span>
              <span className="font-semibold text-white">{simServoAngle}°</span>
            </div>
            <input
              type="range"
              min={0}
              max={180}
              value={simServoAngle}
              onChange={(e) => onChangeServoAngle(Number(e.target.value))}
              className="w-full accent-eigenia-orange"
            />
            <div className="font-mono text-[9px] text-eigenia-muted">Drives 3D SG90 horn live</div>
          </label>
        </div>

        {/* Live Pin-State Logic Strip */}
        <div className="rounded-md border border-white/10 bg-eigenia-obsidian p-2">
          <div className="mb-1.5 flex items-center justify-between font-mono text-[10px] text-eigenia-muted">
            <span className="uppercase tracking-wider">Live Pin-State Logic Analyzer</span>
            <span>{attachments.length} wired peripheral(s)</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {pinStates.map(({ pin, state, badgeVariant }) => (
              <div
                key={pin.id}
                className="flex items-center gap-1 rounded border border-white/10 bg-eigenia-shell px-1.5 py-0.5 font-mono text-[10px]"
              >
                <span className="font-bold text-white">{pin.id}</span>
                <Badge variant={badgeVariant} className="px-1 py-0 text-[9px]">
                  {state}
                </Badge>
              </div>
            ))}
          </div>
        </div>

        {/* Multi-Channel Telemetry Plotter + USB Serial Console */}
        <div className="grid grid-cols-1 gap-2 lg:grid-cols-2">
          <div className="rounded-md border border-white/10 bg-eigenia-obsidian p-2">
            <div className="mb-1 flex items-center justify-between font-mono text-[10px]">
              <span className="uppercase tracking-wider text-eigenia-muted">Live Telemetry Plotter</span>
              <div className="flex items-center gap-2 text-[9px]">
                <span className="text-rose-400">● Temp</span>
                <span className="text-cyan-400">● Dist</span>
                <span className="text-amber-300">● Light</span>
              </div>
            </div>
            <svg viewBox="0 0 260 58" className="h-16 w-full rounded bg-slate-950/90">
              <line x1="0" y1="15" x2="260" y2="15" stroke="#1e293b" strokeWidth="1" />
              <line x1="0" y1="30" x2="260" y2="30" stroke="#1e293b" strokeWidth="1" />
              <line x1="0" y1="45" x2="260" y2="45" stroke="#1e293b" strokeWidth="1" />
              <polyline fill="none" stroke="#fb7185" strokeWidth="1.7" points={sparkPaths.temp} />
              <polyline fill="none" stroke="#22d3ee" strokeWidth="1.7" points={sparkPaths.dist} />
              <polyline fill="none" stroke="#fcd34d" strokeWidth="1.4" points={sparkPaths.light} />
            </svg>
          </div>

          <div className="flex flex-col rounded-md border border-white/10 bg-eigenia-obsidian p-2">
            <div className="mb-1 flex items-center justify-between font-mono text-[10px]">
              <span className="flex items-center gap-1 uppercase tracking-wider text-eigenia-muted">
                <Terminal className="h-3 w-3 text-eigenia-sky" /> USB Serial / Sim Console
              </span>
              <button
                type="button"
                onClick={onClearConsole}
                className="text-[9px] text-eigenia-muted hover:text-white cursor-pointer"
              >
                Clear
              </button>
            </div>
            <pre className="h-16 overflow-y-auto whitespace-pre-wrap rounded bg-slate-950/90 p-1.5 font-mono text-[10px] leading-relaxed text-emerald-300">
              {consoleLog || "[READY] Drag virtual sensor sliders above or click Read USB / Self-Test."}
            </pre>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
