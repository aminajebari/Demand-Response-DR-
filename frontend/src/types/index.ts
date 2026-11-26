// Types mirroring the FastAPI responses (only the fields the UI uses).

export type Category = "residential" | "commercial" | "industrial";

export interface PeakWindow {
  window_start_hour: number;
  window_end_hour: number;
  window_mean_kw: number;
  peak_hour_of_day: number;
  system_peak_kw: number;
  system_peak_timestamp: string;
  p95_threshold_kw: number;
  hours_above_p95: number;
  top_peak_days: { date: string; peak_kw: number }[];
}

export interface Overview {
  synthetic_data: boolean;
  period_start: string;
  period_end: string;
  n_days: number;
  n_customers: number;
  customers_by_category: Record<string, number>;
  total_energy_mwh: number;
  energy_by_category_mwh: Record<string, number>;
  avg_daily_energy_mwh: number;
  system_peak_kw: number;
  system_peak_timestamp: string;
  average_load_kw: number;
  load_factor: number;
  peak_window: PeakWindow;
  portfolio_flex_kw: number;
  portfolio_flex_pct_of_peak: number;
  segmentation: { k: number; silhouette: number; run_id: number; created_at: string } | null;
  top_consumers: {
    customer_id: string; category: Category; segment: string | null; daily_kwh: number;
    max_kw: number; peak_kwh_share: number; flex_kw: number;
  }[];
}

export interface CustomerRow {
  id: string; category: Category; segment: string | null; daily_kwh: number; avg_kw: number;
  max_kw: number; peak_kwh_share: number; flex_kw: number; flex_share: number; consent_dr_programs: boolean;
}

export interface Customer {
  id: string; category: Category; contracted_power_kw: number; has_ev: boolean; has_ac: boolean;
  has_washing_machine: boolean; has_dishwasher: boolean; has_electric_water_heater: boolean;
  has_flexible_process: boolean; has_in_home_display: boolean; preferred_channel: string;
  consent_dr_programs: boolean;
}

export type Features = Record<string, number>;

export interface CustomerDetail {
  customer: Customer;
  features: Features;
  segment: { label: string; cluster_id: number; distance_to_centroid: number } | null;
}

export interface SegmentProfile {
  cluster_id: number; label: string; description: string; size: number;
  category_mix: Record<string, number>; avg_kw: number; avg_daily_kwh: number; avg_peak_kw: number;
  avg_peak_share: number; avg_flex_kw: number; avg_flex_share: number; total_flex_kw: number;
  centroid: Record<string, number>; centroid_z: Record<string, number>;
  distinguishing_features: { feature: string; z: number; direction: string }[];
}

export interface Segmentation {
  run_id: number; created_at: string; k: number; k_selection: string; silhouette: number;
  evaluation: { k: number; silhouette: number; davies_bouldin: number; calinski_harabasz: number; inertia: number; min_cluster_size: number }[];
  profiles: SegmentProfile[];
  features_used: string[];
  feature_descriptions: Record<string, string>;
  validation: { available: boolean; adjusted_rand_index_vs_archetype?: number; adjusted_rand_index_vs_category?: number; note?: string; reason?: string };
  assignments: {
    customer_id: string; cluster_id: number; segment: string; category: Category; distance: number;
    avg_kw: number; daily_kwh: number; max_kw: number; peak_kwh_share: number; evening_share: number;
    flex_kw: number; flex_share: number;
  }[];
}

export interface Recommendation {
  id: string; customer_id: string; rule: string;
  type: "load_shifting" | "energy_reduction" | "peak_staggering";
  title: string; problem: string; action: string; from_window: string; to_window: string | null;
  energy_shifted_kwh_day: number; energy_avoided_kwh_day: number;
  energy_shifted_kwh_month: number; energy_avoided_kwh_month: number;
  peak_reduction_kw: number; savings_month: number; co2_avoided_kg_month: number | null;
  confidence: "high" | "medium" | "low"; evidence: string[]; assumptions: string[]; explanation: string;
}

export interface RecommendationSet {
  customer_id: string; tariff_for_savings: string; window: string; n_days: number;
  recommendations: Recommendation[];
  summary: {
    count: number; energy_shifted_kwh_month: number; energy_avoided_kwh_month: number;
    peak_reduction_kw: number; savings_month: number; co2_avoided_kg_month: number | null;
    co2_note: string | null; window_kwh_day: number; note: string;
  };
}

export interface PortfolioRecommendations {
  total_customers: number;
  totals: { peak_reduction_kw: number; energy_shifted_kwh_month: number; energy_avoided_kwh_month: number; savings_month: number };
  items: {
    customer_id: string; segment: string | null; category: Category; n_recommendations: number;
    peak_reduction_kw: number; energy_shifted_kwh_month: number; energy_avoided_kwh_month: number;
    savings_month: number; top_action: string | null;
  }[];
  by_rule: Record<string, number>;
}

