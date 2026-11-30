"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Layers, Power, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useStudioModules } from "@/context/StudioModuleContext";

export function ModuleGate({ children }: { children: React.ReactNode }): React.JSX.Element {
  const pathname = usePathname();
  const { isRouteActive, getRouteModuleInfo, activateRoute, setDrawerOpen } = useStudioModules();
  const [activating, setActivating] = useState(false);

  if (isRouteActive(pathname)) {
    return <>{children}</>;
  }

  const info = getRouteModuleInfo(pathname);
  if (!info) {
    return <>{children}</>;
  }

  const handleActivate = async () => {
    setActivating(true);
    try {
      await activateRoute(pathname);
    } finally {
      setActivating(false);
    }
  };

  return (
    <div className="mx-auto flex max-w-2xl flex-col items-center justify-center py-12">
      <Card className="w-full border-eigenia-orange/40 bg-eigenia-shell/90 shadow-2xl">
        <CardHeader className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="amber">Module Inactive</Badge>
            <Badge variant="sky">{info.mod.hardwareNote}</Badge>
          </div>
          <CardTitle className="flex items-center gap-2 text-lg text-white">
            <Layers className="h-5 w-5 text-eigenia-orange" />
            <span>{info.sub.label}</span>
            <span className="font-mono text-xs font-normal text-eigenia-muted">
              ({info.mod.title})
            </span>
          </CardTitle>
          <p className="text-sm text-slate-300">{info.sub.description}</p>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="rounded-lg border border-white/10 bg-eigenia-obsidian/70 p-3 text-xs text-eigenia-muted">
            <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-eigenia-sky">
              How {info.mod.shortTitle} Works
            </p>
            <p className="mt-1 leading-relaxed text-slate-300">{info.mod.howItWorks}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              onClick={() => void handleActivate()}
              disabled={activating}
              className="gap-1.5"
            >
              <Power className="h-4 w-4" />
              {activating ? "Activating..." : `Activate "${info.sub.label}" & Load`}
            </Button>
            <Button type="button" variant="secondary" onClick={() => setDrawerOpen(true)} className="gap-1.5">
              <Sparkles className="h-4 w-4" />
              Configure Modules &amp; Presets
            </Button>
            <Button type="button" variant="ghost" asChild>
              <Link href="/">Back to Mission Control</Link>
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
