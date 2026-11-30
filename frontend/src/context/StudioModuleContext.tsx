"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { API_URL } from "@/lib/api";
import {
  ALL_MODULE_IDS,
  ALL_SUBMODULE_IDS,
  STUDIO_MODULES,
  STUDIO_PRESETS,
  findRouteModuleMatch,
  type StudioModuleDef,
  type StudioModuleId,
  type StudioPresetId,
  type StudioSubmoduleDef,
} from "@/config/studioModules";

const STORAGE_KEY = "eigenia_studio_modules_v1";

interface PersistedModuleState {
  preset: StudioPresetId | "custom";
  activeModules: StudioModuleId[];
  activeSubmodules: string[];
}

export interface StudioModuleContextValue {
  activePreset: StudioPresetId | "custom";
  activeModules: StudioModuleId[];
  activeSubmodules: string[];
  drawerOpen: boolean;
  setDrawerOpen: (open: boolean) => void;
  needsRobotPolling: boolean;
  isModuleActive: (moduleId: StudioModuleId) => boolean;
  isSubmoduleActive: (submoduleId: string) => boolean;
  isRouteActive: (pathname: string) => boolean;
  getRouteModuleInfo: (pathname: string) => { mod: StudioModuleDef; sub: StudioSubmoduleDef } | null;
  toggleModule: (moduleId: StudioModuleId, enabled?: boolean) => Promise<void>;
  toggleSubmodule: (moduleId: StudioModuleId, submoduleId: string, enabled?: boolean) => Promise<void>;
  applyPreset: (presetId: StudioPresetId) => Promise<void>;
  activateRoute: (pathname: string) => Promise<void>;
}

const DEFAULT_PRESET = STUDIO_PRESETS[0];

const DEFAULT_STATE: PersistedModuleState = {
  preset: DEFAULT_PRESET.id,
  activeModules: [...DEFAULT_PRESET.activeModules],
  activeSubmodules: [...DEFAULT_PRESET.activeSubmodules],
};

function sanitizeState(raw: Partial<PersistedModuleState> | null | undefined): PersistedModuleState {
  if (!raw || typeof raw !== "object") return DEFAULT_STATE;
  const mods = Array.isArray(raw.activeModules)
    ? raw.activeModules.filter((m): m is StudioModuleId => ALL_MODULE_IDS.includes(m as StudioModuleId))
    : [...DEFAULT_STATE.activeModules];
  if (!mods.includes("core_system")) mods.push("core_system");

  const subs = Array.isArray(raw.activeSubmodules)
    ? raw.activeSubmodules.filter((s): s is string => typeof s === "string" && ALL_SUBMODULE_IDS.includes(s))
    : [...DEFAULT_STATE.activeSubmodules];
  for (const req of ["mission", "config", "wiki"]) {
    if (!subs.includes(req)) subs.push(req);
  }

  return {
    preset: (raw.preset as StudioPresetId | "custom") || "custom",
    activeModules: mods,
    activeSubmodules: subs,
  };
}

const StudioModuleContext = createContext<StudioModuleContextValue | null>(null);

