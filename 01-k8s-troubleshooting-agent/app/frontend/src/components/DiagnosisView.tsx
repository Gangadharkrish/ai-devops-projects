"use client";

import { EvidenceSummary } from "@/components/EvidenceSummary";
import { RootCauseCard } from "@/components/RootCauseCard";
import type { InvestigateResponse } from "@/types/api";

export function DiagnosisView({ result }: { result: InvestigateResponse }) {
  const { diagnosis, errors } = result;
  const aiError = errors.ai;
  const sectionErrors = Object.entries(errors).filter(([name]) => name !== "ai");

  return (
    <div className="space-y-4">
      {aiError && (
        <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-amber-200">
          <p className="font-semibold">The AI analysis did not finish this time.</p>
          <p className="mt-1">
            The Kubernetes evidence was still collected and is shown below. Free AI models are often busy, so trying
            again in a minute usually works.
          </p>
          <p className="mt-2 text-amber-300/80">Details: {aiError}</p>
        </div>
      )}

      {sectionErrors.length > 0 && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-200">
          <p className="font-semibold">Some evidence could not be collected:</p>
          <ul className="mt-1 list-inside list-disc">
            {sectionErrors.map(([name, message]) => (
              <li key={name}>
                {name}: {message}
              </li>
            ))}
          </ul>
        </div>
      )}

      {diagnosis && (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold text-slate-200">Summary</h3>
            <span className="text-sm text-slate-400">
              Overall confidence {diagnosis.overall_confidence}%{result.model_used && ` · model ${result.model_used}`}
            </span>
          </div>
          <p className="mt-2 text-slate-300">{diagnosis.summary}</p>
        </div>
      )}

      {diagnosis && diagnosis.issues.length === 0 && (
        <p className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 text-emerald-200">
          No problems found in this namespace.
        </p>
      )}

      {diagnosis?.issues.map((issue, index) => (
        <RootCauseCard key={`${issue.affected_resource}-${index}`} issue={issue} index={index} />
      ))}

      <EvidenceSummary investigation={result.investigation} />
    </div>
  );
}
