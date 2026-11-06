import { useState } from "react";
import {
  Alert, Box, Button, Checkbox, Chip, CircularProgress, FormControlLabel, MenuItem, Paper, Stack,
  Table, TableBody, TableCell, TableContainer, TableHead, TableRow, TextField, Typography,
} from "@mui/material";
import { errorText, exportJson, measurementLabels, researchApi, Run, useResearchAction, useResearchRun, Workspace } from "./api";

const panel = { p: { xs: 2, md: 3 }, borderRadius: 3 };
const arms: Record<string, string> = {
  seed: "Original agent", recursive: "Recursive successors", frozen_proposer: "Frozen proposer", random_search: "Random search",
};
const number = (value?: number) => value == null ? "—" : value.toLocaleString(undefined, { maximumFractionDigits: 6 });

function ResultTable({ label, headers, rows }: { label: string; headers: string[]; rows: (string | number)[][] }) {
  return <TableContainer><Table size="small" aria-label={label}>
    <TableHead><TableRow>{headers.map((header) => <TableCell key={header}>{header}</TableCell>)}</TableRow></TableHead>
    <TableBody>{rows.map((row, index) => <TableRow key={index}>
      {row.map((value, column) => <TableCell key={column}>{value}</TableCell>)}
    </TableRow>)}</TableBody>
  </Table></TableContainer>;
}

function RSIResults({ id }: { id: string }) {
  const query = useResearchRun(id);
  const action = useResearchAction((operation: string) => researchApi.post(`/runs/${id}/${operation}`));
  if (!id) return <Alert severity="info">Select a run to inspect lineage and results.</Alert>;
  if (query.isPending) return <CircularProgress aria-label="Loading RSI run" />;
  if (query.error) return <Alert severity="error">{errorText(query.error)}</Alert>;
  const run = query.data;
  const result = run.result;
  return <Paper variant="outlined" sx={panel}><Stack spacing={2}>
    <Stack direction="row" spacing={1} sx={{ justifyContent: "space-between", flexWrap: "wrap" }}>
      <Typography variant="h6">Recursive improvement results</Typography><Chip label={run.status} />
    </Stack>
    <Typography>{run.question}</Typography>
    {run.error && <Alert severity="error">{run.error}</Alert>}
    {["queued", "running"].includes(run.status) && <Alert severity="info">
      {run.status === "queued" ? "Waiting for the research worker." : "Evaluating successors and matched controls."}
      {` ${run.progress.filter((event) => event.kind === "rsi_candidate").length} candidate decisions recorded.`}
    </Alert>}
    <Stack direction="row" spacing={1} sx={{ flexWrap: "wrap" }}>
      {["queued", "running"].includes(run.status) && <Button color="warning" onClick={() => action.mutate("cancel")}>Cancel RSI run</Button>}
      {["failed", "queued", "running"].includes(run.status) && <Button onClick={() => action.mutate("retry")}>Retry failed or expired run</Button>}
      <Button onClick={() => exportJson(`rsi-${id}`, run)}>Export RSI report</Button>
    </Stack>
    {action.error && <Alert severity="error">{errorText(action.error)}</Alert>}
    {result?.final_test && <>
      <Alert severity={result.recursion_advantage_observed ? "success" : "info"}>
        {result.recursion_advantage_observed
          ? "Recursion beat both controls in this trial. Confirm on independent task sets."
          : "This trial does not establish a recursion advantage."}
      </Alert>
      <Typography variant="body2">{result.claim}</Typography>
      {run.kind !== "code_rsi" && <Alert severity="warning">{result.evaluation_evidence?.warning
        || "Measurement status was not recorded for this historical run. Treat scores as exploratory recorded-series agreement."}</Alert>}
      {result.evaluation_evidence && <Typography variant="body2">
        {result.evaluation_evidence.mode === "measured_only" ? "Measured-only evaluation" : "Recorded-series evaluation"}
        {` · Test targets: ${Object.entries(result.evaluation_evidence.target_status_counts.test).map(([status, count]) => `${status}: ${count}`).join(", ")}`}
      </Typography>}
      {!result.fresh_holdout && <Alert severity="warning">Final-test tasks have been evaluated before. This run is exploratory.</Alert>}
      <Typography variant="body2">{result.generations_completed} generations · stopped at {result.stop_reason?.replace(/_/g, " ")}</Typography>
      <ResultTable label="RSI final comparison" headers={["Agent", "Final loss", run.kind === "code_rsi" ? "Tasks" : "Cycles"]}
        rows={Object.entries(result.final_test).map(([arm, assessment]) => [arms[arm], number(assessment.loss), assessment.task_count])} />
      <Typography variant="caption">{run.kind === "code_rsi" ? "Synthetic task loss averaged across research families." : "MAE divided by training magnitude, averaged equally across cycles."} Lower is better.</Typography>
      <Typography variant="h6">Agent lineage</Typography>
      <TableContainer sx={{ maxHeight: 360 }}><Table size="small" aria-label="RSI agent lineage">
        <TableHead><TableRow>{["Generation", "Arm", "Version ← Parent", "Changed", "Selection loss", "Decision"].map((label) =>
          <TableCell key={label}>{label}</TableCell>)}</TableRow></TableHead>
        <TableBody>{result.archive?.map((entry, index) => <TableRow key={`${entry.arm}-${index}`}>
          <TableCell>{entry.generation + 1}</TableCell><TableCell>{arms[entry.arm]}</TableCell>
          <TableCell sx={{ whiteSpace: "nowrap" }}>{entry.id.slice(0, 8)} ← {entry.parent_id.slice(0, 8)}</TableCell>
          <TableCell>{Object.keys(entry.changes).length ? <details><summary>{Object.keys(entry.changes).join(", ")}</summary>
            <Box component="pre" sx={{ maxWidth: 320, maxHeight: 240, overflow: "auto", fontSize: 12 }}>
              {typeof entry.changes.source === "string" ? entry.changes.source : JSON.stringify(entry.changes, null, 2)}
            </Box></details> : "None"}</TableCell><TableCell>{number(entry.selection.loss)}</TableCell>
          <TableCell>{entry.accepted ? "Accepted on selection" : entry.decision.reason.replace(/_/g, " ")}</TableCell>
        </TableRow>)}</TableBody>
      </Table></TableContainer>
      <Typography variant="h6">Comparison budget</Typography>
      <ResultTable label="RSI resource comparison" headers={["Arm", "Candidate slots", run.kind === "code_rsi" ? "Task evaluations" : "Policy evaluations"]}
        rows={Object.entries(result.budget?.arms || {}).map(([arm, budget]) => [arms[arm], budget.candidate_slots, budget.policy_evaluations])} />
      <Typography variant="caption">{result.budget?.comparison}</Typography>
      <Typography variant="body2">{run.kind === "code_rsi"
        ? `Final-test families: ${result.benchmark?.families.map((family) => family.replace(/_/g, " ")).join(", ") || "synthetic research"}`
        : `Final-test cycles: ${result.split?.tasks.test.join(", ")}`}</Typography>
      {!!result.split?.excluded_cycles.length && <Alert severity="warning">{result.split.excluded_cycles.length} cycles lacked enough observations and were excluded. Details are in the export.</Alert>}
    </>}
    <Typography variant="caption">Run {id} · {run.attempts} execution attempts</Typography>
  </Stack></Paper>;
}

