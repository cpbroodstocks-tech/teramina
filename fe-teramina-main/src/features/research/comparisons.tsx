import { useState } from "react";
import {
  Alert, Box, Button, Checkbox, CircularProgress, FormControlLabel, MenuItem, Paper, Stack,
  Table, TableBody, TableCell, TableContainer, TableHead, TableRow, TextField, Typography,
} from "@mui/material";
import {
  CycleComparisonDetail, CycleComparisonRequest, CycleComparisonSummary, CycleReviewDetail, errorText, exportJson,
  measurementStatuses, researchApi, ReviewMeasurement, Snapshot, useCycleComparison, useResearchAction,
} from "./api";

const panel = { p: { xs: 2, md: 3 }, borderRadius: 3, minWidth: 0 };
const decimal = (value: number | null | undefined) => value == null ? "—" : value.toLocaleString(undefined, { maximumFractionDigits: 4 });

function WeightChart({ comparison }: { comparison: CycleComparisonDetail }) {
  const points = comparison.result.paired_weights;
  if (!points.length) return <Alert severity="info">No shared culture days have weight values meeting this evidence filter.</Alert>;
  const first = points[0].doc;
  const last = points[points.length - 1].doc;
  const maximum = Math.max(1, ...points.flatMap((point) => [point.left.value || 0, point.right.value || 0]));
  const x = (day: number) => 105 + (day - first) / Math.max(1, last - first) * 510;
  const y = (weight: number) => 185 - weight / maximum * 160;
  return <Box sx={{ maxWidth: 900 }}>
    <Typography variant="subtitle1">Recorded weights on shared culture days</Typography>
    <Box component="svg" role="img" aria-label="Left and right recorded weight on shared culture days" viewBox="0 0 640 265"
      sx={{ width: "100%", "& text": { fontSize: { xs: 24, sm: 12 } } }}>
      <line x1="105" y1="25" x2="105" y2="185" stroke="currentColor" /><line x1="105" y1="185" x2="615" y2="185" stroke="currentColor" />
      <text x="95" y="30" textAnchor="end" fill="currentColor">{decimal(maximum)}</text>
      <text x="95" y="190" textAnchor="end" fill="currentColor">0</text>
      <text x="105" y="215" fill="currentColor">{first}</text>
      {last !== first && <text x="615" y="215" textAnchor="end" fill="currentColor">{last}</text>}
      <text x="335" y="255" textAnchor="middle" fill="currentColor">Day of culture · weight in grams</text>
      {(["left", "right"] as const).map((side) => <g key={side}>
        <polyline points={points.map((point) => `${x(point.doc)},${y(point[side].value!)}`).join(" ")}
          fill="none" stroke={side === "left" ? "#1976d2" : "#b26a00"} strokeWidth="2" />
        {points.map((point) => <circle key={point.doc} cx={x(point.doc)} cy={y(point[side].value!)} r="3.5"
          fill={side === "left" ? "#1976d2" : "#b26a00"}>
          <title>{side} · day {point.doc}: {decimal(point[side].value)} g · {point[side].status} · {point[side].source}</title>
        </circle>)}
      </g>)}
    </Box>
    <Typography variant="caption" color="text.secondary">Blue: left · amber: right. Lines connect recorded values across gaps; their history is shown below.</Typography>
  </Box>;
}

function SourceValue({ point }: { point: ReviewMeasurement }) {
  return <><Typography variant="body2">{decimal(point.value)}{point.value !== null && !point.included && " (excluded)"}</Typography>
    <Typography variant="caption" sx={{ display: "block" }}>{point.value === null ? "missing" : point.status}</Typography>
    <Typography variant="caption" sx={{ display: "block", overflowWrap: "anywhere" }}>{point.source || "—"}</Typography></>;
}

