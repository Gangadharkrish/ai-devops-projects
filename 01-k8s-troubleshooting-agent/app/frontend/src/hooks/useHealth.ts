import { useQuery } from "@tanstack/react-query";

import { getHealth } from "@/services/api";

// React Query handles loading/error state, caching and re-checking every 30s
export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: getHealth,
    refetchInterval: 30_000,
    retry: 1,
  });
}