export default function RSIWorkspace({ workspace }: { workspace: Workspace }) {
  const [mode, setMode] = useState("rsi");
  const [snapshotId, setSnapshotId] = useState("");
  const [runId, setRunId] = useState("");
  const [seedAgentId, setSeedAgentId] = useState("");
  const [target, setTarget] = useState("abw_g");
  const [horizon, setHorizon] = useState(7);
  const [generations, setGenerations] = useState(3);
  const [proposer, setProposer] = useState("deterministic");
  const [measuredOnly, setMeasuredOnly] = useState(false);
  const start = useResearchAction((data: unknown) => researchApi.post<Run>(mode === "code_rsi" ? "/code-rsi" : "/rsi", data));
  const inspect = useResearchAction((id: string) => researchApi.get(`/agents/${id}`));
  const runs = workspace.runs.filter((run) => run.kind === mode);
  return <Stack spacing={3}>
    <Paper variant="outlined" sx={panel}><Stack spacing={2}>
      <Typography variant="h6">Improve the research agent recursively</Typography>
      <TextField select id="rsi-mode" label="Improvement mode" value={mode} onChange={(event) => {
        setMode(event.target.value); setSeedAgentId(""); setRunId("");
      }}>
        <MenuItem value="rsi">Agent configurations · your data</MenuItem>
        <MenuItem value="code_rsi">Agent code · synthetic research benchmark</MenuItem>
      </TextField>
      <Typography color="text.secondary">Accepted agents evolve their tools and successor proposals.
        Compare with a frozen proposer and random search on withheld tasks.</Typography>
      <Alert severity="info">{mode === "code_rsi" ? "Develop without uploads. Code runs inside WebAssembly on synthetic validation, calculation and forecast tasks." : "Requires six eligible cycles. Final-test cycles are withheld while agents evolve tools and proposal instructions."}</Alert>
      {mode !== "code_rsi" && <TextField select id="rsi-dataset" label="RSI dataset version" value={snapshotId} onChange={(e) => setSnapshotId(e.target.value)}>
        <MenuItem value="">Select a frozen dataset</MenuItem>{workspace.snapshots.map((item) =>
          <MenuItem key={item.id} value={item.id}>{item.name} · {item.content_hash.slice(0, 8)}</MenuItem>)}
      </TextField>}
      <TextField select id="rsi-seed" label="Starting agent version" value={seedAgentId} onChange={(e) => setSeedAgentId(e.target.value)}
        slotProps={{ select: { displayEmpty: true }, inputLabel: { shrink: true } }}>
        <MenuItem value="">Original agent · start or reset</MenuItem>{workspace.agents?.filter((agent) =>
          (agent.artifact_kind === "code") === (mode === "code_rsi")).map((agent) => <MenuItem key={agent.id} value={agent.id}>
          {agent.genome_hash.slice(0, 8)} · {agent.status === "seed" ? "original" : `generation ${agent.generation + 1}`} · run {agent.run_id.slice(0, 8)}
        </MenuItem>)}
      </TextField>
      <Typography variant="caption">Choose an accepted version to continue, or an ancestor to roll back.</Typography>
      {!!seedAgentId && <Button disabled={inspect.isPending} onClick={() => inspect.mutate(seedAgentId,
        { onSuccess: (version) => exportJson(`agent-${seedAgentId}`, version) })}>Export starting agent</Button>}
      {inspect.error && <Alert severity="error">{errorText(inspect.error)}</Alert>}
      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr" }, gap: 2 }}>
        {mode !== "code_rsi" && <TextField select id="rsi-target" label="RSI forecast measurement" value={target} onChange={(e) => setTarget(e.target.value)}>
          {Object.entries(measurementLabels).map(([key, label]) => <MenuItem key={key} value={key}>{label}</MenuItem>)}
        </TextField>}
        {mode !== "code_rsi" && <TextField label="RSI horizon (days)" type="number" value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} />}
        <TextField label="RSI generations" type="number" value={generations} onChange={(e) => setGenerations(Number(e.target.value))} />
        <TextField select id="rsi-proposer" label="Successor proposer" value={proposer} onChange={(e) => setProposer(e.target.value)}>
          <MenuItem value="deterministic">Local mutations · no model API cost</MenuItem>
          <MenuItem value="anthropic" disabled={!workspace.capabilities.anthropic}>AI successor proposals</MenuItem>
        </TextField>
      </Box>
      {mode !== "code_rsi" && <>
        <FormControlLabel control={<Checkbox checked={measuredOnly} onChange={(_, checked) => setMeasuredOnly(checked)} />}
          label="Use only measured history and targets" />
        <Typography variant="body2" color="text.secondary">{measuredOnly
          ? "Uses import labels and excludes estimated, interpolated, calculated and unknown values. Measurement quality still needs review."
          : "Includes all recorded values. Scores describe recorded-series agreement, including uncertain measurement history."}</Typography>
      </>}
      <Typography variant="caption">{mode === "code_rsi" ? "2 candidates per arm · 180 s" : "3 candidates per arm · 120 s"} · Up to 5 generations · 32,000 tokens per run.
        AI gets development summaries. Token reservations survive retries.</Typography>
      <Button variant="contained" disabled={(mode !== "code_rsi" && (!snapshotId || !Number.isInteger(horizon) || horizon < 1 || horizon > 30)) || start.isPending
        || !Number.isInteger(generations) || generations < 1 || generations > 5}
      onClick={() => start.mutate(mode === "code_rsi" ? { seed_agent_id: seedAgentId || null, generations, proposer }
        : { snapshot_id: snapshotId, seed_agent_id: seedAgentId || null, target, horizon, generations, proposer, measured_only: measuredOnly },
      { onSuccess: (run) => setRunId(run.id) })}>Run recursive improvement</Button>
      {start.error && <Alert severity="error">{errorText(start.error)}</Alert>}
    </Stack></Paper>
    {!!runs.length && <TextField select id="rsi-history" label="RSI run history" value={runId} onChange={(e) => setRunId(e.target.value)}>
      <MenuItem value="">Select a run</MenuItem>{runs.map((run) => <MenuItem key={run.id} value={run.id}>{run.status} · {run.question.slice(0, 70)}</MenuItem>)}
    </TextField>}
    <RSIResults id={runId} />
  </Stack>;
}
