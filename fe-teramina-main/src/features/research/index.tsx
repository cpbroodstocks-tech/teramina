import { useState } from "react";
import {
  Alert, Box, Button, Checkbox, Chip, CircularProgress, Container, FormControlLabel, MenuItem,
  Paper, Stack, Tab, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Tabs, TextField, Typography,
} from "@mui/material";
import ScienceOutlinedIcon from "@mui/icons-material/ScienceOutlined";
import RSIWorkspace from "./rsi";
import CycleReviews from "./reviews";
import CycleComparisons from "./comparisons";
import {
  errorText, exportJson, Mapping, measurementLabels, MeasurementStatus, measurementStatuses, Preview, researchApi, Run, Snapshot, Source,
  useResearchAction, useResearchRun, useResearchWorkspace,
} from "./api";

const panel = { p: { xs: 2, md: 3 }, borderRadius: 3, borderColor: "divider" };
const labels: Record<string, string> = {
  record_id: "Record ID (optional)", farm_id: "Farm ID", pond_id: "Pond ID", cycle_id: "Cycle ID *", doc: "Day of culture *",
  observed_at: "Observation date (ISO)", ...measurementLabels,
};
const blankMapping: Mapping = { sheet: "", header_row: 1, columns: { cycle_id: "A", doc: "B", abw_g: "C" }, scales: {},
  decimal_separator: ".", timezone: "Asia/Jakarta", evidence_kind: "owner_observation", acknowledge_cached_formulas: false };
const decimal = (value?: number) => value == null ? "—" : value.toLocaleString(undefined, { maximumFractionDigits: 4 });

function SourceImport({ onSelect, googleAvailable }: { onSelect: (source: Source) => void; googleAvailable: boolean }) {
  const [sheetId, setSheetId] = useState("");
  const [sheet, setSheet] = useState("Observations");
  const upload = useResearchAction(researchApi.upload);
  const google = useResearchAction((data: { spreadsheet_id: string; sheet: string }) => researchApi.post<Source>("/sources/google-sheets", data));
  return <Paper variant="outlined" sx={panel}>
    <Typography variant="h6" gutterBottom>Bring your data</Typography>
    <Typography color="text.secondary" sx={{ mb: 2 }}>Upload an Excel workbook or read a Google Sheets tab. Your original data is preserved.</Typography>
    <Stack spacing={2}>
      <Button component="label" variant="contained" disabled={upload.isPending} sx={{ alignSelf: "flex-start" }}>
        {upload.isPending ? "Reading workbook…" : "Upload Excel workbook"}
        <input hidden type="file" accept=".xlsx" aria-label="Excel workbook" onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) upload.mutate(file, { onSuccess: onSelect });
          event.target.value = "";
        }} />
      </Button>
      <Typography variant="caption" color="text.secondary">.xlsx · Up to 5 MB · 5,000 rows and 32 columns per tab</Typography>
      <Stack direction={{ xs: "column", md: "row" }} spacing={1.5}>
        <TextField label="Google spreadsheet ID" value={sheetId} onChange={(e) => setSheetId(e.target.value)} fullWidth size="small" />
        <TextField label="Tab name" value={sheet} onChange={(e) => setSheet(e.target.value)} size="small" />
        <Button variant="outlined" disabled={!googleAvailable || !sheetId || !sheet || google.isPending}
          onClick={() => google.mutate({ spreadsheet_id: sheetId.trim(), sheet }, { onSuccess: onSelect })}>Read sheet</Button>
      </Stack>
      {!googleAvailable && <Alert severity="info">Google Sheets access is not configured on this server. Excel upload is available.</Alert>}
      {googleAvailable && <Typography variant="caption">Share the sheet with the server’s Google service account. This import reads A:AF and never writes to your sheet.</Typography>}
      {(upload.error || google.error) && <Alert severity="error">{errorText(upload.error || google.error)}</Alert>}
    </Stack>
  </Paper>;
}

