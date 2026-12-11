"use client";

import { useState } from "react";

import { ClusterPicker } from "@/components/ClusterPicker";
import { DiagnosisView } from "@/components/DiagnosisView";
import { ErrorPanel } from "@/components/ErrorPanel";
import { InvestigateButton } from "@/components/InvestigateButton";
import { InvestigationProgress } from "@/components/InvestigationProgress";
import { useClusters } from "@/hooks/useClusters";
import { useInvestigation } from "@/hooks/useInvestigation";

export function InvestigationPanel() {
  const [namespace, setNamespace] = useState("demo");
  const [chosen, setChosen] = useState<string | null>(null);
  const { data: clusters } = useClusters();
  const { phase, steps, result, error, start, running } = useInvestigation();

  // Until the user picks one, use kubectl's current context
  const selected = chosen ?? clusters?.current ?? null;

  function investigate(cluster: string | null) {
    if (cluster) setChosen(cluster);
    start(namespace, cluster);
  }

  return (
    <div className="space-y-8">
      <section className="flex flex-col items-center gap-5 rounded-2xl border border-slate-800 bg-slate-900 p-8">
        <ClusterPicker selected={selected} disabled={running} onSelect={investigate} />
        <label className="flex items-center gap-2 self-start text-sm text-slate-400">
          Namespace
          <input
            value={namespace}
            onChange={(e) => setNamespace(e.target.value.toLowerCase())}
            disabled={running}
            placeholder="all namespaces"
            className="w-44 rounded-md border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-slate-100 placeholder:text-slate-600 focus:border-blue-500 focus:outline-none"
          />
        </label>
        <InvestigateButton onClick={() => investigate(selected)} running={running} />
        {running && (
          <div className="text-center">
            <p className="font-medium text-blue-300">Investigating Kubernetes Cluster{selected ? ` ${selected}` : ""}...</p>
            <p className="mt-1 text-sm text-slate-400">The AI step can take a few minutes with free models. Keep this tab open.</p>
          </div>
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

      {error && <ErrorPanel error={error} />}

      {result && (
        <section>
          <h2 className="mb-3 text-lg font-semibold">
            Diagnosis
            {result.cluster && <span className="ml-2 font-mono text-sm font-normal text-slate-400">{result.cluster}</span>}
          </h2>
          <DiagnosisView result={result} />
        </section>
      )}
    </div>
  );
}