function SideEvidence({ side, review }: { side: string; review: CycleReviewDetail }) {
  const { coverage, weight, feed, observations } = review.result;
  return <Box component="section" aria-label={`${side} cycle evidence`} sx={{ minWidth: 0 }}>
    <Stack spacing={1}>
      <Typography variant="subtitle1">{side}: {review.cycle_id}</Typography>
      <Typography variant="body2" sx={{ overflowWrap: "anywhere" }}>{review.snapshot_name} · version {review.provenance.snapshot_hash.slice(0, 12)}</Typography>
      <Typography variant="body2">{coverage.recorded_days} of {coverage.expected_days} culture days have rows · {coverage.missing_days} missing days.</Typography>
      <Typography variant="body2">Weight: {weight.recorded_count} recorded, {weight.used_count} included.</Typography>
      <Typography variant="body2">Weight history: {measurementStatuses.filter((status) => weight.statuses[status])
        .map((status) => `${status} ${weight.statuses[status]}`).join(" · ") || "no recorded weights"}.</Typography>
      <Typography variant="body2">Feed: {feed.mapped ? `${feed.basis} entries · ${feed.used_count} included` : "not mapped"}.</Typography>
      <Typography variant="body2">Included daily feed sum: {decimal(feed.total_kg)} kg · {feed.complete_daily_coverage ? "Complete daily coverage" : "Complete period total unavailable"}.</Typography>
      <Box component="details"><Typography component="summary" sx={{ cursor: "pointer" }}>Inspect {side.toLowerCase()} source records</Typography>
        <TableContainer sx={{ maxHeight: 330 }}><Table size="small" aria-label={`${side} source records`} sx={{ minWidth: 390 }}>
          <TableHead><TableRow><TableCell>Day</TableCell><TableCell>Weight (g), history and source</TableCell>
            <TableCell>Feed (kg), history and source</TableCell></TableRow></TableHead>
          <TableBody>{observations.map((row) => <TableRow key={row.record_id}>
            <TableCell>{row.doc}<Typography variant="caption" sx={{ display: "block" }}>{row.day_source}</Typography></TableCell>
            <TableCell><SourceValue point={row.abw_g} /></TableCell><TableCell><SourceValue point={row.feed_given_kg} /></TableCell>
          </TableRow>)}</TableBody>
        </Table></TableContainer>
        {review.result.limitations.map((text) => <Typography key={text} variant="body2" sx={{ mt: 1 }}>{text}</Typography>)}
        {!!review.result.import_warnings.length && <Box sx={{ mt: 1 }}><Typography variant="subtitle2">Dataset import warnings</Typography>
          {review.result.import_warnings.map((warning, index) => <Typography key={index} variant="body2">{warning.cell}: {warning.reason}</Typography>)}</Box>}
      </Box>
    </Stack>
  </Box>;
}

