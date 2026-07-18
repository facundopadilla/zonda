import { ApiError, createReport } from "../api/client";
import type { CreateReportInput, Severity } from "../api/types";

const STORAGE_KEY = "zonda:offline-queue";

interface QueuedReport {
  id: string;
  category: string;
  latitude: number;
  longitude: number;
  severity: Severity;
  description?: string;
  address?: string;
  photoDataUrl?: string;
  createdAt: string;
}

let flushing = false;

function readQueue(): QueuedReport[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as QueuedReport[]) : [];
  } catch {
    return [];
  }
}

function writeQueue(queue: QueuedReport[]): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(queue));
}

export function getQueueLength(): number {
  return readQueue().length;
}

async function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

function dataUrlToBlob(dataUrl: string): Blob {
  const [meta, base64] = dataUrl.split(",");
  const mime = meta.match(/data:(.*);base64/)?.[1] ?? "image/jpeg";
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return new Blob([bytes], { type: mime });
}

/** Persists a failed report submission so it can be retried automatically. */
export async function enqueueReport(input: CreateReportInput): Promise<void> {
  const queue = readQueue();
  const photoDataUrl =
    input.photo instanceof Blob ? await blobToDataUrl(input.photo) : undefined;

  queue.push({
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    category: input.category,
    latitude: input.latitude,
    longitude: input.longitude,
    severity: input.severity ?? "medium",
    description: input.description,
    address: input.address,
    photoDataUrl,
    createdAt: new Date().toISOString(),
  });
  writeQueue(queue);
}

/**
 * Attempts to send every queued report. Guards against overlapping calls
 * (e.g. an "online" event firing while a previous flush is still running).
 */
export async function flushQueue(): Promise<{ sent: number; failed: number }> {
  if (flushing) return { sent: 0, failed: 0 };
  flushing = true;
  try {
    const queue = readQueue();
    if (queue.length === 0) return { sent: 0, failed: 0 };

    const remaining: QueuedReport[] = [];
    let sent = 0;

    for (const item of queue) {
      try {
        await createReport({
          category: item.category,
          latitude: item.latitude,
          longitude: item.longitude,
          severity: item.severity,
          description: item.description,
          address: item.address,
          photo: item.photoDataUrl ? dataUrlToBlob(item.photoDataUrl) : null,
        });
        sent += 1;
      } catch (err) {
        // Permanent failures (4xx other than 429 "too many requests") will
        // never succeed on retry — e.g. a 409 anti-spam conflict or a 422
        // validation error. Drop them instead of retrying forever on every
        // future online event / app open. Network errors and 5xx/429 are
        // transient, so keep those queued.
        const isPermanentFailure =
          err instanceof ApiError && err.status >= 400 && err.status < 500 && err.status !== 429;
        if (!isPermanentFailure) {
          remaining.push(item);
        }
      }
    }

    writeQueue(remaining);
    return { sent, failed: remaining.length };
  } finally {
    flushing = false;
  }
}
