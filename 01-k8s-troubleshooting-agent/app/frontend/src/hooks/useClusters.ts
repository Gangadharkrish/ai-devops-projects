import { useQuery } from "@tanstack/react-query";

import { getClusters } from "@/services/api";

// The kubeconfig contexts the backend can investigate
export function useClusters() {
  return useQuery({ queryKey: ["clusters"], queryFn: getClusters, retry: 1 });
}
