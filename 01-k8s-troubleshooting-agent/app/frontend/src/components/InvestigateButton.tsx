"use client";

export function InvestigateButton({ onClick, running }: { onClick: () => void; running: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={running}
      className="rounded-lg bg-blue-600 px-6 py-3 font-semibold text-white shadow transition hover:bg-blue-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-400 disabled:cursor-not-allowed disabled:bg-blue-900 disabled:text-blue-300"
    >
      {running ? "Investigating..." : "Investigate Cluster"}
    </button>
  );
}
