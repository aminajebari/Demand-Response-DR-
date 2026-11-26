import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { AppRoutes } from "../App";
import { NAV } from "../components/Layout";
import { Segmented } from "../components/ui";
import { validateCampaign } from "../pages/Campaigns";
import { useState } from "react";

const overview = {
  synthetic_data: true, period_start: "2026-07-01T00:00:00", period_end: "2026-07-30T23:00:00", n_days: 30,
  n_customers: 100, customers_by_category: { residential: 72, commercial: 18, industrial: 10 },
  total_energy_mwh: 380.6, energy_by_category_mwh: { residential: 47.8, commercial: 124.5, industrial: 208.3 },
  avg_daily_energy_mwh: 12.69, system_peak_kw: 931, system_peak_timestamp: "2026-07-29T17:00:00",
  average_load_kw: 529, load_factor: 0.568,
  peak_window: { window_start_hour: 17, window_end_hour: 21, window_mean_kw: 741, peak_hour_of_day: 19, system_peak_kw: 931,
    system_peak_timestamp: "2026-07-29T17:00:00", p95_threshold_kw: 869, hours_above_p95: 36,
    top_peak_days: [{ date: "2026-07-29", peak_kw: 931 }] },
  portfolio_flex_kw: 119, portfolio_flex_pct_of_peak: 12.8, segmentation: { k: 6, silhouette: 0.453, run_id: 1, created_at: "" },
  top_consumers: [{ customer_id: "C016", category: "industrial", segment: "Continuous baseload consumers", daily_kwh: 950, max_kw: 46.8, peak_kwh_share: 0.21, flex_kw: 1.3 }],
};

function mockFetch(routes: Record<string, unknown>, status = 200) {
  return vi.fn(async (url: string, _init?: RequestInit) => {
    const key = Object.keys(routes).find((k) => url.includes(k));
    if (!key) return new Response(JSON.stringify({ detail: "Not Found" }), { status: 404 });
    return new Response(JSON.stringify(routes[key]), { status, headers: { "Content-Type": "application/json" } });
  });
}

describe("dashboard", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", mockFetch({
      "/analytics/overview": overview,
      "/analytics/system-load": { granularity: "average_day", unit: "kW", points: [{ hour: 0, weekday_residential: 30 }] },
    }));
  });
  afterEach(() => vi.unstubAllGlobals());

  it("renders the navigation with the 9 required sections", async () => {
    render(<MemoryRouter><AppRoutes /></MemoryRouter>);
    const nav = await screen.findByRole("navigation", { name: /main navigation/i });
    for (const item of NAV) expect(within(nav).getByText(item.label)).toBeInTheDocument();
    expect(NAV).toHaveLength(9);
  });

  it("loads and displays overview KPIs from the API", async () => {
    render(<MemoryRouter><AppRoutes /></MemoryRouter>);
    expect(await screen.findByText("Portfolio overview")).toBeInTheDocument();
    expect(screen.getAllByText("380.6").length).toBeGreaterThan(0);
    expect(screen.getAllByText("931").length).toBeGreaterThan(0);
    expect(screen.getByText("C016")).toBeInTheDocument();
    expect(screen.getAllByText(/synthetic/i).length).toBeGreaterThan(0);
  });

  it("shows an error state when the API fails", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ detail: "No dataset loaded" }), { status: 409 })));
    render(<MemoryRouter><AppRoutes /></MemoryRouter>);
    expect(await screen.findByRole("alert")).toHaveTextContent("No dataset loaded");
    expect(screen.getByRole("button", { name: /retry/i })).toBeInTheDocument();
  });
});

describe("campaign form validation", () => {
  const valid = { name: "Heat wave", target_segments: ["A"], event_dates: ["2026-07-21"], window_start_hour: 17, window_end_hour: 21, max_customers: 40 };
  it("accepts a valid campaign", () => expect(validateCampaign(valid)).toEqual({}));
  it("rejects missing name, segments and dates", () => {
    const e = validateCampaign({ ...valid, name: " ", target_segments: [], event_dates: [] });
    expect(Object.keys(e).sort()).toEqual(["event_dates", "name", "target_segments"]);
  });
  it("rejects inverted or too long windows and bad sizes", () => {
    expect(validateCampaign({ ...valid, window_start_hour: 21, window_end_hour: 17 }).window).toMatch(/end after/);
    expect(validateCampaign({ ...valid, window_start_hour: 8, window_end_hour: 20 }).window).toMatch(/8 hours/);
    expect(validateCampaign({ ...valid, max_customers: 0 }).max_customers).toBeDefined();
  });
});

describe("interactive controls", () => {
  it("segmented control switches selection", async () => {
    function Harness() {
      const [v, setV] = useState<"a" | "b">("a");
      return <><Segmented label="Mode" value={v} onChange={setV} options={[{ value: "a", label: "Alpha" }, { value: "b", label: "Beta" }]} /><span>value={v}</span></>;
    }
    render(<Harness />);
    expect(screen.getByRole("radio", { name: "Alpha" })).toHaveAttribute("aria-checked", "true");
    await userEvent.click(screen.getByRole("radio", { name: "Beta" }));
    expect(screen.getByRole("radio", { name: "Beta" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText("value=b")).toBeInTheDocument();
  });

  it("chat assistant sends a question and shows the deterministic answer", async () => {
    const fetchMock = mockFetch({
      "/chat": { intent: "what_is_dr", answer: "Demand Response (DR) means adjusting when electricity is used.", sources: ["IEA (2016)"], suggestions: [], assistant: "rule-based" },
      "/customers": { total: 0, items: [] },
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<MemoryRouter initialEntries={["/portal?customer=C002&tab=chat"]}><AppRoutes /></MemoryRouter>);
    const input = await screen.findByLabelText("Your question");
    await userEvent.type(input, "What is Demand Response?");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(screen.getByText(/adjusting when electricity is used/)).toBeInTheDocument());
    const call = fetchMock.mock.calls.find(([u]) => String(u).includes("/chat"))!;
    expect(JSON.parse((call[1] as RequestInit).body as string)).toEqual({ question: "What is Demand Response?" });
    vi.unstubAllGlobals();
  });
});
