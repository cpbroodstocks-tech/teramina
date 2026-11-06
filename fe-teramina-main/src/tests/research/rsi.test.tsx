import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import RSIWorkspace from "features/research/rsi";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("helper/axios", () => ({ axios: api }));
let run: any;
const workspace: any = { snapshots: [{ id: "dataset-1", name: "Nine crops", content_hash: "dataset-hash" }],
  sources: [], references: [], runs: [], capabilities: { anthropic: false }, agents: [{
    id: "version-1", run_id: "past-run-1", genome_hash: "successor-hash", parent_hash: "parent-hash", generation: 1, status: "accepted_selection",
  }] };

function mount(data = workspace) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  render(<QueryClientProvider client={client}><RSIWorkspace workspace={data} /></QueryClientProvider>);
}

beforeEach(() => {
  api.get.mockReset();
  api.post.mockReset();
  run = { id: "rsi-1", kind: "rsi", status: "completed", question: "Compare agent successors", error: "", attempts: 1, progress: [],
    result: { claim: "Bounded agent-configuration recursion", recursion_advantage_observed: false, fresh_holdout: true,
      generations_completed: 2, stop_reason: "plateau", final_test: {
        seed: { loss: 0.3, task_count: 3 }, recursive: { loss: 0.1, task_count: 3 },
        frozen_proposer: { loss: 0.1, task_count: 3 }, random_search: { loss: 0.2, task_count: 3 },
      }, archive: [{ id: "successor-hash", parent_id: "parent-hash", arm: "recursive", generation: 0, accepted: true,
        changes: { portfolio: {} }, selection: { loss: 0.12 }, decision: { reason: "selection_gain" } }],
      budget: { matched_candidate_slots: true, comparison: "Matched evaluation slots", arms: {
        recursive: { candidate_slots: 6, policy_evaluations: 120 }, frozen_proposer: { candidate_slots: 6, policy_evaluations: 120 },
        random_search: { candidate_slots: 6, policy_evaluations: 120 },
      } }, split: { tasks: { test: ["cycle-a", "cycle-b", "cycle-c"] }, excluded_cycles: [] },
    } };
  api.get.mockImplementation(async () => ({ payload: run }));
  api.post.mockImplementation(async () => ({ payload: run }));
});

describe("Recursive agent improvement", () => {
  it("runs code evolution on synthetic tasks without a dataset", async () => {
    const user = userEvent.setup();
    run.kind = "code_rsi";
    mount({ ...workspace, snapshots: [], agents: [] });
    await user.click(screen.getByRole("combobox", { name: /Improvement mode/ }));
    await user.click(screen.getByRole("option", { name: /Agent code/ }));
    expect(screen.queryByRole("combobox", { name: /RSI dataset version/ })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Run recursive improvement" }));
    expect(await screen.findByText(/does not establish a recursion advantage/)).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/research/code-rsi", { seed_agent_id: null, generations: 3, proposer: "deterministic" });
    expect(within(screen.getByRole("table", { name: "RSI final comparison" })).getByText("Tasks")).toBeInTheDocument();
  });
  it("starts from a saved successor, compares controls, and supports resetting to the original agent", async () => {
    const user = userEvent.setup();
    mount();
    await user.click(screen.getByRole("combobox", { name: /RSI dataset version/ }));
    await user.click(screen.getByRole("option", { name: /Nine crops/ }));
    await user.click(screen.getByRole("combobox", { name: /Starting agent version/ }));
    await user.click(screen.getByRole("option", { name: /successo/ }));
    await user.click(screen.getByRole("checkbox", { name: "Use only measured history and targets" }));
    await user.click(screen.getByRole("button", { name: "Run recursive improvement" }));
    expect(await screen.findByText(/does not establish a recursion advantage/)).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/research/rsi", expect.objectContaining({ snapshot_id: "dataset-1", seed_agent_id: "version-1", measured_only: true }));
    expect(screen.getByText(/Measurement status was not recorded/)).toBeInTheDocument();
    expect(within(screen.getByRole("table", { name: "RSI final comparison" })).getByText("Frozen proposer")).toBeInTheDocument();
    expect(within(screen.getByRole("table", { name: "RSI agent lineage" })).getByText("Accepted on selection")).toBeInTheDocument();
    await user.click(screen.getByRole("combobox", { name: /Starting agent version/ }));
    await user.click(screen.getByRole("option", { name: /Original agent/ }));
    await user.click(screen.getByRole("button", { name: "Run recursive improvement" }));
    await waitFor(() => expect(api.post).toHaveBeenLastCalledWith("/research/rsi", expect.objectContaining({ seed_agent_id: null })));
  });

  it("shows the insufficient-cycle error without producing a result", async () => {
    const user = userEvent.setup();
    api.post.mockRejectedValue({ response: { data: { detail: "RSI requires at least six eligible cycles" } } });
    mount();
    await user.click(screen.getByRole("combobox", { name: /RSI dataset version/ }));
    await user.click(screen.getByRole("option", { name: /Nine crops/ }));
    await user.click(screen.getByRole("button", { name: "Run recursive improvement" }));
    expect(await screen.findByText("RSI requires at least six eligible cycles")).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: "RSI final comparison" })).not.toBeInTheDocument();
  });

  it("cancels a queued run and preserves its history", async () => {
    const user = userEvent.setup();
    run.status = "queued";
    run.result = {};
    api.post.mockImplementation(async () => { run = { ...run, status: "cancelled" }; return { payload: run }; });
    mount({ ...workspace, runs: [run] });
    await user.click(screen.getByRole("combobox", { name: /RSI run history/ }));
    await user.click(screen.getByRole("option", { name: /queued/ }));
    await user.click(await screen.findByRole("button", { name: "Cancel RSI run" }));
    expect(await screen.findByText("cancelled", { exact: true })).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/research/runs/rsi-1/cancel", undefined);
  });
});
