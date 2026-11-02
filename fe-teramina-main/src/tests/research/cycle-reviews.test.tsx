import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ResearchWorkspace from "features/research";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("helper/axios", () => ({ axios: api }));
const dataset = { id: "snapshot-1", name: "Trial", content_hash: "abcdef123456", row_count: 2, source_id: "source-1", cycle_ids: ["pond-a"],
  mapping: { evidence_kind: "owner_observation", columns: { cycle_id: "A", doc: "B", abw_g: "C", feed_given_kg: "D" } } };
const statuses = { measured: 0, estimated: 0, interpolated: 0, calculated: 0, unknown: 2 };
const point = (value: number, source: string) => ({ value, source, original: value, formula: null, status: "unknown", included: true, status_source: null });
const review = { id: "review-1", snapshot_id: dataset.id, cycle_id: "pond-a", snapshot_name: "Trial", period: { start_day: 1, end_day: 4 },
  measured_only: false, content_hash: "review-hash", created_at: "2026-10-18T00:00:00Z", request: {},
  provenance: { snapshot_hash: dataset.content_hash, source_name: "trial.xlsx", evidence_kind: "owner_observation" },
  result: { period: { start_day: 1, end_day: 4 }, coverage: { recorded_days: 2, expected_days: 4, missing_days: 2 },
    weight: { recorded_count: 2, used_count: 2, missing_rows: 0, statuses, change_g: 0.6, elapsed_days: 3, average_daily_change_g: 0.2,
      first: point(0, "'Records'!C2"), last: point(0.6, "'Records'!C3"), intervals: [] },
    feed: { recorded_count: 2, used_count: 2, statuses, total_kg: 0, basis: "daily", complete_daily_coverage: false },
    observations: [
      { record_id: "a:1", doc: 1, abw_g: point(0, "'Records'!C2"), feed_given_kg: point(0, "'Records'!D2") },
      { record_id: "a:4", doc: 4, abw_g: point(0.6, "'Records'!C3"), feed_given_kg: point(0, "'Records'!D3") },
    ], limitations: ["Measurement history is unknown.", "Daily feed coverage is incomplete."], import_warnings: [],
  } };
let workspace: any;

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  render(<QueryClientProvider client={client}><ResearchWorkspace /></QueryClientProvider>);
}

beforeEach(() => {
  workspace = { sources: [], snapshots: [dataset], runs: [], references: [], reviews: [], capabilities: { google_sheets: false, anthropic: false } };
  api.get.mockReset();
  api.post.mockReset();
  api.get.mockImplementation(async (path: string) => ({ payload: path.includes("/reviews/") ? review : workspace }));
  api.post.mockImplementation(async () => { workspace.reviews = [review]; return { payload: review }; });
});

