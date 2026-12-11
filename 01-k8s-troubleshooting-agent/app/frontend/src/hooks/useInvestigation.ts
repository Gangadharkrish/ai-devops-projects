import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";

import { HISTORY_QUERY_KEY } from "@/hooks/useHistory";
import { INVESTIGATION_TIMEOUT_MS, investigationStreamUrl } from "@/services/api";
import type { FailedEvent, InvestigateResponse, StepEvent, StepStatus } from "@/types/api";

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
  const [error, setError] = useState<string | null>(null);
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
    (message: string) => {
      stop();
      setError(message);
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
    (namespace: string) => {
      stop();
      setPhase("running");
      setSteps(initialSteps());
      setResult(null);
      setError(null);

      const source = new EventSource(investigationStreamUrl(namespace));
      sourceRef.current = source;
      timerRef.current = setTimeout(
        () => fail(`The investigation took longer than ${INVESTIGATION_TIMEOUT_MS / 60000} minutes and was stopped.`),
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
          fail("The backend returned an empty response.");
          return;
        }
        setResult(data);
        setPhase("done");
        queryClient.invalidateQueries({ queryKey: HISTORY_QUERY_KEY });
      });

      source.addEventListener("failed", (event) => {
        const data = JSON.parse((event as MessageEvent).data) as FailedEvent;
        fail(data.message);
        queryClient.invalidateQueries({ queryKey: HISTORY_QUERY_KEY });
      });

      // Network problem, backend down, or the connection dropped before a result
      source.onerror = () => {
        if (sourceRef.current === source) {
          fail("Lost connection to the backend. Is it running on port 8000?");
        }
      };
    },
    [fail, queryClient, stop],
  );

  return { phase, steps, result, error, start, running: phase === "running" };
}
