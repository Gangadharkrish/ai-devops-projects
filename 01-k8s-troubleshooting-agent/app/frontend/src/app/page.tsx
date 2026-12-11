import { HistoryTable } from "@/components/HistoryTable";
import { InvestigationPanel } from "@/components/InvestigationPanel";
import { SystemStatus } from "@/components/SystemStatus";

export default function HomePage() {
  return (
    <main className="mx-auto max-w-5xl space-y-10 px-4 py-10 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">AI Kubernetes Agent</h1>
          <p className="mt-1 text-slate-400">Troubleshoot Kubernetes with AI</p>
        </div>
        <SystemStatus />
      </header>

      <InvestigationPanel />

      <section>
        <h2 className="mb-3 text-lg font-semibold">Recent Investigations</h2>
        <HistoryTable />
      </section>
    </main>
  );
}
