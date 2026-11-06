import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { axios } from "helper/axios";
import { useLocalStorage as getLocalStorage } from "hooks/useLocalStorage";

export const measurementLabels = { abw_g: "Average weight (g)", feed_given_kg: "Feed (kg)", biomass_kg: "Biomass (kg)",
  survival_rate: "Survival (%)", do_mg_l: "Dissolved oxygen (mg/L)", temperature_c: "Temperature (°C)" };
export const measurementStatuses = ["unknown", "measured", "estimated", "interpolated", "calculated"] as const;
export type MeasurementStatus = typeof measurementStatuses[number];

export type Cell = { value: string | number | null; formula?: string; error?: boolean };
export type Source = { id: string; name: string; kind: string; source_key: string; content_hash: string;
  tables: { name: string; row_count: number; preview: Cell[][] }[] };
export type Mapping = { sheet: string; header_row: number; columns: Record<string, string>; scales: Record<string, number>;
  decimal_separator: string; timezone: string; evidence_kind: string; acknowledge_cached_formulas: boolean;
  measurement_statuses?: Record<string, MeasurementStatus>; status_columns?: Record<string, string>; feed_basis?: "unknown" | "daily" | "cumulative" };
export type Snapshot = { id: string; name: string; source_id: string; content_hash: string; row_count: number; mapping: Mapping;
  cycle_ids?: string[]; created_at: string };
export type Run = { id: string; snapshot_id: string; kind?: "forecast" | "rsi" | "code_rsi"; status: string; question: string; target: string; error: string; attempts: number };
export type AgentVersion = { id: string; run_id: string; genome_hash: string; parent_hash: string;
  arm: string; generation: number; status: string; created_at: string; artifact_kind?: "configuration" | "code" };
export type Workspace = { sources: Source[]; snapshots: Snapshot[]; runs: Run[];
  agents?: AgentVersion[];
  reviews?: CycleReviewSummary[];
  comparisons?: CycleComparisonSummary[];
  references: { id: string; title: string; url: string; note: string; kind: string }[];
  capabilities: { anthropic: boolean; google_sheets: boolean; columns: string[] } };
export type Preview = { accepted_rows: number; blocked: boolean; errors: { cell: string; reason: string }[];
  warnings: { cell: string; reason: string }[]; changes: { added: number; changed: number; deleted: number }; records: Record<string, unknown>[] };
export type CycleReviewRequest = { snapshot_id: string; cycle_id: string; start_day?: number; end_day?: number; measured_only: boolean };
export type ReviewMeasurement = { value: number | null; status: MeasurementStatus; source: string | null;
  original: string | number | null; formula: string | null; status_source: string | null; included: boolean };
export type ReviewObservation = { record_id: string; doc: number; day_source: string | null; abw_g: ReviewMeasurement; feed_given_kg: ReviewMeasurement };
type MeasurementSummary = { mapped: boolean; recorded_count: number; used_count: number; missing_rows: number; statuses: Record<MeasurementStatus, number> };
export type CycleReviewSummary = { id: string; snapshot_id: string; cycle_id: string; snapshot_name: string;
  period: { start_day: number; end_day: number }; measured_only: boolean; content_hash: string; created_at: string };
export type CycleReviewDetail = CycleReviewSummary & { request: CycleReviewRequest;
  provenance: { snapshot_hash: string; source_name: string; evidence_kind: string; source_hashes: Record<string, string> };
  result: { version: string; cycle_id: string; measured_only: boolean; period: CycleReviewSummary["period"];
    coverage: { recorded_days: number; expected_days: number; missing_days: number; source_cells: string[] };
    weight: MeasurementSummary & { change_g: number | null; elapsed_days: number | null; average_daily_change_g: number | null;
      first: (ReviewMeasurement & { doc: number }) | null; last: (ReviewMeasurement & { doc: number }) | null;
      intervals: { from_day: number; to_day: number; elapsed_days: number; change_g: number; average_daily_change_g: number; source_cells: string[] }[] };
    feed: MeasurementSummary & { basis: string; total_kg: number | null; complete_daily_coverage: boolean; source_cells: string[] };
    observations: ReviewObservation[]; limitations: string[]; import_warnings: { cell: string; reason: string }[];
  } };
export type CycleComparisonRequest = { left_snapshot_id: string; right_snapshot_id: string; left_cycle_id: string; right_cycle_id: string;
  start_day?: number; end_day?: number; measured_only: boolean };
export type CycleComparisonSummary = { id: string; left_snapshot_id: string; right_snapshot_id: string; left_cycle_id: string; right_cycle_id: string;
  left_snapshot_name: string; right_snapshot_name: string; period: { start_day: number; end_day: number };
  measured_only: boolean; content_hash: string; created_at: string };
