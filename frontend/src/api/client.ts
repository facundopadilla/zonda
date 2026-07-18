import type {
  Category,
  CreateReportInput,
  FireHistoryQuery,
  FireHistoryResponse,
  FirmsHotspotsResponse,
  FirmsHours,
  FirmsStatus,
  GeocodeResult,
  LoginResponse,
  PoisResponse,
  PushSubscriptionInput,
  Report,
  ReportsQuery,
  Stats,
  UpdateReportInput,
} from "./types";

const BASE = "/api";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, init);
  if (!res.ok) {
    let message = res.statusText;
    try {
      const body = await res.json();
      message = body.detail ?? message;
    } catch {
      // ignore parse failure, keep statusText
    }
    throw new ApiError(res.status, message);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

function authHeaders(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

export function getHealth(): Promise<{ status: string }> {
  return request("/health");
}

export function getCategories(): Promise<Category[]> {
  return request("/categories");
}

export function getReports(query: ReportsQuery = {}): Promise<Report[]> {
  const params = new URLSearchParams();
  if (query.category) params.set("category", query.category);
  if (query.hours) params.set("hours", String(query.hours));
  if (query.status) params.set("status", query.status);
  if (query.limit) params.set("limit", String(query.limit));
  const qs = params.toString();
  return request(`/reports${qs ? `?${qs}` : ""}`);
}

export function getReport(id: number): Promise<Report> {
  return request(`/reports/${id}`);
}

export function createReport(input: CreateReportInput): Promise<Report> {
  const form = new FormData();
  form.set("category", input.category);
  form.set("latitude", String(input.latitude));
  form.set("longitude", String(input.longitude));
  form.set("severity", input.severity ?? "medium");
  if (input.description) form.set("description", input.description);
  if (input.address) form.set("address", input.address);
  if (input.photo) form.set("photo", input.photo, "report.jpg");
  return request("/reports", { method: "POST", body: form });
}

export function updateReport(
  id: number,
  input: UpdateReportInput,
  token: string,
): Promise<Report> {
  return request(`/reports/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify(input),
  });
}

export function deleteReport(id: number, token: string): Promise<void> {
  return request(`/reports/${id}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
}

export function confirmReport(id: number): Promise<{ confirmations: number }> {
  return request(`/reports/${id}/confirm`, { method: "POST" });
}

export function resolveReport(
  id: number,
): Promise<{ resolved_votes: number; status: string }> {
  return request(`/reports/${id}/resolve`, { method: "POST" });
}

export function getStats(): Promise<Stats> {
  return request("/stats");
}

export function adminLogin(
  username: string,
  password: string,
): Promise<LoginResponse> {
  return request("/admin/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
}

export async function exportReportsCsv(token: string): Promise<Blob> {
  const res = await fetch(`${BASE}/admin/reports.csv`, {
    headers: authHeaders(token),
  });
  if (!res.ok) throw new ApiError(res.status, res.statusText);
  return res.blob();
}

export function geocodeSearch(query: string): Promise<GeocodeResult[]> {
  return request(`/geocode/search?q=${encodeURIComponent(query)}`);
}

export function geocodeReverse(
  lat: number,
  lon: number,
): Promise<{ address: string | null }> {
  return request(`/geocode/reverse?lat=${lat}&lon=${lon}`);
}

export function getPushPublicKey(): Promise<{ key: string | null }> {
  return request("/push/public-key");
}

export function subscribePush(input: PushSubscriptionInput): Promise<void> {
  return request("/push/subscribe", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function unsubscribePush(endpoint: string): Promise<void> {
  return request("/push/subscribe", {
    method: "DELETE",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ endpoint }),
  });
}

export function uploadUrl(filename: string): string {
  return `${BASE}/uploads/${filename}`;
}

export function getFirmsStatus(): Promise<FirmsStatus> {
  return request("/firms/status");
}

export function getFirmsHotspots(
  hours: FirmsHours,
): Promise<FirmsHotspotsResponse> {
  return request(`/firms/hotspots?hours=${hours}`);
}

export function getPois(): Promise<PoisResponse> {
  return request("/pois");
}

export function getFireHistory(
  query: FireHistoryQuery = {},
): Promise<FireHistoryResponse> {
  const params = new URLSearchParams();
  if (query.before) params.set("before", query.before);
  if (query.limit) params.set("limit", String(query.limit));
  const qs = params.toString();
  return request(`/fire-history${qs ? `?${qs}` : ""}`);
}
