"use client";

import { useState } from "react";

import type { Issue } from "@/types/api";

function confidenceColor(value: number): string {
  if (value >= 80) return "bg-emerald-500/15 text-emerald-300";
  if (value >= 50) return "bg-amber-500/15 text-amber-300";
  return "bg-red-500/15 text-red-300";
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-400">{label}</h4>
      <div className="mt-1 text-slate-200">{children}</div>
    </div>
  );
}

function CommandBlock({ commands }: { commands: string[] }) {
  const [copied, setCopied] = useState(false);
  const text = commands.join("\n");
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard not available: the user can still select the text
    }
  }
  return (
    <div className="relative">
      <pre className="overflow-x-auto rounded-lg bg-slate-950 p-3 pr-16 font-mono text-sm text-emerald-300">{text}</pre>
      <button
        type="button"
        onClick={copy}
        className="absolute right-2 top-2 rounded border border-slate-700 px-2 py-0.5 text-xs text-slate-300 hover:bg-slate-800"
      >
        {copied ? "Copied" : "Copy"}
      </button>
    </div>
  );
}

export function RootCauseCard({ issue, index }: { issue: Issue; index: number }) {
  return (
    <article className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-5">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm text-slate-400">
          #{index + 1} · <span className="font-mono text-slate-300">{issue.affected_resource || "Unknown resource"}</span>
        </span>
        <span className={`rounded-full px-3 py-1 text-sm font-semibold ${confidenceColor(issue.confidence)}`}>
          Confidence: {issue.confidence}%
        </span>
      </header>

      <Field label="Root Cause">
        <p className="text-lg font-semibold text-white">{issue.root_cause}</p>
      </Field>
      {issue.explanation && (
        <Field label="Explanation">
          <p>{issue.explanation}</p>
        </Field>
      )}
      <Field label="Suggested Fix">
        <p>{issue.fix}</p>
      </Field>
      {issue.kubectl_commands.length > 0 && (
        <Field label="kubectl Command">
          <CommandBlock commands={issue.kubectl_commands} />
        </Field>
      )}
      {issue.prevention && (
        <Field label="Prevention">
          <p className="text-slate-300">{issue.prevention}</p>
        </Field>
      )}
      {issue.confidence_reasons.length > 0 && (
        <Field label="Why this confidence">
          <ul className="list-inside list-disc text-sm text-slate-300">
            {issue.confidence_reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </Field>
      )}
    </article>
  );
}
