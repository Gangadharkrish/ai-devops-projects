"use client";

import { EvidenceSummary } from "@/components/EvidenceSummary";
import { RootCauseCard } from "@/components/RootCauseCard";
import type { InvestigateResponse } from "@/types/api";

// Turn the technical AI error into plain words (details are still shown below it)
function aiErrorHint(raw: string): string {
  if (/HTTP 401|HTTP 403|rejected the API key/i.test(raw)) return "OpenRouter rejected the API key. Check OPENROUTER_API_KEY.";
  if (/not set/i.test(raw)) return "AI is not configured: set OPENROUTER_API_KEY and OPENROUTER_MODEL.";
  if (/429/.test(raw)) return "The free AI models are busy right now (rate limited). Trying again in a minute usually works.";
  if (/timeout/i.test(raw)) return "The AI models took too long to answer. Try again in a minute.";
  return "The AI models could not produce a usable answer this time. Try again in a minute.";
}

export function DiagnosisView({ result }: { result: InvestigateResponse }) {
  const { diagnosis, errors } = result;
  const aiError = errors.ai;

  if (result.ai_skipped) {
    return (
      <div className="space-y-4">
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-6 text-center text-emerald-100">
          <p className="text-lg font-semibold">No critical Kubernetes issues detected.</p>
          <p className="mt-1 text-emerald-200">Cluster appears healthy.</p>
        </div>
        <EvidenceSummary investigation={result.investigation} />
      </div>
    );
  }
  const sectionErrors = Object.entries(errors).filter(([name]) => name !== "ai");

  return (
    <div className="space-y-4">
      {aiError && (
        <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-amber-200">
          <p className="font-semibold">The AI analysis did not finish this time.</p>
          <p className="mt-1">{aiErrorHint(aiError)}</p>
          <p className="mt-1">The Kubernetes evidence was still collected and is shown below.</p>
          <details className="mt-2 text-xs text-amber-300/80">
            <summary className="cursor-pointer">Technical details</summary>
            <p className="mt-1 break-words font-mono">{aiError}</p>
          </details>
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
