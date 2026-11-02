import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ResearchWorkspace from "features/research";
import { CycleComparisonDetail, CycleReviewDetail, exportJson, Snapshot, Workspace } from "features/research/api";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("helper/axios", () => ({ axios: api }));
vi.mock("features/research/api", async (original) => ({ ...await original<typeof import("features/research/api")>(), exportJson: vi.fn() }));

const snapshots: Snapshot[] = [
  { id: "left-v1", name: "A6", source_id: "source-a6", content_hash: "a6abcdef123456", row_count: 2, cycle_ids: ["a6"], created_at: "2026-10-18T00:00:00Z",
    mapping: { sheet: "A6", header_row: 1, columns: { cycle_id: "A", doc: "B", abw_g: "C", feed_given_kg: "D" }, scales: {}, decimal_separator: ".",
      timezone: "Asia/Jakarta", evidence_kind: "owner_observation", acknowledge_cached_formulas: false, feed_basis: "daily" } },
  { id: "right-v1", name: "A8", source_id: "source-a8", content_hash: "a8abcdef123456", row_count: 2, cycle_ids: ["a8"], created_at: "2026-10-18T00:00:00Z",
    mapping: { sheet: "A8", header_row: 1, columns: { cycle_id: "A", doc: "B", abw_g: "C" }, scales: {}, decimal_separator: ".",
      timezone: "Asia/Jakarta", evidence_kind: "owner_observation", acknowledge_cached_formulas: false } },
];
const statuses = { measured: 0, estimated: 0, interpolated: 0, calculated: 0, unknown: 2 };
const point = (value: number | null, source: string) => ({ value, source, original: value, formula: null,
  status: "unknown" as const, included: value !== null, status_source: null });

function review(snapshot: Snapshot): CycleReviewDetail {
  const last = snapshot.id === "left-v1" ? 0.6 : 0.9;
  const feedMapped = snapshot.id === "left-v1";
  const source = (column: string, row: number) => `'${snapshot.name}'!${column}${row}`;
  return { id: `review-${snapshot.id}`, snapshot_id: snapshot.id, cycle_id: snapshot.cycle_ids![0], snapshot_name: snapshot.name,
    period: { start_day: 1, end_day: 4 }, measured_only: false, content_hash: `hash-${snapshot.id}`, created_at: "2026-10-18T00:00:00Z",
    request: { snapshot_id: snapshot.id, cycle_id: snapshot.cycle_ids![0], measured_only: false },
    provenance: { snapshot_hash: snapshot.content_hash, source_name: `${snapshot.name}.xlsx`, source_hashes: {}, evidence_kind: "owner_observation" },
    result: { version: "cycle-review-v1", cycle_id: snapshot.cycle_ids![0], period: { start_day: 1, end_day: 4 }, measured_only: false,
      coverage: { recorded_days: 2, expected_days: 4, missing_days: 2, source_cells: [source("B", 2), source("B", 3)] },
      weight: { mapped: true, recorded_count: 2, used_count: 2, missing_rows: 0, statuses, change_g: last, elapsed_days: 3,
        average_daily_change_g: last / 3, first: { ...point(0, source("C", 2)), doc: 1 }, last: { ...point(last, source("C", 3)), doc: 4 }, intervals: [] },
      feed: { mapped: feedMapped, recorded_count: feedMapped ? 2 : 0, used_count: feedMapped ? 2 : 0, missing_rows: feedMapped ? 0 : 2,
        statuses: { ...statuses, unknown: feedMapped ? 2 : 0 }, total_kg: feedMapped ? 0 : null,
        basis: snapshot.mapping.feed_basis || "unknown", complete_daily_coverage: false, source_cells: feedMapped ? [source("D", 2), source("D", 3)] : [] },
      observations: [
        { record_id: `${snapshot.id}:1`, doc: 1, day_source: source("B", 2), abw_g: point(0, source("C", 2)),
          feed_given_kg: point(feedMapped ? 0 : null, source("D", 2)) },
        { record_id: `${snapshot.id}:4`, doc: 4, day_source: source("B", 3), abw_g: point(last, source("C", 3)),
          feed_given_kg: point(feedMapped ? 0 : null, source("D", 3)) },
      ], limitations: ["Measurement history is unknown."], import_warnings: [],
    } };
}

