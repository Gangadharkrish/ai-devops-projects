"use client";

import type { Investigation } from "@/types/api";

// What the investigation found, without AI. Shown always, and most useful when the AI failed.
export function EvidenceSummary({ investigation }: { investigation: Investigation }) {
  const pods = investigation.pods.problematic_pods ?? [];
  const deployments = investigation.deployments.unhealthy_deployments ?? [];
  const services = investigation.network.services_with_issues ?? [];
  const warnings = investigation.events.total_warning_events ?? 0;

  return (
    <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-5 text-sm">
      <h3 className="font-semibold text-slate-200">Evidence collected</h3>
      <div className="grid gap-3 sm:grid-cols-4">
        <Stat label="Failing pods" value={`${pods.length} / ${investigation.pods.total_pods ?? 0}`} />
        <Stat label="Unhealthy deployments" value={String(deployments.length)} />
        <Stat label="Services with problems" value={String(services.length)} />
        <Stat label="Warning events" value={String(warnings)} />
      </div>

      {pods.length > 0 && (
        <List title="Failing pods">
          {pods.map((pod) => (
            <li key={`${pod.namespace}/${pod.name}`}>
              <span className="font-mono">{pod.namespace}/{pod.name}</span>{" "}
              <span className="text-red-300">{pod.status}</span>
              {pod.restarts ? <span className="text-slate-400"> · {pod.restarts} restarts</span> : null}
            </li>
          ))}
        </List>
      )}
      {services.length > 0 && (
        <List title="Services with problems">
          {services.map((svc) => (
            <li key={`${svc.namespace}/${svc.name}`}>
              <span className="font-mono">{svc.namespace}/{svc.name}</span>{" "}
              <span className="text-amber-300">{svc.issues?.map((i) => i.detail ?? i.type).join("; ")}</span>
            </li>
          ))}
        </List>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-slate-950 p-3">
      <div className="text-xs text-slate-400">{label}</div>
      <div className="mt-1 text-lg font-semibold text-slate-100">{value}</div>
    </div>
  );
}

function List({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">{title}</h4>
      <ul className="space-y-1 text-slate-200">{children}</ul>
    </div>
  );
}