function DatasetMapper({ source, previous, onFrozen }: { source: Source; previous?: Snapshot; onFrozen: (id: string) => void }) {
  const [name, setName] = useState(previous?.name || source.name.replace(/\.xlsx$/i, ""));
  const [mapping, setMapping] = useState<Mapping>(previous?.mapping || { ...blankMapping, sheet: source.tables[0]?.name || "" });
  const [validation, setValidation] = useState<{ key: string; result: Preview } | null>(null);
  const validate = useResearchAction((data: unknown) => researchApi.post<Preview>("/snapshots/preview", data));
  const freeze = useResearchAction((data: unknown) => researchApi.post<Snapshot>("/snapshots", data));
  const update = (change: Partial<Mapping>) => {
    const next = { ...mapping, ...change };
    if (change.columns) {
      next.measurement_statuses = Object.fromEntries(Object.entries(next.measurement_statuses || {}).filter(([key]) => key in change.columns));
      next.status_columns = Object.fromEntries(Object.entries(next.status_columns || {}).filter(([key]) => key in change.columns));
    }
    setMapping(next); setValidation(null);
  };
  const body = { source_id: source.id, name, mapping };
  const previewKey = JSON.stringify(body);
  const preview = validation?.key === previewKey ? validation.result : null;
  const selected = source.tables.find((table) => table.name === mapping.sheet);
  const sourceColumns = Array.from({ length: Math.max(0, ...selected?.preview.map((row) => row.length) || [0]) },
    (_, index) => index < 26 ? String.fromCharCode(65 + index) : `A${String.fromCharCode(65 + index - 26)}`);
  return <Paper variant="outlined" sx={panel}>
    <Stack direction="row" spacing={1} sx={{ alignItems: "center", mb: 2 }}><Typography variant="h6">Map and inspect</Typography><Chip size="small" label={source.kind} /></Stack>
    <Stack spacing={2}>
      <Stack direction={{ xs: "column", md: "row" }} spacing={2}>
        <TextField label="Dataset name" value={name} onChange={(e) => { setName(e.target.value); setValidation(null); }} size="small" fullWidth />
        <TextField select id="research-worksheet" label="Worksheet" value={mapping.sheet} onChange={(e) => update({ sheet: e.target.value })} size="small" fullWidth>
          {source.tables.map((table) => <MenuItem key={table.name} value={table.name}>{table.name} · {table.row_count} rows</MenuItem>)}
        </TextField>
        <TextField label="Header row" type="number" value={mapping.header_row} onChange={(e) => update({ header_row: Number(e.target.value) })} size="small" />
      </Stack>
      <TableContainer sx={{ maxHeight: 220 }}><Table size="small" aria-label="Source preview">
        <TableHead><TableRow>{sourceColumns.map((column) => <TableCell key={column}>{column}</TableCell>)}</TableRow></TableHead>
        <TableBody>{selected?.preview.map((row, index) => <TableRow key={index}>
          {row.map((cell, column) => <TableCell key={column}>{cell.formula ? `${cell.formula} → ${cell.value ?? "no cached value"}` : String(cell.value ?? "—")}</TableCell>)}
        </TableRow>)}</TableBody>
      </Table></TableContainer>
      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr", lg: "repeat(3, 1fr)" }, gap: 1.5 }}>
        {Object.entries(labels).map(([key, label]) => <TextField select id={`research-column-${key}`} key={key} size="small" label={label} value={mapping.columns[key] || ""}
          onChange={(e) => { const columns = { ...mapping.columns }; if (e.target.value) columns[key] = e.target.value; else delete columns[key]; update({ columns }); }}>
          <MenuItem value="">Not mapped</MenuItem>{sourceColumns.map((column) => <MenuItem key={column} value={column}>{column}</MenuItem>)}
        </TextField>)}
      </Box>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextField select id="research-decimal" label="Decimal separator" value={mapping.decimal_separator} onChange={(e) => update({ decimal_separator: e.target.value })} size="small" fullWidth>
          <MenuItem value=".">Point (1.25)</MenuItem><MenuItem value=",">Comma (1,25)</MenuItem>
        </TextField>
        <TextField label="Timezone" value={mapping.timezone} onChange={(e) => update({ timezone: e.target.value })} size="small" fullWidth />
        <TextField select id="research-evidence" label="Evidence type" value={mapping.evidence_kind} onChange={(e) => update({ evidence_kind: e.target.value })} size="small" fullWidth>
          <MenuItem value="owner_observation">My observations</MenuItem><MenuItem value="synthetic">Synthetic test data</MenuItem>
          <MenuItem value="external_dataset">External dataset</MenuItem>
        </TextField>
      </Stack>
      <Typography variant="subtitle1">Measurement history</Typography>
      <Typography variant="body2" color="text.secondary">
        Keep unknown history as unknown. Choose a default status or map a column containing measured, estimated, interpolated, calculated or unknown.
        {" "}Blank status cells use the default; formula results are calculated.
      </Typography>
      {Object.entries(measurementLabels).filter(([key]) => mapping.columns[key]).map(([key, label]) => <Stack key={key} direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextField select id={`research-status-${key}`} label={`${label} status`} value={mapping.measurement_statuses?.[key] || "unknown"} fullWidth size="small"
          onChange={(e) => update({ measurement_statuses: { ...mapping.measurement_statuses, [key]: e.target.value as MeasurementStatus } })}>
          {measurementStatuses.map((status) => <MenuItem key={status} value={status}>{status}</MenuItem>)}
        </TextField>
        <TextField select id={`research-status-column-${key}`} label={`${label} status column`} value={mapping.status_columns?.[key] || ""} fullWidth size="small"
          onChange={(e) => {
            const columns = { ...mapping.status_columns };
            if (e.target.value) columns[key] = e.target.value; else delete columns[key];
            update({ status_columns: columns });
          }}>
          <MenuItem value="">Use default for all rows</MenuItem>{sourceColumns.map((column) => <MenuItem key={column} value={column}>{column}</MenuItem>)}
        </TextField>
      </Stack>)}
      {mapping.columns.feed_given_kg && <TextField select id="research-feed-basis" label="Feed entries represent" value={mapping.feed_basis || "unknown"}
        onChange={(e) => update({ feed_basis: e.target.value as Mapping["feed_basis"] })} size="small"
        helperText="Cycle reviews sum daily entries only. Cumulative and unknown entries remain visible without a total.">
        <MenuItem value="unknown">Unknown</MenuItem><MenuItem value="daily">Daily feed supplied</MenuItem><MenuItem value="cumulative">Cumulative feed counter</MenuItem>
      </TextField>}
      <Typography variant="caption">Use the units shown in the field labels. Dates must be Excel dates or ISO text. Blank values remain missing; zero remains zero.</Typography>
      <FormControlLabel control={<Checkbox checked={mapping.acknowledge_cached_formulas}
        onChange={(e) => update({ acknowledge_cached_formulas: e.target.checked })} />} label="I have recalculated the workbook and want to use its cached formula results" />
      <Button variant="outlined" disabled={!name.trim() || validate.isPending} onClick={() => validate.mutate(body, { onSuccess: (result) => setValidation({ key: previewKey, result }) })}>Preview import</Button>
      {preview && <>
        <Alert severity={preview.blocked ? "error" : "success"}>
          {preview.accepted_rows} valid rows · {preview.changes.added} added · {preview.changes.changed} corrected · {preview.changes.deleted} removed in this version
        </Alert>
        {[...preview.errors, ...preview.warnings].slice(0, 20).map((issue, index) => <Typography key={index} variant="body2">{issue.cell}: {issue.reason}</Typography>)}
        {preview.errors.length + preview.warnings.length > 20 && <Typography variant="caption">Showing the first 20 issues. Fix these and preview again.</Typography>}
        <Button variant="contained" disabled={preview.blocked || freeze.isPending} onClick={() => freeze.mutate(body, { onSuccess: (data) => onFrozen(data.id) })}>
          Freeze dataset version
        </Button>
      </>}
      {(validate.error || freeze.error) && <Alert severity="error">{errorText(validate.error || freeze.error)}</Alert>}
    </Stack>
  </Paper>;
}