function savedComparison(): CycleComparisonDetail {
  const left = review(snapshots[0]), right = review(snapshots[1]);
  return { id: "comparison-old", left_snapshot_id: left.snapshot_id, right_snapshot_id: right.snapshot_id,
    left_cycle_id: left.cycle_id, right_cycle_id: right.cycle_id, left_snapshot_name: left.snapshot_name, right_snapshot_name: right.snapshot_name,
    period: { start_day: 1, end_day: 4 }, measured_only: false, content_hash: "comparison-hash", created_at: "2026-10-18T00:00:00Z",
    request: { left_snapshot_id: left.snapshot_id, right_snapshot_id: right.snapshot_id,
      left_cycle_id: left.cycle_id, right_cycle_id: right.cycle_id, measured_only: false },
    provenance: {}, left_review: left, right_review: right,
    result: { version: "cycle-comparison-v1", period: { start_day: 1, end_day: 4 }, measured_only: false,
      weight: { matched_days: 2, first_day: 1, last_day: 4, elapsed_days: 3, left_change_g: 0.6, right_change_g: 0.9, difference_in_change_g: 0.3,
        left_average_daily_change_g: 0.2, right_average_daily_change_g: 0.3, difference_in_average_daily_change_g: 0.1,
        last_difference_g: 0.3, left_unmatched_days: 0, right_unmatched_days: 0 },
      paired_weights: left.result.observations.map((row, index) => ({ doc: row.doc,
        left: { ...row.abw_g, record_id: row.record_id, day_source: row.day_source },
        right: { ...right.result.observations[index].abw_g, record_id: right.result.observations[index].record_id,
          day_source: right.result.observations[index].day_source }, difference_g: index ? 0.3 : 0 })),
      feed: { comparable: false, difference_kg: null, reason: "Both sides need declared daily feed with complete period coverage." },
      limitations: ["Unknown measurement history supports descriptive comparisons only.", "The comparison does not establish causes or biological performance."],
    } };
}

let workspace: Workspace;
let comparison: CycleComparisonDetail;
function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  render(<QueryClientProvider client={client}><ResearchWorkspace /></QueryClientProvider>);
}
async function openComparisons(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole("tab", { name: /Cycle comparisons/ }));
}

beforeEach(() => {
  comparison = savedComparison();
  workspace = { sources: [], snapshots, runs: [], references: [], reviews: [], comparisons: [],
    capabilities: { google_sheets: false, anthropic: false, columns: [] } };
  api.get.mockReset(); api.post.mockReset(); vi.mocked(exportJson).mockClear();
  api.get.mockImplementation(async (path: string) => ({ payload: path.includes("/comparisons/") ? comparison : workspace }));
  api.post.mockImplementation(async () => { workspace.comparisons = [comparison]; return { payload: comparison }; });
});

