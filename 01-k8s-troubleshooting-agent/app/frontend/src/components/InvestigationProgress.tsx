"use client";

import { STEPS, type StepState } from "@/hooks/useInvestigation";

const ICONS: Record<StepState["status"], { icon: string; className: string }> = {
  pending: { icon: "○", className: "text-slate-600" },
  running: { icon: "◌", className: "animate-spin text-blue-400" },
  done: { icon: "✓", className: "text-emerald-400" },
  error: { icon: "✗", className: "text-red-400" },
  skipped: { icon: "–", className: "text-slate-500" },
};

export function InvestigationProgress({ steps }: { steps: Record<string, StepState> }) {
  return (
    <ol className="space-y-2">
      {STEPS.map((step) => {
        const state = steps[step] ?? { status: "pending" };
        const { icon, className } = ICONS[state.status];
        return (
          <li key={step} className="flex items-start gap-3">
            <span className={`inline-block w-4 text-center ${className}`} aria-hidden>
              {icon}
            </span>
            <span className={state.status === "pending" ? "text-slate-500" : "text-slate-200"}>
              {step}
              {state.detail && <span className="ml-2 text-sm text-slate-400">({state.detail})</span>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
