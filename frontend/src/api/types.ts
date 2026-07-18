export type Severity = "low" | "medium" | "high" | "critical";

export type ReportStatus = "pending" | "verified" | "resolved" | "dismissed";

export interface Category {
  slug: string;
  name: string;
  icon: string;
  color: string;
}

export interface Report {
  id: number;
  category: string;
  description: string | null;
  severity: Severity;
  latitude: number;
  longitude: number;
  address: string | null;
  photo_url: string | null;
  status: ReportStatus;
  confirmations: number;
  resolved_votes: number;
  created_at: string;
  updated_at: string;
}

export interface ReportsQuery {
  category?: string;
  hours?: 1 | 24;
  status?: ReportStatus;
  limit?: number;
}

export interface CreateReportInput {
  category: string;
  latitude: number;
  longitude: number;
  severity?: Severity;
  description?: string;
  address?: string;
  photo?: File | Blob | null;
}

export interface UpdateReportInput {
  description?: string;
  severity?: Severity;
  status?: ReportStatus;
  category?: string;
}

export interface Stats {
  total: number;
  last_24h: number;
  by_category: Record<string, number>;
  by_status: Record<string, number>;
}

export interface GeocodeResult {
  display_name: string;
  lat: number;
  lon: number;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
}

export interface PushSubscriptionInput {
  subscription: {
    endpoint: string;
    keys: { p256dh: string; auth: string };
  };
  lat: number;
  lon: number;
  radius_km: number;
  categories: string[];
}

export type FirmsConfidence = "low" | "nominal" | "high";

export interface FirmsStatus {
  enabled: boolean;
}

export interface FirmsHotspot {
  id: string;
  latitude: number;
  longitude: number;
  frp: number | null;
  brightness: number | null;
  confidence: FirmsConfidence;
  acquired_at: string;
  satellite: string;
  daynight: "D" | "N";
}

export interface FirmsHotspotsResponse {
  updated_at: string;
  hotspots: FirmsHotspot[];
}

export type FirmsHours = 24 | 48 | 72;

export type PoiKind = "bomberos" | "policia" | "veterinarias";

export interface Poi {
  id: string;
  kind: PoiKind;
  name: string;
  latitude: number;
  longitude: number;
  address: string | null;
  phone: string | null;
}

export interface PoisResponse {
  updated_at: string;
  pois: Poi[];
}

export type FireHistoryEventKind =
  | "firms_new"
  | "firms_extinguished"
  | "citizen_new"
  | "citizen_resolved";

export interface FireHistoryFire {
  latitude: number;
  longitude: number;
  frp: number | null;
  confidence: FirmsConfidence;
}

export interface FireHistoryReport {
  id: number;
  category: string;
  severity: Severity;
  address: string | null;
  latitude: number;
  longitude: number;
}

export interface FireHistoryEvent {
  occurred_at: string;
  kind: FireHistoryEventKind;
  /** Present only for firms_* kinds: number of fires in the batch. */
  count?: number;
  /** firms_* only. */
  fires?: FireHistoryFire[];
  /** citizen_* only. */
  report?: FireHistoryReport;
}

export interface FireHistoryQuery {
  before?: string;
  limit?: number;
}

export interface FireHistoryResponse {
  events: FireHistoryEvent[];
  next_before: string | null;
}
