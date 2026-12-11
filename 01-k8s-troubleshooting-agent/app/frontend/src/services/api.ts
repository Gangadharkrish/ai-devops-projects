import axios from "axios";

import type { HealthResponse, HistoryItem } from "@/types/api";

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

// URL of the Server-Sent Events stream (opened with EventSource in useInvestigation)
export function investigationStreamUrl(namespace: string): string {
  const params = new URLSearchParams();
  if (namespace.trim()) params.set("namespace", namespace.trim());
  const query = params.toString();
  return `${API_BASE_URL}/investigate/stream${query ? `?${query}` : ""}`;
}