function RunResults({ id }: { id: string }) {
  const query = useResearchRun(id);
  const action = useResearchAction((operation: string) => researchApi.post(`/runs/${id}/${operation}`));
  const run = query.data;
  if (!id) return <Alert severity="info">Select an experiment to inspect its results and improvement history.</Alert>;
  if (query.isPending) return <CircularProgress aria-label="Loading experiment" />;
  if (query.error) return <Alert severity="error">{errorText(query.error)}</Alert>;
  const result = run.result;
  return <Paper variant="outlined" sx={panel}>
    <Stack spacing={2}>
      <Stack direction="row" spacing={1} sx={{ justifyContent: "space-between", flexWrap: "wrap" }}>
        <Typography variant="h6">Experiment details</Typography><Chip label={run.status} />
      </Stack>
      <Typography>{run.question}</Typography>
      {run.error && <Alert severity="error">{run.error}</Alert>}
      {run.status === "queued" && <Alert severity="info">Waiting for the research worker. Progress will appear automatically.</Alert>}
      <Stack direction="row" spacing={1}>
        {["queued", "running"].includes(run.status) && <Button color="warning" onClick={() => action.mutate("cancel")} disabled={action.isPending}>Cancel run</Button>}
        {["failed", "queued", "running"].includes(run.status) && <Button onClick={() => action.mutate("retry")} disabled={action.isPending}>Retry failed or expired run</Button>}
        <Button onClick={() => exportJson(`experiment-${id}`, run)}>Export full report</Button>
      </Stack>
      {action.error && <Alert severity="error">{errorText(action.error)}</Alert>}
      {result?.selected_test && <>
        <Alert severity="info">{result.claim}</Alert>
        <Alert severity="warning">{result.evaluation_evidence?.warning
          || "Measurement status was not recorded for this historical run. Treat scores as exploratory recorded-series agreement."}</Alert>
        {result.evaluation_evidence && <Typography variant="body2">
          {result.evaluation_evidence.mode === "measured_only" ? "Measured-only evaluation" : "Recorded-series evaluation"}
          {` · Test targets: ${Object.entries(result.evaluation_evidence.target_status_counts.test).map(([status, count]) => `${status}: ${count}`).join(", ")}`}
        </Typography>}
        {!result.fresh_holdout && <Alert severity="warning">This dataset has been evaluated before. Treat the result as exploratory, not a fresh holdout claim.</Alert>}
        <TableContainer><Table size="small" aria-label="Forecast comparison">
          <TableHead><TableRow>
            <TableCell>Model</TableCell><TableCell>Test MAE</TableCell><TableCell>Test RMSE</TableCell><TableCell>Examples</TableCell>
          </TableRow></TableHead>
          <TableBody>
            <TableRow><TableCell>Persistence baseline</TableCell><TableCell>{decimal(result.baseline_test.mae)}</TableCell>
              <TableCell>{decimal(result.baseline_test.rmse)}</TableCell><TableCell>{result.baseline_test.count}</TableCell></TableRow>
            <TableRow><TableCell>Selected policy</TableCell><TableCell>{decimal(result.selected_test.mae)}</TableCell>
              <TableCell>{decimal(result.selected_test.rmse)}</TableCell><TableCell>{result.selected_test.count}</TableCell></TableRow>
          </TableBody>
        </Table></TableContainer>
        <Typography variant="body2">Interval coverage on this test: {decimal((result.uncertainty?.observed_test_coverage || 0) * 100)}%. {result.uncertainty?.warning}</Typography>
        <Typography variant="h6">Improvement history</Typography>
        <TableContainer><Table size="small" aria-label="Candidate history">
          <TableHead><TableRow>
            <TableCell>Generation</TableCell><TableCell>Candidate</TableCell><TableCell>Window</TableCell>
            <TableCell>Selection MAE</TableCell><TableCell>Decision</TableCell>
          </TableRow></TableHead>
          <TableBody>{result.candidates?.map((candidate) => <TableRow key={candidate.id}>
            <TableCell>{candidate.generation + 1}</TableCell><TableCell>{candidate.policy.method}</TableCell>
            <TableCell>{candidate.policy.window} days</TableCell>
            <TableCell>{decimal(candidate.selection_mae)}</TableCell><TableCell>{candidate.accepted_on_selection ? "Selected" : "Not selected"}</TableCell>
          </TableRow>)}</TableBody>
        </Table></TableContainer>
        <Typography variant="h6">Predictions and source cells</Typography>
        <TableContainer sx={{ maxHeight: 280 }}><Table size="small" aria-label="Predictions">
          <TableHead><TableRow>{["Cycle", "Day", "Recorded value", "Status", "Predicted", "Source cell"].map((label) => <TableCell key={label}>{label}</TableCell>)}</TableRow></TableHead>
          <TableBody>{result.selected_test.predictions.slice(0, 100).map((row, index) => <TableRow key={index}>
            <TableCell>{String(row.cycle_id)}</TableCell><TableCell>{String(row.target_day)}</TableCell>
            <TableCell>{decimal(Number(row.actual))}</TableCell>
            <TableCell>{String(row.measurement_status || "unknown")}</TableCell>
            <TableCell>{decimal(Number(row.predicted))}</TableCell><TableCell>{String(row.source)}</TableCell>
          </TableRow>)}</TableBody>
        </Table></TableContainer>
      </>}
      <Typography variant="caption" color="text.secondary">Run {id} · {run.progress.length} recorded events · {run.attempts} execution attempts</Typography>
    </Stack>
  </Paper>;
}

