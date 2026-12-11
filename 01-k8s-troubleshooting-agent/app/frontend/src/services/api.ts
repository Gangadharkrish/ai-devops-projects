import axios from "axios";

import type { ClustersResponse, FriendlyError, HealthResponse, HistoryItem } from "@/types/api";

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

// The AI step can take 3-4 minutes (free models, fallbacks, retries)
export const INVESTIGATION_TIMEOUT_MS = 6 * 60 * 1000;

// One shared Axios instance so every request uses the same base URL and timeout
export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10_000,
});

export async function getHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>("/health");
  return data;
}

export async function getHistory(): Promise<HistoryItem[]> {
  const { data } = await api.get<HistoryItem[]>("/history");
  return data;
}

export async function getClusters(): Promise<ClustersResponse> {
  const { data } = await api.get<ClustersResponse>("/clusters");
  return data;
}

// A friendly error from an Axios failure: the backend's {title, message, hints} if it sent one
export function toFriendlyError(error: unknown): FriendlyError {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (detail && typeof detail === "object" && "title" in detail) return detail as FriendlyError;
    if (!error.response) {
      return {
        code: "backend_unreachable",
        title: "Cannot reach the backend",
        message: "The dashboard could not connect to the API.",
        hints: ["Check that the backend is running: docker compose ps", `It should answer on ${API_BASE_URL}/health`],
      };
    }
  }
  return { code: "unknown", title: "Something went wrong", message: "Please try again.", hints: [] };
}

// URL of the Server-Sent Events stream (opened with EventSource in useInvestigation)
export function investigationStreamUrl(namespace: string, cluster: string | null): string {
  const params = new URLSearchParams();
  if (namespace.trim()) params.set("namespace", namespace.trim());
  if (cluster) params.set("cluster", cluster);
  const query = params.toString();
  return `${API_BASE_URL}/investigate/stream${query ? `?${query}` : ""}`;
}
