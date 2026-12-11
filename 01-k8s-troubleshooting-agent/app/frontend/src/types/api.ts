// Shapes of the JSON the backend returns. Keep in sync with backend/app/models.

export interface HealthResponse {
  status: string;
  service: string;
}

// ---------- Diagnosis (AI result) ----------

export interface Issue {
  affected_resource: string;
  root_cause: string;
  explanation: string;
  fix: string;
  kubectl_commands: string[];
  prevention: string;
  confidence: number; // 0-100
  confidence_reasons: string[];
}

export interface Diagnosis {
  summary: string;
  issues: Issue[]; // most severe first
  overall_confidence: number;
}

// ---------- Evidence (only the fields the UI shows) ----------

export interface ProblemPod {
  name: string;
  namespace: string;
  status: string;
  restarts?: number;
}

export interface UnhealthyDeployment {
  name: string;
  namespace: string;
  issues?: string[];
}

export interface ServiceWithIssues {
  name: string;
  namespace: string;
  issues?: { type?: string; detail?: string }[];
}

export interface Investigation {
  namespace: string | null;
  pods: { total_pods?: number; problematic_pods?: ProblemPod[]; error?: string | null };
  logs: Record<string, unknown>;
  events: { total_warning_events?: number; error?: string | null };
  deployments: { total_deployments?: number; unhealthy_deployments?: UnhealthyDeployment[]; error?: string | null };
  network: { services_with_issues?: ServiceWithIssues[]; error?: string | null };
}

// Same JSON for POST /investigate and the final "diagnosis" SSE event
export interface InvestigateResponse {
  status: "success" | "partial";
  errors: Record<string, string>; // errors.ai = why the AI analysis failed
  diagnosis: Diagnosis | null;
  model_used: string | null;
  ai_skipped: boolean; // true = nothing unhealthy found, AI not called
  cluster: string | null; // kubeconfig context that was investigated
  investigation: Investigation;
  history_id?: number | null;
}

// ---------- Realtime progress (SSE "step" events) ----------

export type StepStatus = "pending" | "running" | "done" | "error" | "skipped";

export interface StepEvent {
  step: string;
  status: Exclude<StepStatus, "pending">;
  detail?: string;
}

// Beginner-friendly error from the backend (no stack traces)
export interface FriendlyError {
  code: string; // e.g. "cluster_unreachable", "kubeconfig_missing", "unknown_context", "kubectl_timeout"
  title: string;
  message: string;
  hints: string[];
  details?: string | null;
}

// Final SSE event when the investigation could not run
export interface FailedEvent extends FriendlyError {
  errors: Record<string, string>;
}

// ---------- Clusters (kubeconfig contexts) ----------

export interface Cluster {
  name: string;
  current: boolean;
}

export interface ClustersResponse {
  clusters: Cluster[];
  current: string | null;
}

// ---------- History ----------

export interface HistoryItem {
  id: number;
  timestamp: string;
  cluster: string;
  namespace: string | null;
  root_cause: string | null;
  confidence: number | null;
  status: "success" | "partial" | "failed";
  issue_count: number;
  model_used: string | null;
}