export default function ResearchWorkspace() {
  const query = useResearchWorkspace();
  const [tab, setTab] = useState(0);
  const [sourceId, setSourceId] = useState("");
  const [snapshotId, setSnapshotId] = useState("");
  const [runId, setRunId] = useState("");
  const [question, setQuestion] = useState("Which forecast improves on persistence for these observations?");
  const [target, setTarget] = useState("abw_g");
  const [horizon, setHorizon] = useState(7);
  const [generations, setGenerations] = useState(1);
  const [proposer, setProposer] = useState("deterministic");
  const [measuredOnly, setMeasuredOnly] = useState(false);
  const [reference, setReference] = useState({ title: "", url: "", note: "", kind: "published_finding" });
  const [exportError, setExportError] = useState("");
  const start = useResearchAction((data: unknown) => researchApi.post<Run>("/runs", data));
  const saveReference = useResearchAction((data: unknown) => researchApi.post("/references", data));
  const data = query.data;
  const source = data?.sources.find((item) => item.id === sourceId);
  return <Container maxWidth="xl" sx={{ py: 3 }}>
    <Stack spacing={3}>
      <Box><Stack direction="row" spacing={1} sx={{ alignItems: "center" }}><ScienceOutlinedIcon color="primary" /><Typography variant="h4" sx={{ fontWeight: 700 }}>Research workspace</Typography></Stack>
        <Typography color="text.secondary" sx={{ mt: 1 }}>Understand your aquaculture records, inspect the evidence, and compare reproducible experiments.</Typography></Box>
      {query.isPending && <CircularProgress aria-label="Loading research workspace" />}
      {query.error && <Alert severity="error" action={<Button onClick={() => query.refetch()}>Retry</Button>}>{errorText(query.error)}</Alert>}
      {data && <>
        <Tabs value={tab} onChange={(_, value) => setTab(value)} variant="scrollable" allowScrollButtonsMobile>
          <Tab value={0} label={`Data (${data.snapshots.length})`} /><Tab value={4} label={`Cycle reviews (${data.reviews?.length || 0})`} />
          <Tab value={5} label={`Cycle comparisons (${data.comparisons?.length || 0})`} />
          <Tab value={1} label={`Experiments (${data.runs.filter((run) => !run.kind?.endsWith("rsi")).length})`} />
          <Tab value={2} label={`Research sources (${data.references.length})`} /><Tab value={3} label={`Agent improvement (${data.runs.filter((run) => run.kind?.endsWith("rsi")).length})`} />
        </Tabs>
        {tab === 0 && <Stack spacing={3}>
          <SourceImport googleAvailable={data.capabilities.google_sheets} onSelect={(item) => setSourceId(item.id)} />
          {!!data.sources.length && <TextField select id="research-source" label="Imported source" value={sourceId} onChange={(e) => setSourceId(e.target.value)}>
            <MenuItem value="">Select a source to map</MenuItem>{data.sources.map((item) => <MenuItem key={item.id} value={item.id}>{item.name} · {item.content_hash.slice(0, 8)}</MenuItem>)}
          </TextField>}
          {source && <DatasetMapper key={source.id} source={source} previous={data.snapshots.find((item) => item.source_id === source.id || item.name === source.name.replace(/\.xlsx$/i, ""))}
            onFrozen={(id) => { setSnapshotId(id); setTab(4); }} />}
          <Paper variant="outlined" sx={panel}><Typography variant="h6" gutterBottom>Frozen datasets</Typography>
            {!data.snapshots.length && <Typography color="text.secondary">Upload a workbook to create your first dataset. No example data is mixed into your observations.</Typography>}
            {data.snapshots.map((item) => <Stack key={item.id} direction={{ xs: "column", sm: "row" }} spacing={1} sx={{ justifyContent: "space-between", py: 1.5 }}>
              <Box><Typography sx={{ fontWeight: 600 }}>{item.name}</Typography><Typography variant="caption">{item.row_count} rows · {item.mapping.evidence_kind} · {item.content_hash.slice(0, 12)}</Typography></Box>
              <Stack direction="row" spacing={1} sx={{ flexWrap: "wrap" }}><Button onClick={() => { setSnapshotId(item.id); setTab(4); }}>Review dataset</Button>
                <Button onClick={() => { setSnapshotId(item.id); setTab(1); }}>Use in experiment</Button>
                <Button onClick={async () => { try { exportJson(`dataset-${item.id}`, await researchApi.get(`/snapshots/${item.id}`)); } catch (error) { setExportError(errorText(error)); } }}>Export</Button></Stack>
            </Stack>)}
            {exportError && <Alert severity="error">{exportError}</Alert>}
          </Paper>
        </Stack>}
        {tab === 4 && <CycleReviews snapshots={data.snapshots} reviews={data.reviews || []} initialSnapshotId={snapshotId} />}
        {tab === 5 && <CycleComparisons snapshots={data.snapshots} comparisons={data.comparisons || []} initialSnapshotId={snapshotId} />}
        {tab === 1 && <Stack spacing={3}>
          <Paper variant="outlined" sx={panel}><Stack spacing={2}>
            <Typography variant="h6">Ask a forecasting question</Typography>
            <Typography color="text.secondary">Compare persistence with bounded trend policies. The final test is withheld from candidate selection.</Typography>
            <TextField select id="research-dataset" label="Dataset version" value={snapshotId} onChange={(e) => setSnapshotId(e.target.value)}>
              <MenuItem value="">Select a frozen dataset</MenuItem>{data.snapshots.map((item) => <MenuItem key={item.id} value={item.id}>{item.name} · {item.content_hash.slice(0, 8)}</MenuItem>)}
            </TextField>
            <TextField label="Research question" value={question} onChange={(e) => setQuestion(e.target.value)} multiline minRows={2} />
            <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
              <TextField select id="research-target" label="Forecast measurement" value={target} onChange={(e) => setTarget(e.target.value)} fullWidth>
                {Object.entries(labels).filter(([key]) => ["abw_g", "feed_given_kg", "biomass_kg", "survival_rate", "do_mg_l", "temperature_c"].includes(key))
                  .map(([key, label]) => <MenuItem key={key} value={key}>{label}</MenuItem>)}
              </TextField>
              <TextField label="Horizon (days)" type="number" value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} />
              <TextField label="Search generations" type="number" value={generations} onChange={(e) => setGenerations(Number(e.target.value))} />
              <TextField select id="research-proposer" label="Candidate proposer" value={proposer} onChange={(e) => setProposer(e.target.value)} fullWidth>
                <MenuItem value="deterministic">Local search · no model API cost</MenuItem>
                <MenuItem value="anthropic" disabled={!data.capabilities.anthropic}>AI proposer</MenuItem>
              </TextField>
            </Stack>
            <FormControlLabel control={<Checkbox checked={measuredOnly} onChange={(_, checked) => setMeasuredOnly(checked)} />}
              label="Use only measured history and targets" />
            <Typography variant="body2" color="text.secondary">{measuredOnly
              ? "Uses import labels and excludes estimated, interpolated, calculated and unknown values. Measurement quality still needs review."
              : "Includes all recorded values. Scores describe recorded-series agreement, including uncertain measurement history."}</Typography>
            <Typography variant="caption">Up to 4 candidates per generation, 5 generations, 60 seconds. AI proposals receive aggregate development metrics, not your workbook.</Typography>
            <Button variant="contained" disabled={!snapshotId || question.trim().length < 5 || start.isPending
              || horizon < 1 || horizon > 30 || generations < 1 || generations > 5}
            onClick={() => start.mutate({ snapshot_id: snapshotId, question, target, horizon, generations, proposer, measured_only: measuredOnly },
              { onSuccess: (run) => setRunId(run.id) })}>Run experiment</Button>
            {start.error && <Alert severity="error">{errorText(start.error)}</Alert>}
          </Stack></Paper>
          {!!data.runs.filter((run) => !run.kind?.endsWith("rsi")).length && <TextField select id="research-history" label="Experiment history" value={runId} onChange={(e) => setRunId(e.target.value)}>
            <MenuItem value="">Select an experiment</MenuItem>{data.runs.filter((run) => !run.kind?.endsWith("rsi")).map((run) =>
              <MenuItem key={run.id} value={run.id}>{run.status} · {run.question.slice(0, 70)}</MenuItem>)}
          </TextField>}
          <RunResults id={runId} />
        </Stack>}
        {tab === 3 && <RSIWorkspace workspace={data} />}
        {tab === 2 && <Stack spacing={3}>
          <Paper variant="outlined" sx={panel}><Stack spacing={2}>
            <Typography variant="h6">Keep the evidence behind your questions</Typography>
            <Typography color="text.secondary">Published findings and hypotheses stay separate from your observations. Adding a link does not validate its claims.</Typography>
            <TextField label="Source title" value={reference.title} onChange={(e) => setReference({ ...reference, title: e.target.value })} />
            <TextField label="Source URL" value={reference.url} onChange={(e) => setReference({ ...reference, url: e.target.value })} />
            <TextField label="Finding or research note" value={reference.note} multiline minRows={3} onChange={(e) => setReference({ ...reference, note: e.target.value })} />
            <TextField select id="research-claim" label="Claim type" value={reference.kind} onChange={(e) => setReference({ ...reference, kind: e.target.value })}>
              <MenuItem value="published_finding">Published finding</MenuItem><MenuItem value="hypothesis">Working hypothesis</MenuItem><MenuItem value="owner_note">My note</MenuItem>
            </TextField>
            <Button variant="contained" disabled={!reference.title || !/^https?:\/\//.test(reference.url) || saveReference.isPending}
              onClick={() => saveReference.mutate(reference, { onSuccess: () => setReference({ title: "", url: "", note: "", kind: "published_finding" }) })}>Save research source</Button>
            {saveReference.error && <Alert severity="error">{errorText(saveReference.error)}</Alert>}
          </Stack></Paper>
          {data.references.map((item) => <Paper key={item.id} variant="outlined" sx={panel}>
            <Chip label={item.kind.replace(/_/g, " ")} size="small" sx={{ mb: 1 }} /><Typography variant="h6">
              <a href={item.url} target="_blank" rel="noreferrer">{item.title}</a></Typography><Typography sx={{ whiteSpace: "pre-wrap", mt: 1 }}>{item.note}</Typography>
          </Paper>)}
        </Stack>}
      </>}
    </Stack>
  </Container>;
}
