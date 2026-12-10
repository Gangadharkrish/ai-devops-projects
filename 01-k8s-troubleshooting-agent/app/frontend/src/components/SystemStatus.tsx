"use client";

import { useHealth } from "@/hooks/useHealth";

export function SystemStatus() {
  const { data, isLoading, isError } = useHealth();

  let label = "Checking...";
  let dot = "bg-slate-400";
  if (isError) {
    label = "Backend unreachable";
    dot = "bg-red-500";
  } else if (data?.status === "healthy") {
    label = "Ready";
    dot = "bg-emerald-500";
  } else if (!isLoading) {
    label = "Unknown";
    dot = "bg-amber-500";
  }

  return (
    <p className="flex items-center gap-2 text-sm text-slate-400">
      <span className={`h-2.5 w-2.5 rounded-full ${dot}`} aria-hidden />
      System Status: <span className="font-medium text-slate-200">{label}</span>
    </p>
  );
}
