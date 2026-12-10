import { InvestigateButton } from "@/components/InvestigateButton";
import { SystemStatus } from "@/components/SystemStatus";

export default function HomePage() {
  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <section className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-10 text-center shadow-xl">
        <h1 className="text-3xl font-bold tracking-tight">AI Kubernetes Agent</h1>
        <p className="mt-2 text-slate-400">Troubleshoot Kubernetes with AI</p>
        <div className="mt-8">
          <InvestigateButton />
        </div>
        <div className="mt-8 flex justify-center border-t border-slate-800 pt-6">
          <SystemStatus />
        </div>
      </section>
    </main>
  );
}