export type CycleComparisonDetail = CycleComparisonSummary & { request: CycleComparisonRequest; provenance: Record<string, unknown>;
  left_review: CycleReviewDetail; right_review: CycleReviewDetail;
  result: { version: string; period: CycleComparisonSummary["period"]; measured_only: boolean;
    weight: { matched_days: number; first_day: number | null; last_day: number | null; elapsed_days: number | null;
      left_change_g: number | null; right_change_g: number | null; difference_in_change_g: number | null;
      left_average_daily_change_g: number | null; right_average_daily_change_g: number | null;
      difference_in_average_daily_change_g: number | null; last_difference_g: number | null; left_unmatched_days: number; right_unmatched_days: number };
    paired_weights: { doc: number; left: ReviewMeasurement & { record_id: string; day_source: string | null };
      right: ReviewMeasurement & { record_id: string; day_source: string | null }; difference_g: number }[];
    feed: { comparable: boolean; difference_kg: number | null; reason: string }; limitations: string[];
  } };
export type RunDetail = Run & { request: Record<string, unknown>; provenance: Record<string, unknown>;
  progress: Record<string, unknown>[]; result: {
    scope?: string; final_test?: Record<string, { loss: number; task_count: number; tasks: { task_id: string; mae: number; count: number }[] }>;
    benchmark?: { families: string[] };
    beats_seed?: boolean; beats_controls?: boolean; recursion_advantage_observed?: boolean;
    generations_completed?: number; stop_reason?: string;
    selected_agents?: Record<string, { id: string; genome: Record<string, unknown> }>;
    archive?: { id: string; parent_id: string; arm: string; generation: number; accepted: boolean;
      selection: { loss: number }; changes: Record<string, unknown>; decision: { reason: string } }[];
    trajectory?: { generation: number; arm: string; champion_id: string; selection_loss: number; candidate_slots: number }[];
    budget?: { matched_candidate_slots: boolean; comparison: string;
      arms: Record<string, { candidate_slots: number; policy_evaluations: number; proposal_calls: number }> };
    split?: { tasks: Record<string, string[]>; excluded_cycles: { cycle_id: string; reason: string }[] };
    provider_usage?: Record<string, unknown>[];
    evaluation_evidence?: { mode: "measured_only" | "recorded_series"; warning: string; biological_validation: boolean;
      target_status_counts: Record<string, Record<string, number>>; history_status_counts: Record<string, Record<string, number>> };
    baseline_test?: { mae: number; rmse: number; count: number };
    selected_test?: { mae: number; rmse: number; count: number; predictions: Record<string, unknown>[] };
    selected_policy?: Record<string, unknown>; fresh_holdout?: boolean; claim?: string;
    candidates?: { id: string; generation: number; policy: { method: string; window: number; damping: number };
      development_mae: number; selection_mae: number; accepted_on_selection: boolean }[];
    uncertainty?: { radius: number; observed_test_coverage: number; warning: string };
  } };

// Scope cached private research to the authenticated identity; backend still verifies ownership.
function scope() {
  const token = getLocalStorage().get("authentication");
  try {
    const part = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(part.padEnd(Math.ceil(part.length / 4) * 4, "="))).data.id;
  } catch {
    return "local-session";
  }
}

export const researchApi = {
  get: <T,>(path: string) => axios.get(`/research${path}`).then((r: any) => r.payload as T),
  post: <T,>(path: string, data?: unknown) => axios.post(`/research${path}`, data).then((r: any) => r.payload as T),
  upload: (file: File) => {
    const data = new FormData();
    data.append("file", file);
    return axios.post("/research/sources/excel", data, { headers: { "Content-Type": "multipart/form-data" } })
      .then((r: any) => r.payload as Source);
  },
};

export function useResearchWorkspace() {
  return useQuery({ queryKey: ["research", scope(), "workspace"], queryFn: () => researchApi.get<Workspace>("/workspace"),
    refetchInterval: (query) => query.state.data?.runs.some((run) => ["queued", "running"].includes(run.status)) ? 2500 : false });
}

export function useResearchRun(id: string) {
  return useQuery({ queryKey: ["research", scope(), "run", id], queryFn: () => researchApi.get<RunDetail>(`/runs/${id}`), enabled: !!id,
    refetchInterval: (query) => ["queued", "running"].includes(query.state.data?.status) ? 1500 : false });
}

export function useCycleReview(id: string) {
  return useQuery({ queryKey: ["research", scope(), "review", id], queryFn: () => researchApi.get<CycleReviewDetail>(`/reviews/${id}`), enabled: !!id });
}

export function useCycleComparison(id: string) {
  return useQuery({ queryKey: ["research", scope(), "comparison", id],
    queryFn: () => researchApi.get<CycleComparisonDetail>(`/comparisons/${id}`), enabled: !!id });
}

export function useResearchAction<T, V>(action: (value: V) => Promise<T>) {
  const client = useQueryClient();
  return useMutation({ mutationFn: action, onSuccess: () => client.invalidateQueries({ queryKey: ["research"] }) });
}

export function errorText(error: unknown) {
  const value = error as { response?: { data?: { detail?: unknown; message?: string } }; message?: string };
  const detail = value?.response?.data?.detail;
  return typeof detail === "string" ? detail : value?.response?.data?.message || value?.message || "The request could not be completed.";
}

export function exportJson(name: string, data: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${name}.json`;
  link.click();
  URL.revokeObjectURL(url);
}
