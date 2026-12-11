"use client";

import { ErrorPanel } from "@/components/ErrorPanel";
import { useClusters } from "@/hooks/useClusters";
import { toFriendlyError } from "@/services/api";

interface Props {
  selected: string | null;
  disabled: boolean;
  onSelect: (cluster: string) => void; // select the cluster AND start investigating it
}

// Every Kubernetes cluster (kubeconfig context) on this machine. Click one to investigate it.
export function ClusterPicker({ selected, disabled, onSelect }: Props) {
  const { data, isLoading, isError, error } = useClusters();

  if (isLoading) return <p className="text-sm text-slate-400">Loading clusters from kubeconfig...</p>;
  if (isError) return <ErrorPanel error={toFriendlyError(error)} />;
  if (!data || data.clusters.length === 0) {
    return <p className="text-sm text-slate-400">No clusters found in your kubeconfig.</p>;
  }

  return (
    <div className="w-full">
      <p className="mb-2 text-sm text-slate-400">Clusters in your kubeconfig (click one to investigate it):</p>
      <div className="flex flex-wrap gap-2">
        {data.clusters.map((cluster) => {
          const isSelected = cluster.name === selected;
          return (
            <button
              key={cluster.name}
              type="button"
              disabled={disabled}
              onClick={() => onSelect(cluster.name)}
              className={`rounded-lg border px-4 py-2 text-left font-mono text-sm transition disabled:cursor-not-allowed disabled:opacity-60 ${
                isSelected
                  ? "border-blue-500 bg-blue-500/15 text-blue-100"
                  : "border-slate-700 bg-slate-950 text-slate-300 hover:border-slate-500"
              }`}
            >
              {cluster.name}
              {cluster.current && <span className="ml-2 font-sans text-xs text-slate-400">(current)</span>}
            </button>
          );
        })}
      </div>
    </div>
  );
}
