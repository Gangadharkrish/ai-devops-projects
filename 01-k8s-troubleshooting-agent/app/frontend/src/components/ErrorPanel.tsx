"use client";

import type { FriendlyError } from "@/types/api";

// A beginner-friendly error: what happened, and what to check. Raw details are folded away.
export function ErrorPanel({ error }: { error: FriendlyError }) {
  return (
    <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-5 text-red-100" role="alert">
      <p className="font-semibold">{error.title}</p>
      <p className="mt-1 text-sm text-red-200">{error.message}</p>
      {error.hints.length > 0 && (
        <>
          <p className="mt-3 text-sm font-medium text-red-200">Please verify:</p>
          <ul className="mt-1 list-inside list-disc text-sm text-red-200/90">
            {error.hints.map((hint) => (
              <li key={hint}>{hint}</li>
            ))}
          </ul>
        </>
      )}
      {error.details && (
        <details className="mt-3 text-xs text-red-300/70">
          <summary className="cursor-pointer">Technical details</summary>
          <p className="mt-1 break-words font-mono">{error.details}</p>
        </details>
      )}
    </div>
  );
}
