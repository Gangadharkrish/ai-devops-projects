"use client";

import { useHistory } from "@/hooks/useHistory";
import type { HistoryItem } from "@/types/api";

const STATUS_STYLE: Record<HistoryItem["status"], string> = {
  success: "text-emerald-300",
  partial: "text-amber-300",
  failed: "text-red-300",
};

export function HistoryTable() {
  const { data, isLoading, isError } = useHistory();

  if (isLoading) return <p className="text-sm text-slate-400">Loading history...</p>;
  if (isError) return <p className="text-sm text-red-300">Could not load investigation history.</p>;
  if (!data || data.length === 0) return <p className="text-sm text-slate-400">No investigations yet.</p>;

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-800">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-900 text-xs uppercase tracking-wide text-slate-400">
          <tr>
            <th className="px-4 py-2">Time</th>
            <th className="px-4 py-2">Cluster</th>
            <th className="px-4 py-2">Namespace</th>
            <th className="px-4 py-2">Top root cause</th>
            <th className="px-4 py-2">Issues</th>
            <th className="px-4 py-2">Confidence</th>
            <th className="px-4 py-2">Status</th>
            <th className="px-4 py-2">Model</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {data.map((row) => (
            <tr key={row.id} className="align-top">
              <td className="whitespace-nowrap px-4 py-2 text-slate-400">{new Date(row.timestamp).toLocaleString()}</td>
              <td className="px-4 py-2 font-mono text-slate-300">{row.cluster}</td>
              <td className="px-4 py-2 font-mono text-slate-300">{row.namespace ?? "all"}</td>
              <td className="px-4 py-2 text-slate-200">{row.root_cause ?? "—"}</td>
              <td className="px-4 py-2 text-slate-300">{row.issue_count}</td>
              <td className="px-4 py-2 text-slate-300">{row.confidence != null ? `${row.confidence}%` : "—"}</td>
              <td className={`px-4 py-2 font-medium ${STATUS_STYLE[row.status]}`}>{row.status}</td>
              <td className="px-4 py-2 font-mono text-xs text-slate-400">{row.model_used ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
