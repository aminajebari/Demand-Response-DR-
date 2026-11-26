// Formatting helpers and the validated chart palette.

const nf = (d: number) => new Intl.NumberFormat("en-GB", { maximumFractionDigits: d, minimumFractionDigits: d });

export const fmt = (v: number | null | undefined, digits = 1) => (v == null || Number.isNaN(v) ? "–" : nf(digits).format(v));
export const pct = (v: number | null | undefined, digits = 1) => (v == null ? "–" : `${fmt(v * 100, digits)} %`);
export const eur = (v: number | null | undefined, digits = 2) => (v == null ? "–" : `${fmt(v, digits)} €`);
export const hourLabel = (h: number) => `${String(h).padStart(2, "0")}:00`;
export const shortDate = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { weekday: "short", day: "2-digit", month: "short" });
export const titleCase = (s: string) => s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

/**
 * Chart colours – taken from the dataviz reference palette and checked with its
 * validator (light surface):
 *  - baseline vs post-DR (blue/green): all checks pass;
 *  - category triplet blue/orange/aqua: passes all-pairs (aqua < 3:1 contrast ->
 *    legends + tooltips + tables are always shown);
 *  - M&V triplet blue / magenta (dashed) / green: passes all-pairs.
 */
export const C = {
  baseline: "#257de0",
  after: "#008a17",
  estimate: "#ee7fac",
  muted: "#94a3b8",
  grid: "#e5e7eb",
  axis: "#6b7280",
  price: "#6a4ce2",
  // status (always with icon + label)
  good: "#0aac23",
  warning: "#fbb315",
  serious: "#f18a59",
  critical: "#dc3c3d",
};

export const CATEGORY_COLORS: Record<string, string> = {
  residential: "#257de0",
  commercial: "#f47230",
  industrial: "#00b894",
};

/** Fixed categorical order (never cycled) for segments – max 8. */
export const SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];

/** Sequential blue ramp (light -> dark) for heatmaps. */
export const BLUE_RAMP = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced", "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"];

export function rampColor(v: number, min: number, max: number) {
  const t = max > min ? (v - min) / (max - min) : 0;
  return BLUE_RAMP[Math.min(BLUE_RAMP.length - 1, Math.max(0, Math.round(t * (BLUE_RAMP.length - 1))))];
}

export const FEATURE_LABELS: Record<string, string> = {
  log_avg_kw: "Avg load (log)",
  log_max_kw: "Max load (log)",
  peak_offpeak_ratio: "Peak / off-peak",
  cv: "Variability (CV)",
  evening_share: "Evening share",
  daytime_share: "Daytime share",
  night_share: "Night share",
  weekend_ratio: "Weekend / weekday",
  flex_share: "Flexibility share",
};
