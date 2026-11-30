"use client";

import dynamic from "next/dynamic";

const TelemetryPlaybackStudio = dynamic(
  () => import("@/components/telemetry/TelemetryPlaybackStudio").then((m) => m.TelemetryPlaybackStudio),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[60vh] items-center justify-center font-mono text-xs text-eigenia-sky">
        Loading Telemetry &amp; MCAP Playback Studio...
      </div>
    ),
  }
);

export default function TelemetryPlaybackPage() {
  return <TelemetryPlaybackStudio />;
}
