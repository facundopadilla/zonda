import { useQuery } from "@tanstack/react-query";
import { getCategories, getReport, getReports } from "../api/client";
import type { ReportsQuery } from "../api/types";

export function useReports(filters: ReportsQuery) {
  return useQuery({
    queryKey: ["reports", filters],
    queryFn: () => getReports(filters),
    refetchInterval: (query) => {
      if (document.hidden) return false;
      return query.state.data ? 20_000 : 20_000;
    },
    refetchIntervalInBackground: false,
  });
}

export function useReport(id: number | undefined) {
  return useQuery({
    queryKey: ["report", id],
    queryFn: () => getReport(id as number),
    enabled: id !== undefined,
  });
}

export function useCategories() {
  return useQuery({
    queryKey: ["categories"],
    queryFn: getCategories,
    staleTime: 60 * 60 * 1000,
  });
}
