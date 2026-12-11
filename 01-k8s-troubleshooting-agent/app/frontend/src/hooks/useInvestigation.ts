import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";

import { HISTORY_QUERY_KEY } from "@/hooks/useHistory";
import { INVESTIGATION_TIMEOUT_MS, investigationStreamUrl } from "@/services/api";
import type { FailedEvent, FriendlyError, InvestigateResponse, StepEvent, StepStatus } from "@/types/api";

// Same order as the backend (app/services/stream_service.py)
export const STEPS = [
  "Checking Pods",
  "Reading Logs",
  "Analyzing Events",
  "Inspecting Deployments",
  "Checking Networking",
  "AI Reasoning",
  "Root Cause Found",
] as const;

export interface StepState {
  status: StepStatus;
  detail?: string;
}

type Phase = "idle" | "running" | "done" | "error";

const initialSteps = (): Record<string, StepState> =>
  Object.fromEntries(STEPS.map((step) => [step, { status: "pending" as StepStatus }]));

/**
 * Runs one investigation over Server-Sent Events.
 * The browser's EventSource receives "step" events (progress), then a final
 * "diagnosis" (result) or "failed" (could not run) event.
 */
export function useInvestigation() {
  const queryClient = useQueryClient();
  const [phase, setPhase] = useState<Phase>("idle");
  const [steps, setSteps] = useState<Record<string, StepState>>(initialSteps);
  const [result, setResult] = useState<InvestigateResponse | null>(null);
  const [error, setError] = useState<FriendlyError | null>(null);
  const sourceRef = useRef<EventSource | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const stop = useCallback(() => {
    sourceRef.current?.close(); // close = no automatic reconnect (that would start a new investigation)
    sourceRef.current = null;
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = null;
  }, []);

  useEffect(() => stop, [stop]); // close the stream if the page is left

  const fail = useCallback(
    (friendly: FriendlyError) => {
      stop();
      setError(friendly);
      setPhase("error");
      // Mark the step that was running as failed
      setSteps((prev) =>
        Object.fromEntries(
          Object.entries(prev).map(([step, s]) => [step, s.status === "running" ? { ...s, status: "error" } : s]),
        ),
      );
    },
    [stop],
  );

  const start = useCallback(
    (namespace: string, cluster: string | null) => {
      stop();
      setPhase("running");
      setSteps(initialSteps());
      setResult(null);
      setError(null);

      const source = new EventSource(investigationStreamUrl(namespace, cluster));
      sourceRef.current = source;
      timerRef.current = setTimeout(
        () =>
          fail({
            code: "timeout",
            title: "The investigation took too long",
            message: `No result after ${INVESTIGATION_TIMEOUT_MS / 60000} minutes, so it was stopped.`,
            hints: ["Free AI models are sometimes very slow or busy: try again in a few minutes"],
          }),
        INVESTIGATION_TIMEOUT_MS,
      );

      source.addEventListener("step", (event) => {
        const data = JSON.parse((event as MessageEvent).data) as StepEvent;
        setSteps((prev) => ({ ...prev, [data.step]: { status: data.status, detail: data.detail } }));
      });

      source.addEventListener("diagnosis", (event) => {
        stop();
        let data: InvestigateResponse | null = null;
        try {
          data = JSON.parse((event as MessageEvent).data) as InvestigateResponse;
        } catch {
          // handled below
        }
        if (!data || !data.investigation) {
          fail({
            code: "empty_response",
            title: "Empty response",
            message: "The backend finished but returned no result.",
            hints: ["Try again", "Check the backend logs: docker compose logs backend"],
          });
          return;
        }
        setResult(data);
        setPhase("done");
        queryClient.invalidateQueries({ queryKey: HISTORY_QUERY_KEY });
      });

      source.addEventListener("failed", (event) => {
        const data = JSON.parse((event as MessageEvent).data) as FailedEvent;
        fail(data);
        queryClient.invalidateQueries({ queryKey: HISTORY_QUERY_KEY });
      });

      // Network problem, backend down, or the connection dropped before a result
      source.onerror = () => {
        if (sourceRef.current === source) {
          fail({
            code: "connection_lost",
            title: "Lost connection to the backend",
            message: "The live connection to the API closed before the investigation finished.",
            hints: ["Check that the backend is running: docker compose ps", "Then click Investigate again"],
          });
        }
      };
    },
    [fail, queryClient, stop],
  );

  return { phase, steps, result, error, start, running: phase === "running" };
}
