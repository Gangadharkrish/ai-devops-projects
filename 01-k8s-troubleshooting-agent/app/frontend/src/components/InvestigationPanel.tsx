"use client";

import { useState } from "react";

import { DiagnosisView } from "@/components/DiagnosisView";
import { InvestigateButton } from "@/components/InvestigateButton";
import { InvestigationProgress } from "@/components/InvestigationProgress";
import { useInvestigation } from "@/hooks/useInvestigation";

export function InvestigationPanel() {
  const [namespace, setNamespace] = useState("demo");
  const { phase, steps, result, error, start, running } = useInvestigation();

  return (
    <div className="space-y-8">
      <section className="flex flex-col items-center gap-4 rounded-2xl border border-slate-800 bg-slate-900 p-8">
        <label className="flex items-center gap-2 text-sm text-slate-400">
          Namespace
          <input
            value={namespace}
            onChange={(e) => setNamespace(e.target.value.toLowerCase())}
            disabled={running}
            placeholder="all namespaces"
            className="w-44 rounded-md border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-slate-100 placeholder:text-slate-600 focus:border-blue-500 focus:outline-none"
          />
        </label>
        <InvestigateButton onClick={() => start(namespace)} running={running} />
        {running && (
          <p className="text-sm text-slate-400">The AI step can take a few minutes with free models. Keep this tab open.</p>
        )}
      </section>

      {phase !== "idle" && (
        <section>
          <h2 className="mb-3 text-lg font-semibold">Investigation Status</h2>
          <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
            <InvestigationProgress steps={steps} />
          </div>
        </section>
      )}

      {error && (
        <p className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-red-200" role="alert">
          {error}
        </p>
      )}

      {result && (
        <section>
          <h2 className="mb-3 text-lg font-semibold">Diagnosis</h2>
          <DiagnosisView result={result} />
        </section>
      )}
    </div>
  );
}
