// Thin typed client for the FastAPI backend. All calls go to the same origin
// (/api) – proxied by Vite in development, served by FastAPI in production.
import type {
  BaselineResult, Campaign, CampaignOptions, ChatAnswer, CustomerDetail, CustomerRow, DisplayData,
  Notification, Overview, PortalSummary, PortfolioRecommendations, RecommendationSet, Segmentation,
  TariffSimulation,
} from "../types";

const BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? "/api";
const API_KEY = import.meta.env.VITE_API_KEY as string | undefined;

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (init.body && !(init.body instanceof FormData)) headers["Content-Type"] = "application/json";
  if (API_KEY && init.method && init.method !== "GET") headers["X-API-Key"] = API_KEY;
  const res = await fetch(`${BASE}${path}`, { ...init, headers: { ...headers, ...(init.headers ?? {}) } });
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
      else if (Array.isArray(body.detail)) msg = body.detail.map((d: { msg: string }) => d.msg).join("; ");
    } catch { /* not JSON */ }
    throw new ApiError(res.status, msg);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export type LoadGranularity = "hourly" | "daily" | "weekly_profile" | "average_day";
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Points = { granularity: string; unit: string; points: any[] };

export const api = {
  overview: () => request<Overview>("/analytics/overview"),
  systemLoad: (g: LoadGranularity) => request<Points>(`/analytics/system-load?granularity=${g}`),
  heatmap: (customerId?: string) =>
    request<{ dates: string[]; hours: number[]; values: number[][]; max: number; min: number; unit: string }>(
      `/analytics/heatmap${customerId ? `?customer_id=${encodeURIComponent(customerId)}` : ""}`),
  quality: () => request<{ report: Record<string, unknown> | null; integrity: Record<string, boolean>; source: string }>("/data/quality"),
  generate: (body: { n_customers: number; n_days: number; seed: number; start_date?: string }) =>
    post<{ status: string; quality_report: Record<string, unknown> }>("/data/generate", body),
  importCsv: (file: File) => {
    const fd = new FormData();
    fd.append("readings", file);
    return request<{ status: string; quality_report: Record<string, unknown> }>("/data/import", { method: "POST", body: fd });
  },
  customers: (params: Record<string, string | number | undefined> = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v !== undefined && v !== "" && q.set(k, String(v)));
    return request<{ total: number; items: CustomerRow[] }>(`/customers?${q}`);
  },
  customer: (id: string) => request<CustomerDetail>(`/customers/${encodeURIComponent(id)}`),
  consumption: (id: string, g: "hourly" | "daily" | "average_day") => request<Points>(
    `/customers/${encodeURIComponent(id)}/consumption?granularity=${g}`),
  segmentation: () => request<Segmentation>("/segmentation/latest"),
  runSegmentation: (body: { k?: number | null; k_min?: number; k_max?: number }) =>
    post<Segmentation>("/segmentation/run", body),
  recommendations: (id: string, tariff: "flat" | "tou" = "tou") =>
    request<RecommendationSet>(`/recommendations/${encodeURIComponent(id)}?tariff=${tariff}`),
  portfolioRecommendations: (segment?: string) => request<PortfolioRecommendations>(
    `/recommendations?limit=1000${segment ? `&segment=${encodeURIComponent(segment)}` : ""}`),
  baseline: (id: string, day: string, method: string, adjust: boolean) => request<BaselineResult>(
    `/baseline/${encodeURIComponent(id)}?day=${day}&method=${method}&adjust=${adjust}`),
  campaignOptions: () => request<CampaignOptions>("/campaigns/options"),
  campaigns: () => request<Campaign[]>("/campaigns"),
  campaign: (id: number) => request<Campaign>(`/campaigns/${id}`),
  createCampaign: (body: unknown) => post<Campaign>("/campaigns", body),
  simulateCampaign: (id: number) => post<Campaign>(`/campaigns/${id}/simulate`),
  deleteCampaign: (id: number) => request<void>(`/campaigns/${id}`, { method: "DELETE" }),
  campaignNotifications: (id: number) => request<Notification[]>(`/campaigns/${id}/notifications`),
  tariffs: () => request<{ defaults: Record<string, Record<string, number>>; disclaimer: string }>("/tariffs"),
  simulateTariffs: (body: unknown) => post<TariffSimulation>("/tariffs/simulate", body),
  impact: (campaignId?: number) => request<{
    available: boolean; message?: string; campaign?: Campaign; results?: import("../types").CampaignResults;
    campaigns: Campaign[];
  }>(`/impact${campaignId ? `?campaign_id=${campaignId}` : ""}`),
  display: (id: string, hour: number) => request<DisplayData>(`/portal/${encodeURIComponent(id)}/display?hour=${hour}`),
  portalSummary: (id: string) => request<PortalSummary>(`/portal/${encodeURIComponent(id)}/summary`),
  portalNotifications: (id: string) => request<Notification[]>(`/portal/${encodeURIComponent(id)}/notifications`),
  chat: (id: string, question: string) => post<ChatAnswer>(`/portal/${encodeURIComponent(id)}/chat`, { question }),
  systemInfo: () => request<Record<string, unknown>>("/system/info"),
};
