import axios from "axios";

import type { HealthResponse } from "@/types/api";

// One shared Axios instance so every request uses the same base URL and timeout
export const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000",
  timeout: 10_000,
});

export async function getHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>("/health");
  return data;
}