describe("Cycle comparisons", () => {
  it("requests the default overlap and displays signed differences, unknown history and source evidence", async () => {
    const user = userEvent.setup(); mount(); await openComparisons(user);
    await user.click(screen.getByRole("button", { name: "Compare cycles" }));
    expect(await screen.findByText("Saved cycle comparison")).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/research/comparisons", {
      left_snapshot_id: "left-v1", right_snapshot_id: "right-v1", left_cycle_id: "a6", right_cycle_id: "a8", measured_only: false,
    });
    expect(screen.getByText(/Every difference is right minus left/)).toBeInTheDocument();
    const changes = within(screen.getByRole("table", { name: "Matched cycle weight changes" }));
    expect(within(changes.getByRole("row", { name: /Endpoint change/ })).getAllByRole("cell").map((cell) => cell.textContent))
      .toEqual(["Endpoint change (g)", "0.6", "0.9", "0.3"]);
    const pairs = within(screen.getByRole("table", { name: "Shared cycle weights" }));
    expect(pairs.getByText("'A6'!C2")).toBeInTheDocument(); expect(pairs.getByText("'A8'!C3")).toBeInTheDocument();
    expect(pairs.getAllByText("unknown")).toHaveLength(4);
    expect(screen.getByText("Unknown measurement history supports descriptive comparisons only.")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Left and right recorded weight on shared culture days" })).toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "Left cycle evidence" })).getByText("Included daily feed sum: 0 kg · Complete period total unavailable."))
      .toBeInTheDocument();
    expect(screen.getByText(/Daily feed difference: unavailable/)).toBeInTheDocument();
  });

  it("submits explicitly selected culture days and the measured filter", async () => {
    const user = userEvent.setup(); mount(); await openComparisons(user);
    await user.type(screen.getByRole("spinbutton", { name: "Compare from culture day (optional)" }), "2");
    await user.type(screen.getByRole("spinbutton", { name: "Compare through culture day (optional)" }), "4");
    await user.click(screen.getByRole("checkbox", { name: "Compare only values labelled measured" }));
    await user.click(screen.getByRole("button", { name: "Compare cycles" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/research/comparisons", {
      left_snapshot_id: "left-v1", right_snapshot_id: "right-v1", left_cycle_id: "a6", right_cycle_id: "a8",
      start_day: 2, end_day: 4, measured_only: true,
    }));
  });

  it("prevents reversed, nonpositive and fractional culture-day ranges", async () => {
    const user = userEvent.setup(); mount(); await openComparisons(user);
    const start = screen.getByRole("spinbutton", { name: "Compare from culture day (optional)" });
    await user.type(start, "5"); await user.type(screen.getByRole("spinbutton", { name: "Compare through culture day (optional)" }), "4");
    expect(screen.getByRole("button", { name: "Compare cycles" })).toBeDisabled();
    expect(screen.getByText(/Use positive whole culture days/)).toBeInTheDocument();
    await user.clear(start); await user.type(start, "0");
    expect(screen.getByRole("button", { name: "Compare cycles" })).toBeDisabled();
    await user.clear(start); await user.type(start, "1.5");
    expect(screen.getByRole("button", { name: "Compare cycles" })).toBeDisabled();
    expect(api.post).not.toHaveBeenCalled();
  });

  it("opens and exports an immutable saved comparison without rerunning it", async () => {
    const user = userEvent.setup(); workspace.comparisons = [comparison]; mount(); await openComparisons(user);
    await user.click(screen.getByRole("combobox", { name: "Saved cycle comparisons" }));
    await user.click(await screen.findByRole("option", { name: /A6 \/ a6 → A8 \/ a8/ }));
    expect(await screen.findByText("Saved cycle comparison")).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith("/research/comparisons/comparison-old");
    expect(api.post).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Export cycle comparison" }));
    expect(exportJson).toHaveBeenCalledWith("cycle-comparison-comparison-old", comparison);
  });

  it("selects a corrected version for a new comparison and retains the earlier result in history", async () => {
    const user = userEvent.setup();
    const original = savedComparison();
    const corrected = { ...snapshots[1], id: "right-v2", name: "A8 corrected", content_hash: "a8corrected", cycle_ids: ["a8-corrected"] };
    const next = { ...savedComparison(), id: "comparison-new", right_snapshot_id: corrected.id, right_snapshot_name: corrected.name,
      right_cycle_id: "a8-corrected", right_review: review(corrected) };
    workspace.snapshots = [...snapshots, corrected]; workspace.comparisons = [original];
    api.get.mockImplementation(async (path: string) => ({ payload: path.endsWith("comparison-new") ? next : path.includes("/comparisons/") ? original : workspace }));
    api.post.mockImplementation(async () => { workspace.comparisons = [next, original]; return { payload: next }; });
    mount(); await openComparisons(user);
    await user.click(screen.getByRole("combobox", { name: "Right dataset version" }));
    await user.click(await screen.findByRole("option", { name: /A8 corrected/ }));
    expect(screen.getByRole("combobox", { name: "Right cycle" })).toHaveTextContent("a8-corrected");
    await user.click(screen.getByRole("button", { name: "Compare cycles" }));
    expect(await screen.findByText("Saved cycle comparison")).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/research/comparisons", expect.objectContaining({ right_snapshot_id: "right-v2", right_cycle_id: "a8-corrected" }));
    await user.click(screen.getByRole("combobox", { name: "Saved cycle comparisons" }));
    await user.click(await screen.findByRole("option", { name: /A6 \/ a6 → A8 \/ a8/ }));
    await waitFor(() => expect(screen.getByRole("region", { name: "Right cycle evidence" })).toHaveTextContent("version a8abcdef1234"));
    await user.click(screen.getByRole("button", { name: "Export cycle comparison" }));
    expect(exportJson).toHaveBeenLastCalledWith("cycle-comparison-comparison-old", original);
  });

  it("keeps unavailable measured-only changes distinct from zero and exposes excluded source values", async () => {
    const user = userEvent.setup();
    comparison.measured_only = true;
    comparison.request.measured_only = true;
    comparison.result.paired_weights = [];
    comparison.result.weight = { matched_days: 0, first_day: null, last_day: null, elapsed_days: null, left_change_g: null, right_change_g: null,
      difference_in_change_g: null, left_average_daily_change_g: null, right_average_daily_change_g: null,
      difference_in_average_daily_change_g: null, last_difference_g: null, left_unmatched_days: 0, right_unmatched_days: 0 };
    comparison.result.measured_only = true;
    for (const side of [comparison.left_review, comparison.right_review]) {
      side.measured_only = true; side.request.measured_only = true; side.result.measured_only = true; side.result.weight.used_count = 0;
      side.result.weight.change_g = null; side.result.weight.average_daily_change_g = null;
      side.result.weight.elapsed_days = null;
      side.result.weight.first = null; side.result.weight.last = null; side.result.feed.used_count = 0; side.result.feed.total_kg = null;
      side.result.observations = side.result.observations.map((row) => ({ ...row,
        abw_g: { ...row.abw_g, included: false }, feed_given_kg: { ...row.feed_given_kg, included: false } }));
    }
    mount(); await openComparisons(user);
    await user.click(screen.getByRole("checkbox", { name: "Compare only values labelled measured" }));
    await user.click(screen.getByRole("button", { name: "Compare cycles" }));
    expect(await screen.findByText(/No shared culture days have weight values/)).toBeInTheDocument();
    const table = within(screen.getByRole("table", { name: "Matched cycle weight changes" }));
    expect(within(table.getByRole("row", { name: /Endpoint change/ })).getAllByRole("cell").map((cell) => cell.textContent))
      .toEqual(["Endpoint change (g)", "—", "—", "—"]);
    await user.click(screen.getByText("Inspect left source records"));
    const sources = within(screen.getByRole("table", { name: "Left source records" }));
    expect(within(sources.getAllByRole("row")[1]).getAllByRole("cell")[1]).toHaveTextContent("0 (excluded)");
    expect(sources.getByText("'A6'!C2")).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: "Shared cycle weights" })).not.toBeInTheDocument();
  });

  it("reports an out-of-overlap server rejection without showing a successful result", async () => {
    const user = userEvent.setup(); api.post.mockRejectedValue({ response: { data: { detail: "Requested culture-day range is outside the overlap" } } });
    mount(); await openComparisons(user); await user.click(screen.getByRole("button", { name: "Compare cycles" }));
    expect(await screen.findByText("Requested culture-day range is outside the overlap")).toBeInTheDocument();
    expect(screen.queryByText("Saved cycle comparison")).not.toBeInTheDocument();
  });

  it("explains missing datasets and accepts workspaces without comparison history", async () => {
    const user = userEvent.setup(); workspace.snapshots = []; delete workspace.comparisons;
    mount(); await openComparisons(user);
    expect(screen.getByText(/Import and freeze a dataset in Data to compare cycles/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Compare cycles" })).toBeDisabled();
  });

  it("can compare two cycles within one frozen dataset", async () => {
    const user = userEvent.setup(); workspace.snapshots = [{ ...snapshots[0], cycle_ids: ["a6", "a8"] }];
    mount(); await openComparisons(user);
    expect(screen.getByRole("combobox", { name: "Left cycle" })).toHaveTextContent("a6");
    expect(screen.getByRole("combobox", { name: "Right cycle" })).toHaveTextContent("a8");
    await user.click(screen.getByRole("button", { name: "Compare cycles" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/research/comparisons", {
      left_snapshot_id: "left-v1", right_snapshot_id: "left-v1", left_cycle_id: "a6", right_cycle_id: "a8", measured_only: false,
    }));
  });
});
