"use client";

import { useState } from "react";

export function InvestigateButton() {
  const [message, setMessage] = useState<string | null>(null);

  // Placeholder: the real investigation API call is added in a later prompt
  function handleClick() {
    setMessage("Investigation engine is not implemented yet.");
  }

  return (
    <div className="flex flex-col items-center gap-3">
      <button
        type="button"
        onClick={handleClick}
        className="rounded-lg bg-blue-600 px-6 py-3 font-semibold text-white shadow transition hover:bg-blue-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-400"
      >
        Investigate Cluster
      </button>
      {message && <p className="text-sm text-slate-400">{message}</p>}
    </div>
  );
}
