import { useInfiniteQuery } from "@tanstack/react-query";
import { getFireHistory } from "../api/client";
import type { FireHistoryResponse } from "../api/types";

const REFETCH_MS = 60_000;

/**
 * Paginated fire history feed, loaded newest-first. Only fetches while the
 * history sheet is open (`enabled`), and polls every 60s while open and the
 * tab is visible, mirroring the FIRMS hotspot polling pattern.
 */
export function useFireHistory(enabled: boolean) {
  return useInfiniteQuery({
    queryKey: ["fire-history"],
    queryFn: ({ pageParam }) => getFireHistory({ before: pageParam }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last: FireHistoryResponse) =>
      last.next_before ?? undefined,
    enabled,
    refetchInterval: () => (enabled && !document.hidden ? REFETCH_MS : false),
    refetchIntervalInBackground: false,
  });
}