export interface BaselineResult {
  customer_id: string; date: string; method: string; days_used: string[]; adjustment_factor: number;
  hours: number[]; baseline: number[]; actual: number[];
  accuracy_in_peak_window: { bias_kwh: number; bias_pct: number | null; mae_kwh: number };
  note: string;
}

export interface CampaignOptions {
  objectives: Record<string, string>; mechanisms: Record<string, string>; segments: string[];
  available_dates: string[]; suggested_event_dates: string[]; suggested_window: PeakWindow;
  default_incentives: { ptr: number; cpp: number };
}

export interface SegmentResult {
  segment: string; targeted: number; participants: number; participation_rate: number;
  window_reduction_kwh: number; avg_reduction_kw_per_participant: number;
  energy_shifted_kwh: number; energy_avoided_kwh: number; customer_savings: number;
}

export interface BaselineAccuracy { date: string; bias_kwh: number; bias_pct: number | null; mae_kwh: number }

export interface CampaignResults {
  event_days: string[]; window: string; targeted: number; participants: number; participation_rate: number;
  total_baseline_kwh: number; total_after_kwh: number; peak_before_kw: number; peak_after_kw: number;
  peak_reduction_kw: number; peak_reduction_pct: number; window_energy_reduction_kwh: number;
  energy_avoided_kwh: number; energy_shifted_kwh: number; customer_savings_total: number; ptr_rebates_paid: number;
  segments: SegmentResult[];
  portfolio_profiles: { date: string; baseline: number[]; after: number[] }[];
  measurement: {
    method: string;
    participants_window_reduction_true_kwh: number;
    participants_window_reduction_measured_kwh: number;
    participants_window_reduction_measured_adjusted_kwh: number;
    adjustment_hours: number[] | null;
    baseline_accuracy_per_event: BaselineAccuracy[];
    adjusted_baseline_accuracy_per_event: BaselineAccuracy[];
    participant_profiles: { date: string; estimated_baseline: number[]; adjusted_baseline: number[]; counterfactual: number[]; after: number[] }[];
  };
  formulas: Record<string, string>;
  assumptions: string[];
  simulated: boolean;
}

export interface CampaignTarget {
  customer_id: string; segment: string; priority_score: number; expected_reduction_kw: number;
  participation_probability: number; channel: string; top_recommendation: string | null;
  participated: boolean | null; response_intensity: number | null;
  result: Record<string, number> | null;
}

export interface Campaign {
  id: number; name: string; objective: string; mechanism: string; incentive_value: number | null;
  target_segments: string[]; window: string; window_start_hour: number; window_end_hour: number;
  event_dates: string[]; max_customers: number; status: "draft" | "targeted" | "simulated";
  created_at: string; n_targets: number; expected_reduction_kw: number;
  headline: Record<string, number> | null;
  targets?: CampaignTarget[];
  results?: CampaignResults | null;
}

export interface Notification {
  id: number; campaign_id: number; customer_id: string; channel: string; title: string; message: string;
  created_at: string; is_read: boolean;
}

export interface TariffResult {
  tariff: "flat" | "tou" | "cpp" | "ptr" | "rtp"; name: string; mechanism: string;
  advantages: string[]; disadvantages: string[]; avg_price: number;
  price_curve_avg_day: number[]; price_curve_event_day: number[] | null;
  bill_before: number; bill_after: number; consumer_savings: number; consumer_savings_pct: number;
  ptr_rebate: number | null; ptr_rebate_without_response: number | null;
  energy_shifted_kwh: number; energy_reduced_kwh: number;
  load_avg_day_before: number[]; load_avg_day_after: number[];
  utility_procurement_cost_before: number; utility_procurement_cost_after: number; utility_cost_change: number;
  system_peak_before_kw: number; system_peak_after_kw: number; system_peak_reduction_pct: number;
  system_load_factor_before: number; system_load_factor_after: number; bill_after_vs_flat: number;
}

export interface TariffSimulation {
  scope: string; n_customers: number; event_dates: string[]; params: Record<string, Record<string, number>>;
  responsiveness: number; reduction_share: number; results: TariffResult[]; wholesale_avg_day: number[];
  benefit_views: Record<string, string>;
}

export interface DisplayData {
  customer_id: string; simulated_time: string; current_kw: number; typical_kw_this_hour: number;
  today_kwh_so_far: number; last_24h: { timestamp: string; kw: number }[];
  peak_warning: { active: boolean; starts_in_hours: number | null; window: string };
  recommendation: Recommendation | null; potential_savings_month: number;
  latest_campaign_message: Notification | null; segment: string | null;
}

export interface PortalSummary {
  customer: Customer; features: Features; segment: string | null; recommendations: RecommendationSet;
  tariffs: Pick<TariffResult, "tariff" | "name" | "bill_before" | "bill_after" | "consumer_savings" | "avg_price" | "price_curve_avg_day" | "advantages" | "disadvantages">[];
  campaign_history: { campaign_id: number; participated: boolean | null; savings: number | null; window_reduction_kwh: number | null }[];
}

export interface ChatAnswer { intent: string; answer: string; sources: string[]; suggestions: string[]; assistant: string }
