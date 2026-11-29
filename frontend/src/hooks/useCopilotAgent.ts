"use client";

import { useCallback, useState } from "react";
import {
  chatWithMicrobitCopilot,
  runProjectVisualReview,
  type CopilotToolStep,
  type MicrobitProject,
  type PendingApprovalRequest,
  type VisualCriticReport,
} from "@/lib/microbitApi";
import { grantJitLease, type JitLease } from "@/lib/policyApi";

interface UseCopilotAgentOptions {
  project: MicrobitProject | null;
  onProjectUpdated: (proj: MicrobitProject, notice: string, clientAction?: string | null) => void;
  onSnapshotForUndo?: (proj: MicrobitProject) => void;
  onError: (msg: string) => void;
}

/** Headless container hook managing Co-Pilot chat, tool traces, visual critic & JIT approval leases. */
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
          leaseIdOverride ?? activeLease?.lease_id
        );
        if (res.tool_trace?.length) {
          setToolTrace(res.tool_trace);
        }
        if (res.pending_approvals?.length) {
          setPendingApproval(res.pending_approvals[0]);
        }
        onProjectUpdated(
          res.project,
          msg.startsWith("/")
            ? `CLI executed: ${msg}`
            : "AI Co-Pilot updated your 3D Twin, schematic wiring, CAD & code!",
          res.client_action
        );
      } catch (err) {
        onError(err instanceof Error ? err.message : "AI Co-Pilot turn failed.");
      } finally {
        setChatBusy(false);
      }
    },
    [chatInput, project, chatBusy, activeLease, onSnapshotForUndo, onProjectUpdated, onError]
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
    sendMessage,
    approvePendingLease,
    runVisualReview,
  };
}