function ComparisonResults({ comparison }: { comparison: CycleComparisonDetail }) {
  const { result } = comparison;
  const weight = result.weight;
  return <Paper variant="outlined" sx={panel}><Stack spacing={2}>
    <Stack direction={{ xs: "column", sm: "row" }} spacing={1} sx={{ justifyContent: "space-between", alignItems: { sm: "center" } }}>
      <Box><Typography variant="h6">Saved cycle comparison</Typography>
        <Typography color="text.secondary">Days {comparison.period.start_day}–{comparison.period.end_day} · {comparison.measured_only ? "Measured values only" : "All recorded values"}</Typography></Box>
      <Button onClick={() => exportJson(`cycle-comparison-${comparison.id}`, comparison)}>Export cycle comparison</Button>
    </Stack>
    <Typography variant="body2">Every difference is right minus left. Changes use the same included culture-day endpoints in both records.</Typography>
    <Typography variant="body2">{weight.matched_days} shared weight days · {decimal(weight.first_day)} to {decimal(weight.last_day)} · {decimal(weight.elapsed_days)} elapsed days.
      {" "}Included days without a match: left {weight.left_unmatched_days}, right {weight.right_unmatched_days}.</Typography>
    <TableContainer><Table size="small" aria-label="Matched cycle weight changes">
      <TableHead><TableRow><TableCell>Recorded change</TableCell><TableCell>Left</TableCell><TableCell>Right</TableCell>
        <TableCell>Right minus left</TableCell></TableRow></TableHead>
      <TableBody><TableRow><TableCell>Endpoint change (g)</TableCell><TableCell>{decimal(weight.left_change_g)}</TableCell>
        <TableCell>{decimal(weight.right_change_g)}</TableCell><TableCell>{decimal(weight.difference_in_change_g)}</TableCell></TableRow>
      <TableRow><TableCell>Change per elapsed day (g/day)</TableCell><TableCell>{decimal(weight.left_average_daily_change_g)}</TableCell>
        <TableCell>{decimal(weight.right_average_daily_change_g)}</TableCell>
        <TableCell>{decimal(weight.difference_in_average_daily_change_g)}</TableCell></TableRow></TableBody>
    </Table></TableContainer>
    <Typography variant="body2">Last shared-day weight difference: {decimal(weight.last_difference_g)} g.</Typography>
    <Typography variant="body2">Daily feed difference: {result.feed.comparable ? `${decimal(result.feed.difference_kg)} kg` : "unavailable"}. {result.feed.reason}</Typography>
    <WeightChart comparison={comparison} />
    <Box><Typography variant="subtitle1" gutterBottom>What limits this comparison</Typography>
      <Stack spacing={1}>{result.limitations.map((text) => <Alert key={text} severity="info">{text}</Alert>)}</Stack></Box>
    <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 3 }}>
      <SideEvidence side="Left" review={comparison.left_review} /><SideEvidence side="Right" review={comparison.right_review} />
    </Box>
    {!!result.paired_weights.length && <Box><Typography variant="subtitle1">Shared included weights and source cells</Typography>
      <TableContainer sx={{ maxHeight: 390 }}><Table stickyHeader size="small" aria-label="Shared cycle weights" sx={{ minWidth: 620 }}>
        <TableHead><TableRow><TableCell>Culture day</TableCell><TableCell>Left weight (g)</TableCell><TableCell>Right weight (g)</TableCell>
          <TableCell>Right minus left (g)</TableCell></TableRow></TableHead>
        <TableBody>{result.paired_weights.map((point) => <TableRow key={point.doc}>
          <TableCell>{point.doc}</TableCell><TableCell><SourceValue point={point.left} /></TableCell>
          <TableCell><SourceValue point={point.right} /></TableCell><TableCell>{decimal(point.difference_g)}</TableCell>
        </TableRow>)}</TableBody>
      </Table></TableContainer></Box>}
    <Typography variant="caption" color="text.secondary">Saved {new Date(comparison.created_at).toLocaleString()}. Selecting revised datasets creates a comparison tied to those versions; this saved result is preserved.</Typography>
  </Stack></Paper>;
}

