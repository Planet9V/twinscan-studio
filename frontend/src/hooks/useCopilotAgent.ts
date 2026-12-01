"use client";

import { useCallback, useEffect, useState } from "react";
import {
  addResearchedComponentToCanvas,
  chatWithMicrobitCopilot,
  getResearchModels,
  runProjectVisualReview,
  runProjectWebResearch,
  type CopilotToolStep,
  type DesignBlueprint,
  type HardwareResearchReport,
  type MicrobitAccessorySpec,
  type MicrobitProject,
  type PendingApprovalRequest,
  type ResearchModelOption,
  type ResearchedComponentSpec,
  type VisualCriticReport,
} from "@/lib/microbitApi";
import { grantJitLease, type JitLease } from "@/lib/policyApi";

interface UseCopilotAgentOptions {
  project: MicrobitProject | null;
  onProjectUpdated: (
    proj: MicrobitProject,
    notice: string,
    clientAction?: string | null,
    accessories?: MicrobitAccessorySpec[]
  ) => void;
  onSnapshotForUndo?: (proj: MicrobitProject) => void;
  onError: (msg: string) => void;
}

/** Headless container hook managing Co-Pilot chat, live web research, tool traces, visual critic & JIT approval leases. */
export function useCopilotAgent({
  project,
  onProjectUpdated,
  onSnapshotForUndo,
  onError,
}: UseCopilotAgentOptions) {
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [toolTrace, setToolTrace] = useState<CopilotToolStep[]>([]);
  const [pendingApproval, setPendingApproval] = useState<PendingApprovalRequest | null>(null);
  const [activeLease, setActiveLease] = useState<JitLease | null>(null);
  const [visualReport, setVisualReport] = useState<VisualCriticReport | null>(null);
  const [visualBusy, setVisualBusy] = useState(false);
  const [lastReplayMessage, setLastReplayMessage] = useState<string>("");
  const [researchModel, setResearchModel] = useState<string>("auto");
  const [researchModels, setResearchModels] = useState<ResearchModelOption[]>([]);
  const [researchReport, setResearchReport] = useState<HardwareResearchReport | null>(null);
  const [researchBusy, setResearchBusy] = useState(false);
  const [addingResearchedKey, setAddingResearchedKey] = useState<string | null>(null);
  const [pendingDesignBlueprint, setPendingDesignBlueprint] = useState<DesignBlueprint | null>(null);

  useEffect(() => {
    let active = true;
    void getResearchModels()
      .then((res) => {
        if (active && res.models?.length) setResearchModels(res.models);
      })
      .catch(() => {
        // use empty fallback until backend responds
      });
    return () => {
      active = false;
    };
  }, []);

  const sendMessage = useCallback(
    async (
      textOverride?: string,
      canvasContext?: {
        view_mode?: string;
        render_mode?: string;
        selected_attachment_id?: string | null;
      },
      leaseIdOverride?: string | null
    ) => {
      const msg = (textOverride ?? chatInput).trim();
      if (!msg || !project || chatBusy) return;
      onSnapshotForUndo?.(project);
      setChatInput("");
      setChatBusy(true);
      setLastReplayMessage(msg);
      try {
        const res = await chatWithMicrobitCopilot(
          project.id,
          msg,
          canvasContext,
          leaseIdOverride ?? activeLease?.lease_id,
          researchModel
        );
        if (res.tool_trace?.length) {
          setToolTrace(res.tool_trace);
        }
        if (res.pending_approvals?.length) {
          setPendingApproval(res.pending_approvals[0]);
        }
        if (res.research_report) {
          setResearchReport(res.research_report);
        }
        if (res.design_blueprint) {
          setPendingDesignBlueprint(res.design_blueprint);
        }
        onProjectUpdated(
          res.project,
          msg.startsWith("/")
            ? `CLI executed: ${msg}`
            : "AI Co-Pilot updated your 3D Twin, schematic wiring, CAD & code!",
          res.client_action,
          res.accessories
        );
      } catch (err) {
        onError(err instanceof Error ? err.message : "AI Co-Pilot turn failed.");
      } finally {
        setChatBusy(false);
      }
    },
    [chatInput, project, chatBusy, activeLease, researchModel, onSnapshotForUndo, onProjectUpdated, onError]
  );

  const runDirectResearch = useCallback(
    async (queryOverride?: string) => {
      const q = (queryOverride ?? chatInput).trim();
      if (!q || !project || researchBusy) return;
      if (!queryOverride) setChatInput("");
      setResearchBusy(true);
      try {
        const res = await runProjectWebResearch(project.id, {
          query: q,
          mode: "auto",
          research_model: researchModel,
          auto_add: false,
        });
        setResearchReport(res.report);
        onProjectUpdated(
          res.project,
          `Researched '${q}' via ${res.report.provider}:${res.report.model_used}`,
          null,
          res.accessories
        );
      } catch (err) {
        onError(err instanceof Error ? err.message : "Web research failed.");
      } finally {
        setResearchBusy(false);
      }
    },
    [chatInput, project, researchBusy, researchModel, onProjectUpdated, onError]
  );

  const addResearchedPart = useCallback(
    async (comp: ResearchedComponentSpec) => {
      if (!project || addingResearchedKey) return;
      onSnapshotForUndo?.(project);
      setAddingResearchedKey(comp.name);
      try {
        const res = await addResearchedComponentToCanvas(project.id, comp);
        if (!res.ok) {
          const reasons = (res.verdict?.reasons || []).join("; ") || "ERC check blocked placement.";
          onError(`Registered '${comp.name}' in library, but canvas wiring failed: ${reasons}`);
          onProjectUpdated(res.project, `Registered '${comp.name}' in Part Library.`, null, res.accessories);
          return;
        }
        onProjectUpdated(
          res.project,
          `Added & wired '${comp.name}' on ${res.attachment?.pin || comp.recommended_pin || "board"}!`,
          "refresh_cad",
          res.accessories
        );
      } catch (err) {
        onError(err instanceof Error ? err.message : "Failed adding researched part to canvas.");
      } finally {
        setAddingResearchedKey(null);
      }
    },
    [project, addingResearchedKey, onSnapshotForUndo, onProjectUpdated, onError]
  );

  const approvePendingLease = useCallback(
    async (reason: string, canvasContext?: { view_mode?: string; render_mode?: string; selected_attachment_id?: string | null }) => {
      if (!pendingApproval || !project) return;
      try {
        const granted = await grantJitLease({
          actor: "human_operator",
          scope: pendingApproval.scope,
          resource_id: pendingApproval.resource_id || project.id,
          reason: reason.trim() || pendingApproval.reason,
          ttl_seconds: pendingApproval.ttl_seconds || 600,
        });
        setActiveLease(granted.lease);
        const replayMsg = lastReplayMessage || `/${pendingApproval.tool.replace("request_", "")}`;
        setPendingApproval(null);
        await sendMessage(replayMsg, canvasContext, granted.lease.lease_id);
      } catch (err) {
        onError(err instanceof Error ? err.message : "Failed granting JIT approval lease.");
      }
    },
    [pendingApproval, project, lastReplayMessage, sendMessage, onError]
  );

  const runVisualReview = useCallback(
    async (canvasEl?: HTMLCanvasElement | null) => {
      if (!project || visualBusy) return;
      setVisualBusy(true);
      try {
        let dataUrl: string | null = null;
        if (canvasEl) {
          try {
            dataUrl = canvasEl.toDataURL("image/jpeg", 0.72);
          } catch {
            dataUrl = null;
          }
        }
        const rep = await runProjectVisualReview(project.id, dataUrl);
        setVisualReport(rep);
      } catch (err) {
        onError(err instanceof Error ? err.message : "Visual review failed.");
      } finally {
        setVisualBusy(false);
      }
    },
    [project, visualBusy, onError]
  );

  return {
    chatInput,
    setChatInput,
    chatBusy,
    toolTrace,
    setToolTrace,
    pendingApproval,
    setPendingApproval,
    activeLease,
    visualReport,
    setVisualReport,
    visualBusy,
    researchModel,
    setResearchModel,
    researchModels,
    researchReport,
    setResearchReport,
    researchBusy,
    addingResearchedKey,
    pendingDesignBlueprint,
    setPendingDesignBlueprint,
    sendMessage,
    runDirectResearch,
    addResearchedPart,
    approvePendingLease,
    runVisualReview,
  };
}