describe("Cycle reviews", () => {
  it("reviews a frozen dataset and displays source-linked values and genuine zero totals", async () => {
    const user = userEvent.setup();
    mount();
    await user.click(await screen.findByRole("button", { name: "Review dataset" }));
    await user.click(screen.getByRole("button", { name: "Review cycle" }));
    expect(await screen.findByText("Saved cycle review · pond-a")).toBeInTheDocument();
    expect(screen.getByText("0 kg")).toBeInTheDocument();
    expect(screen.getByText("Measurement history is unknown.")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Recorded average weight by culture day" })).toBeInTheDocument();
    const observations = within(screen.getByRole("table", { name: "Cycle review observations" }));
    expect(observations.getByText("'Records'!C2")).toBeInTheDocument();
    expect(observations.getByText("'Records'!D3")).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/research/reviews", { snapshot_id: dataset.id, cycle_id: "pond-a", measured_only: false });
    expect(screen.getByRole("button", { name: "Export cycle review" })).toBeEnabled();
  });

  it("submits the requested culture-day range and evidence filter", async () => {
    const user = userEvent.setup();
    mount();
    await user.click(await screen.findByRole("button", { name: "Review dataset" }));
    await user.type(screen.getByRole("spinbutton", { name: "From culture day (optional)" }), "2");
    await user.type(screen.getByRole("spinbutton", { name: "Through culture day (optional)" }), "4");
    await user.click(screen.getByRole("checkbox", { name: "Use only values labelled measured" }));
    await user.click(screen.getByRole("button", { name: "Review cycle" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/research/reviews", {
      snapshot_id: dataset.id, cycle_id: "pond-a", start_day: 2, end_day: 4, measured_only: true,
    }));
  });

  it("prevents reversed or fractional ranges before submission", async () => {
    const user = userEvent.setup();
    mount();
    await user.click(await screen.findByRole("button", { name: "Review dataset" }));
    await user.type(screen.getByRole("spinbutton", { name: "From culture day (optional)" }), "5");
    await user.type(screen.getByRole("spinbutton", { name: "Through culture day (optional)" }), "4");
    expect(screen.getByRole("button", { name: "Review cycle" })).toBeDisabled();
    expect(screen.getByText(/Use positive whole culture days/)).toBeInTheDocument();
    await user.clear(screen.getByRole("spinbutton", { name: "From culture day (optional)" }));
    await user.type(screen.getByRole("spinbutton", { name: "From culture day (optional)" }), "1.5");
    expect(screen.getByRole("button", { name: "Review cycle" })).toBeDisabled();
    expect(api.post).not.toHaveBeenCalled();
  });

  it("reopens a saved review without recalculating or creating a new one", async () => {
    const user = userEvent.setup();
    workspace.reviews = [review];
    mount();
    await user.click(await screen.findByRole("tab", { name: "Cycle reviews (1)" }));
    await user.click(screen.getByRole("combobox", { name: "Saved cycle reviews" }));
    await user.click(await screen.findByRole("option", { name: /Trial · pond-a/ }));
    expect(await screen.findByText("Saved cycle review · pond-a")).toBeInTheDocument();
    expect(api.post).not.toHaveBeenCalled();
    expect(api.get).toHaveBeenCalledWith("/research/reviews/review-1");
  });

  it("explains missing datasets and reports backend review errors", async () => {
    const user = userEvent.setup();
    workspace.snapshots = [];
    mount();
    await user.click(await screen.findByRole("tab", { name: "Cycle reviews (0)" }));
    expect(screen.getByText(/Import and freeze a dataset/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Review cycle" })).toBeDisabled();
  });

  it("keeps server failures visible without showing a successful report", async () => {
    const user = userEvent.setup();
    api.post.mockRejectedValue({ response: { data: { detail: "Input snapshot changed" } } });
    mount();
    await user.click(await screen.findByRole("button", { name: "Review dataset" }));
    await user.click(screen.getByRole("button", { name: "Review cycle" }));
    expect(await screen.findByText("Input snapshot changed")).toBeInTheDocument();
    expect(screen.queryByText("Saved cycle review · pond-a")).not.toBeInTheDocument();
  });

  it("includes declared measurement history, row status mapping and feed meaning in import previews", async () => {
    const user = userEvent.setup();
    workspace.snapshots = [];
    workspace.sources = [{ id: "source-2", name: "mixed.xlsx", kind: "excel", content_hash: "source-hash",
      tables: [{ name: "Records", row_count: 2, preview: [
        ["Cycle", "Day", "Weight", "Feed", "Status"].map((value) => ({ value })),
        ["a", 1, 0, 0, "measured"].map((value) => ({ value })),
      ] }] }];
    api.post.mockResolvedValue({ payload: { accepted_rows: 1, blocked: false, errors: [], warnings: [], changes: { added: 1, changed: 0, deleted: 0 } } });
    mount();
    await user.click(await screen.findByRole("combobox", { name: "Imported source" }));
    await user.click(await screen.findByRole("option", { name: /mixed.xlsx/ }));
    await user.click(screen.getByRole("combobox", { name: "Average weight (g) status" }));
    await user.click(await screen.findByRole("option", { name: "measured" }));
    await user.click(screen.getByRole("combobox", { name: "Average weight (g) status column" }));
    await user.click(await screen.findByRole("option", { name: "E" }));
    await user.click(screen.getByRole("combobox", { name: "Feed (kg)" }));
    await user.click(await screen.findByRole("option", { name: "D" }));
    await user.click(screen.getByRole("combobox", { name: "Feed entries represent" }));
    await user.click(await screen.findByRole("option", { name: "Daily feed supplied" }));
    await user.click(screen.getByRole("button", { name: "Preview import" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/research/snapshots/preview", expect.objectContaining({ mapping: expect.objectContaining({
      measurement_statuses: { abw_g: "measured" }, status_columns: { abw_g: "E" }, feed_basis: "daily",
    }) })));
  });
});
