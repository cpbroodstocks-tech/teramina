import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ResearchWorkspace from "features/research";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("helper/axios", () => ({ axios: api }));
const source = { id: "source-1", name: "trial.xlsx", kind: "excel", source_key: "excel:trial.xlsx", content_hash: "abc123",
  tables: [{ name: "Observations", row_count: 121, preview: [[{ value: "Cycle" }, { value: "Day" }, { value: "Weight" }],
    [{ value: "a" }, { value: 1 }, { value: 1.2 }]] }] };
const dataset = { id: "snapshot-1", name: "Trial", content_hash: "abcdef123456", row_count: 120, source_id: "source-1", mapping: { evidence_kind: "synthetic" } };
let workspace: any;

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  render(<QueryClientProvider client={client}><ResearchWorkspace /></QueryClientProvider>);
  return client;
}

beforeEach(() => {
  workspace = { sources: [], snapshots: [], runs: [], references: [], capabilities: { google_sheets: false, anthropic: false } };
  api.get.mockReset();
  api.post.mockReset();
  api.get.mockImplementation(async () => ({ payload: workspace }));
});

describe("Research workspace", () => {
  it("explains the empty state and disables unavailable integrations", async () => {
    mount();
    expect(await screen.findByText(/No example data is mixed/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Read sheet" })).toBeDisabled();
  });

  it("uploads, previews errors, and prevents freezing invalid observations", async () => {
    const user = userEvent.setup();
    api.post.mockImplementation(async (path: string) => {
      if (path.includes("sources/excel")) { workspace = { ...workspace, sources: [source] }; return { payload: source }; }
      return { payload: { accepted_rows: 0, blocked: true, errors: [{ cell: "C2", reason: "Invalid measurement range" }], warnings: [],
        changes: { added: 0, changed: 0, deleted: 0 }, records: [] } };
    });
    mount();
    await user.upload(await screen.findByLabelText("Excel workbook"), new File(["fixture"], "trial.xlsx"));
    await user.click(await screen.findByRole("button", { name: "Preview import" }));
    expect(await screen.findByText("C2: Invalid measurement range")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Freeze dataset version" })).toBeDisabled();
    const previewCall = api.post.mock.calls.find(([path]) => path.includes("preview"));
    expect(previewCall[1].mapping.columns).toEqual({ cycle_id: "A", doc: "B", abw_g: "C" });
  });

  it("clears a validated preview after changing the mapping", async () => {
    const user = userEvent.setup();
    workspace.sources = [source];
    api.post.mockResolvedValue({ payload: { accepted_rows: 120, blocked: false, errors: [], warnings: [],
      changes: { added: 120, changed: 0, deleted: 0 }, records: [] } });
    mount();
    await user.click(await screen.findByRole("combobox", { name: "Imported source" }));
    await user.click(await screen.findByRole("option", { name: /trial.xlsx/ }));
    await user.click(await screen.findByRole("button", { name: "Preview import" }));
    expect(await screen.findByRole("button", { name: "Freeze dataset version" })).toBeEnabled();
    await user.clear(screen.getByRole("textbox", { name: "Dataset name" }));
    expect(screen.queryByRole("button", { name: "Freeze dataset version" })).not.toBeInTheDocument();
  });

  it("submits a frozen dataset and shows candidate outcomes without claiming RSI", async () => {
    const user = userEvent.setup();
    workspace.snapshots = [dataset];
    const run = { id: "run-1", snapshot_id: dataset.id, status: "completed", question: "Compare forecasts", attempts: 1,
      error: "", progress: [], result: { claim: "Exploratory policy optimization", fresh_holdout: true,
        baseline_test: { mae: 1.4, rmse: 1.4, count: 20 }, selected_test: { mae: 0.1, rmse: 0.2, count: 20, predictions: [] },
        candidates: [{ id: "p", generation: 0, policy: { method: "trailing_trend", window: 7 }, selection_mae: 0.1, accepted_on_selection: true }] } };
    api.get.mockImplementation(async (path: string) => ({ payload: path.includes("/runs/") ? run : workspace }));
    api.post.mockImplementation(async () => { workspace = { ...workspace, runs: [run] }; return { payload: run }; });
    mount();
    await user.click(await screen.findByRole("button", { name: "Use in experiment" }));
    await user.click(screen.getByRole("button", { name: "Run experiment" }));
    expect(await screen.findByText("Exploratory policy optimization")).toBeInTheDocument();
    expect(screen.getByText(/Measurement status was not recorded/)).toBeInTheDocument();
    expect(within(screen.getByRole("table", { name: "Candidate history" })).getByText("Selected")).toBeInTheDocument();
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/research/runs", expect.objectContaining({ snapshot_id: dataset.id, proposer: "deterministic" })));
  });

  it("submits the measured-only filter and shows the stored result's measurement status", async () => {
    const user = userEvent.setup();
    workspace.snapshots = [dataset];
    const run = { id: "run-2", status: "completed", question: "Compare forecasts", attempts: 1, error: "", progress: [], result: {
      claim: "Exploratory forecast", fresh_holdout: true, baseline_test: { mae: 1, rmse: 1, count: 1 },
      selected_test: { mae: 0, rmse: 0, count: 1, predictions: [
        { cycle_id: "a", target_day: 50, actual: 3, predicted: 3, source: "C51", measurement_status: "measured" },
      ] }, evaluation_evidence: { mode: "measured_only", warning: "Import labels are not independent verification.",
        biological_validation: false, target_status_counts: { test: { measured: 1 } } },
    } };
    api.get.mockImplementation(async (path: string) => ({ payload: path.includes("/runs/") ? run : workspace }));
    api.post.mockResolvedValue({ payload: run });
    mount();
    await user.click(await screen.findByRole("button", { name: "Use in experiment" }));
    await user.click(screen.getByRole("checkbox", { name: "Use only measured history and targets" }));
    await user.click(screen.getByRole("button", { name: "Run experiment" }));
    expect(await screen.findByText(/Measured-only evaluation/)).toHaveTextContent("Test targets: measured: 1");
    expect(screen.getByText("Import labels are not independent verification.")).toBeInTheDocument();
    expect(within(screen.getByRole("table", { name: "Predictions" })).getByText("measured")).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/research/runs", expect.objectContaining({ measured_only: true }));
    await user.click(screen.getByRole("checkbox", { name: "Use only measured history and targets" }));
    await user.click(screen.getByRole("button", { name: "Run experiment" }));
    await waitFor(() => expect(api.post).toHaveBeenLastCalledWith("/research/runs", expect.objectContaining({ measured_only: false })));
  });

  it("ignores a preview response when the mapping changed during validation", async () => {
    const user = userEvent.setup();
    workspace.sources = [source];
    let resolvePreview: (value: unknown) => void;
    api.post.mockImplementation(() => new Promise((resolve) => { resolvePreview = resolve; }));
    mount();
    await user.click(await screen.findByRole("combobox", { name: /Imported source/ }));
    await user.click(await screen.findByRole("option", { name: /trial.xlsx/ }));
    await user.click(await screen.findByRole("button", { name: "Preview import" }));
    await user.clear(screen.getByRole("textbox", { name: "Dataset name" }));
    await act(async () => resolvePreview({ payload: { accepted_rows: 120, blocked: false, errors: [], warnings: [],
      changes: { added: 120, changed: 0, deleted: 0 }, records: [] } }));
    expect(screen.queryByRole("button", { name: "Freeze dataset version" })).not.toBeInTheDocument();
  });
});
