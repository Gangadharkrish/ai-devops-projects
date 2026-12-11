import { useQuery } from "@tanstack/react-query";

import { getHistory } from "@/services/api";

export const HISTORY_QUERY_KEY = ["history"];

export function useHistory() {
  return useQuery({ queryKey: HISTORY_QUERY_KEY, queryFn: getHistory, retry: 1 });
}
