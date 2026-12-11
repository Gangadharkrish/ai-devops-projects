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
  investigation: Investigation;
  history_id?: number | null;
}

// ---------- Realtime progress (SSE "step" events) ----------

export type StepStatus = "pending" | "running" | "done" | "error";

export interface StepEvent {
  step: string;
  status: Exclude<StepStatus, "pending">;
  detail?: string;
}

export interface FailedEvent {
  message: string;
  errors: Record<string, string>;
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