export default function CycleComparisons({ snapshots, comparisons, initialSnapshotId }: {
  snapshots: Snapshot[]; comparisons: CycleComparisonSummary[]; initialSnapshotId: string;
}) {
  const [leftId, setLeftId] = useState(initialSnapshotId || snapshots[0]?.id || "");
  const [rightId, setRightId] = useState(snapshots[1]?.id || snapshots[0]?.id || "");
  const [leftCycle, setLeftCycle] = useState("");
  const [rightCycle, setRightCycle] = useState("");
  const [startDay, setStartDay] = useState("");
  const [endDay, setEndDay] = useState("");
  const [measuredOnly, setMeasuredOnly] = useState(false);
  const [comparisonId, setComparisonId] = useState("");
  const leftCycles = snapshots.find((item) => item.id === leftId)?.cycle_ids || [];
  const rightCycles = snapshots.find((item) => item.id === rightId)?.cycle_ids || [];
  const left = leftCycles.includes(leftCycle) ? leftCycle : leftCycles[0] || "";
  const right = rightCycles.includes(rightCycle) ? rightCycle : rightCycles[leftId === rightId ? 1 : 0] || rightCycles[0] || "";
  const action = useResearchAction((data: CycleComparisonRequest) => researchApi.post<CycleComparisonDetail>("/comparisons", data));
  const query = useCycleComparison(comparisonId);
  const history = action.data && !comparisons.some((item) => item.id === action.data.id) ? [action.data, ...comparisons] : comparisons;
  const validDay = (value: string) => !value || (Number.isInteger(Number(value)) && Number(value) >= 1);
  const validRange = validDay(startDay) && validDay(endDay) && (!startDay || !endDay || Number(startDay) <= Number(endDay));
  return <Stack spacing={3} sx={{ minWidth: 0 }}>
    <Paper variant="outlined" sx={panel}><Stack spacing={2}>
      <Typography variant="h6">Compare cycle records</Typography>
      <Typography color="text.secondary">Choose two frozen versions and cycles. An empty range uses their overlapping culture days; an explicit range must fit that overlap.</Typography>
      {!snapshots.length && <Alert severity="info">Import and freeze a dataset in Data to compare cycles.</Alert>}
      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 2 }}>
        {([{ side: "Left", id: leftId, setId: setLeftId, cycle: left, setCycle: setLeftCycle, cycles: leftCycles },
          { side: "Right", id: rightId, setId: setRightId, cycle: right, setCycle: setRightCycle, cycles: rightCycles }]).map((selection) => <Stack key={selection.side} spacing={2}>
          <TextField select id={`comparison-${selection.side.toLowerCase()}-dataset`} label={`${selection.side} dataset version`} value={selection.id}
            onChange={(event) => { selection.setId(event.target.value); selection.setCycle(""); }}>
            <MenuItem value="">Select a frozen dataset</MenuItem>{snapshots.map((item) => <MenuItem key={item.id} value={item.id}>
              {item.name} · {item.content_hash.slice(0, 8)}</MenuItem>)}
          </TextField>
          <TextField select id={`comparison-${selection.side.toLowerCase()}-cycle`} label={`${selection.side} cycle`} value={selection.cycle}
            onChange={(event) => selection.setCycle(event.target.value)}>
            {!selection.cycles.length && <MenuItem value="">Select a dataset first</MenuItem>}
            {selection.cycles.map((id) => <MenuItem key={id} value={id}>{id}</MenuItem>)}
          </TextField>
        </Stack>)}
      </Box>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextField label="Compare from culture day (optional)" type="number" value={startDay} onChange={(event) => setStartDay(event.target.value)} fullWidth />
        <TextField label="Compare through culture day (optional)" type="number" value={endDay} onChange={(event) => setEndDay(event.target.value)} fullWidth />
      </Stack>
      {!validRange && <Alert severity="error">Use positive whole culture days, with the start no later than the end.</Alert>}
      <FormControlLabel control={<Checkbox checked={measuredOnly} onChange={(event) => setMeasuredOnly(event.target.checked)} />}
        label="Compare only values labelled measured" />
      <Button variant="contained" disabled={!leftId || !rightId || !left || !right || !validRange || action.isPending} onClick={() => action.mutate({
        left_snapshot_id: leftId, right_snapshot_id: rightId, left_cycle_id: left, right_cycle_id: right, measured_only: measuredOnly,
        ...(startDay ? { start_day: Number(startDay) } : {}), ...(endDay ? { end_day: Number(endDay) } : {}),
      }, { onSuccess: (comparison) => setComparisonId(comparison.id) })}>{action.isPending ? "Creating comparison…" : "Compare cycles"}</Button>
      {action.error && <Alert severity="error">{errorText(action.error)}</Alert>}
    </Stack></Paper>
    {!!history.length && <TextField select id="cycle-comparison-history" label="Saved cycle comparisons" value={comparisonId}
      onChange={(event) => setComparisonId(event.target.value)}>
      <MenuItem value="">Select a saved comparison</MenuItem>{history.map((item) => <MenuItem key={item.id} value={item.id}>
        {item.left_snapshot_name} / {item.left_cycle_id} → {item.right_snapshot_name} / {item.right_cycle_id} · days {item.period.start_day}–{item.period.end_day}
        {" "}· {item.measured_only ? "measured only" : "all recorded"} · {item.id.slice(0, 8)}
      </MenuItem>)}
    </TextField>}
    {comparisonId && query.isPending && <CircularProgress aria-label="Loading cycle comparison" />}
    {query.error && <Alert severity="error">{errorText(query.error)}</Alert>}
    {query.data && <ComparisonResults comparison={query.data} />}
  </Stack>;
}
