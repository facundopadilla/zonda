import { useCallback, useEffect, useState } from "react";
import { flushQueue, getQueueLength } from "../utils/offlineQueue";

/**
 * Tracks online/offline status and drives automatic retry of queued report
 * submissions when connectivity returns or the app is opened while online.
 */
export function useOfflineQueue(onFlushed?: (sent: number) => void) {
  const [isOnline, setIsOnline] = useState(navigator.onLine);
  const [queueLength, setQueueLength] = useState(getQueueLength);

  const runFlush = useCallback(async () => {
    if (!navigator.onLine) return;
    const { sent } = await flushQueue();
    setQueueLength(getQueueLength());
    if (sent > 0) onFlushed?.(sent);
  }, [onFlushed]);

  useEffect(() => {
    const handleOnline = () => {
      setIsOnline(true);
      void runFlush();
    };
    const handleOffline = () => setIsOnline(false);

    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    void runFlush();

    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return { isOnline, queueLength, refreshQueueLength: () => setQueueLength(getQueueLength()) };
}