export function StudioModuleProvider({ children }: { children: React.ReactNode }): React.JSX.Element {
  const [state, setState] = useState<PersistedModuleState>(DEFAULT_STATE);
  const [drawerOpen, setDrawerOpen] = useState(false);

  // Hydrate from localStorage + sync from backend settings store (SSR-safe)
  useEffect(() => {
    let mounted = true;
    try {
      const cached = window.localStorage.getItem(STORAGE_KEY);
      if (cached) {
        setState(sanitizeState(JSON.parse(cached) as Partial<PersistedModuleState>));
      }
    } catch {
      // ignore storage errors
    }

    fetch(`${API_URL}/api/studio/modules`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!mounted || !data) return;
        const next = sanitizeState({
          preset: data.preset,
          activeModules: data.active_modules,
          activeSubmodules: data.active_submodules,
        });
        setState(next);
        try {
          window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
        } catch {
          // ignore
        }
      })
      .catch(() => null);

    return () => {
      mounted = false;
    };
  }, []);

  const persistState = useCallback(async (nextRaw: PersistedModuleState) => {
    const next = sanitizeState(nextRaw);
    setState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
    try {
      await fetch(`${API_URL}/api/studio/modules`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          preset: next.preset,
          active_modules: next.activeModules,
          active_submodules: next.activeSubmodules,
        }),
      });
    } catch {
      // local state already updated cleanly
    }
  }, []);

  const isModuleActive = useCallback(
    (moduleId: StudioModuleId) => state.activeModules.includes(moduleId),
    [state.activeModules]
  );

  const isSubmoduleActive = useCallback(
    (submoduleId: string) => {
      const parent = STUDIO_MODULES.find((m) => m.submodules.some((s) => s.id === submoduleId));
      if (!parent) return true;
      return state.activeModules.includes(parent.id) && state.activeSubmodules.includes(submoduleId);
    },
    [state.activeModules, state.activeSubmodules]
  );

  const isRouteActive = useCallback(
    (pathname: string) => {
      const match = findRouteModuleMatch(pathname);
      if (!match) return true;
      return (
        state.activeModules.includes(match.mod.id) &&
        state.activeSubmodules.includes(match.sub.id)
      );
    },
    [state.activeModules, state.activeSubmodules]
  );

  const toggleModule = useCallback(
    async (moduleId: StudioModuleId, enabled?: boolean) => {
      const modDef = STUDIO_MODULES.find((m) => m.id === moduleId);
      if (!modDef || modDef.locked) return;
      const currentlyOn = state.activeModules.includes(moduleId);
      const nextOn = enabled ?? !currentlyOn;
      const activeModules = nextOn
        ? Array.from(new Set([...state.activeModules, moduleId]))
        : state.activeModules.filter((id) => id !== moduleId);
      const modSubIds = modDef.submodules.map((s) => s.id);
      const activeSubmodules = nextOn
        ? Array.from(new Set([...state.activeSubmodules, ...modSubIds]))
        : state.activeSubmodules.filter((id) => !modSubIds.includes(id));

      await persistState({ preset: "custom", activeModules, activeSubmodules });
    },
    [persistState, state.activeModules, state.activeSubmodules]
  );

  const toggleSubmodule = useCallback(
    async (moduleId: StudioModuleId, submoduleId: string, enabled?: boolean) => {
      if (["mission", "config", "wiki"].includes(submoduleId)) return;
      const currentlyOn = state.activeSubmodules.includes(submoduleId) && state.activeModules.includes(moduleId);
      const nextOn = enabled ?? !currentlyOn;
      const activeModules = nextOn
        ? Array.from(new Set([...state.activeModules, moduleId]))
        : state.activeModules;
      const activeSubmodules = nextOn
        ? Array.from(new Set([...state.activeSubmodules, submoduleId]))
        : state.activeSubmodules.filter((id) => id !== submoduleId);

      await persistState({ preset: "custom", activeModules, activeSubmodules });
    },
    [persistState, state.activeModules, state.activeSubmodules]
  );

  const applyPreset = useCallback(async (presetId: StudioPresetId) => {
    const preset = STUDIO_PRESETS.find((p) => p.id === presetId);
    if (!preset) return;
    const next = sanitizeState({
      preset: preset.id,
      activeModules: [...preset.activeModules],
      activeSubmodules: [...preset.activeSubmodules],
    });
    setState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
    try {
      await fetch(`${API_URL}/api/studio/modules/preset`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ preset_id: presetId }),
      });
    } catch {
      // local state already applied
    }
  }, []);

  const activateRoute = useCallback(
    async (pathname: string) => {
      const match = findRouteModuleMatch(pathname);
      if (!match) return;
      const activeModules = Array.from(new Set([...state.activeModules, match.mod.id]));
      const activeSubmodules = Array.from(new Set([...state.activeSubmodules, match.sub.id]));
      await persistState({ preset: "custom", activeModules, activeSubmodules });
    },
    [persistState, state.activeModules, state.activeSubmodules]
  );

  const needsRobotPolling = useMemo(
    () => state.activeModules.includes("robot_ops") || state.activeModules.includes("spatial_twin"),
    [state.activeModules]
  );

  const value = useMemo<StudioModuleContextValue>(
    () => ({
      activePreset: state.preset,
      activeModules: state.activeModules,
      activeSubmodules: state.activeSubmodules,
      drawerOpen,
      setDrawerOpen,
      needsRobotPolling,
      isModuleActive,
      isSubmoduleActive,
      isRouteActive,
      getRouteModuleInfo: findRouteModuleMatch,
      toggleModule,
      toggleSubmodule,
      applyPreset,
      activateRoute,
    }),
    [
      state.preset,
      state.activeModules,
      state.activeSubmodules,
      drawerOpen,
      needsRobotPolling,
      isModuleActive,
      isSubmoduleActive,
      isRouteActive,
      toggleModule,
      toggleSubmodule,
      applyPreset,
      activateRoute,
    ]
  );

  return <StudioModuleContext.Provider value={value}>{children}</StudioModuleContext.Provider>;
}

export function useStudioModules(): StudioModuleContextValue {
  const ctx = useContext(StudioModuleContext);
  if (!ctx) {
    throw new Error("useStudioModules must be used within a StudioModuleProvider");
  }
  return ctx;
}
