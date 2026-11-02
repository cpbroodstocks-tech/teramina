import { useState } from "react";
import {
  Alert, Box, Button, Checkbox, Chip, CircularProgress, FormControlLabel, MenuItem, Paper, Stack,
  Table, TableBody, TableCell, TableContainer, TableHead, TableRow, TextField, Typography,
} from "@mui/material";
import {
  CycleReviewDetail, CycleReviewRequest, CycleReviewSummary, errorText, exportJson, measurementStatuses,
  researchApi, ReviewObservation, Snapshot, useCycleReview, useResearchAction,
} from "./api";

const panel = { p: { xs: 2, md: 3 }, borderRadius: 3, minWidth: 0 };
const decimal = (value: number | null | undefined) => value == null ? "—" : value.toLocaleString(undefined, { maximumFractionDigits: 4 });

function WeightChart({ rows }: { rows: ReviewObservation[] }) {
  const points = rows.filter((row) => row.abw_g.included);
  if (!points.length) return <Alert severity="info">No weight values meet the selected evidence filter.</Alert>;
  const first = points[0].doc;
  const span = Math.max(1, points[points.length - 1].doc - first);
  const maximum = Math.max(1, ...points.map((row) => row.abw_g.value || 0));
  const x = (day: number) => 55 + (day - first) / span * 560;
  const y = (weight: number) => 185 - weight / maximum * 160;
  return <Box sx={{ maxWidth: 900 }}>
    <Typography variant="subtitle1">Recorded average weight</Typography>
    <Box component="svg" role="img" aria-label="Recorded average weight by culture day" viewBox="0 0 640 265"
      sx={{ width: "100%", "& text": { fontSize: { xs: 24, sm: 12 } } }}>
      <line x1="55" y1="25" x2="55" y2="185" stroke="currentColor" />
      <line x1="55" y1="185" x2="615" y2="185" stroke="currentColor" />
      <text x="45" y="30" textAnchor="end" fontSize="12" fill="currentColor">{decimal(maximum)}</text>
      <text x="45" y="190" textAnchor="end" fontSize="12" fill="currentColor">0</text>
      <text x="55" y="205" fontSize="12" fill="currentColor">{first}</text>
      {points.length > 1 && <text x="615" y="205" textAnchor="end" fontSize="12" fill="currentColor">{points[points.length - 1].doc}</text>}
      <text x="335" y="255" textAnchor="middle" fontSize="12" fill="currentColor">Day of culture · weight in grams</text>
      <polyline points={points.map((row) => `${x(row.doc)},${y(row.abw_g.value!)}`).join(" ")} fill="none" stroke="#1976d2" strokeWidth="2" />
      {points.map((row) => <circle key={row.record_id} cx={x(row.doc)} cy={y(row.abw_g.value!)} r="3.5"
        fill={row.abw_g.status === "measured" ? "#1976d2" : "#b26a00"}>
        <title>Day {row.doc}: {decimal(row.abw_g.value)} g · {row.abw_g.status} · {row.abw_g.source}</title>
      </circle>)}
    </Box>
    <Typography variant="caption" color="text.secondary">Blue points are labelled measured; amber points have another status. Lines connect recorded values across gaps.</Typography>
  </Box>;
}

function ReviewResults({ review }: { review: CycleReviewDetail }) {
  const result = review.result;
  return <Paper variant="outlined" sx={panel}>
    <Stack spacing={2}>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={1} sx={{ justifyContent: "space-between", alignItems: { sm: "center" } }}>
        <Box><Typography variant="h6">Saved cycle review · {review.cycle_id}</Typography>
          <Typography color="text.secondary">{review.snapshot_name} · days {review.period.start_day}–{review.period.end_day}</Typography></Box>
        <Button onClick={() => exportJson(`cycle-review-${review.id}`, review)}>Export cycle review</Button>
      </Stack>
      <Stack direction="row" spacing={1} sx={{ flexWrap: "wrap", gap: 1 }}>
        <Chip size="small" label={review.measured_only ? "Measured values only" : "All recorded values"} />
        <Chip size="small" label={review.provenance.evidence_kind.replace(/_/g, " ")} />
      </Stack>
      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", sm: "repeat(3, 1fr)" }, gap: 2 }}>
        <Box><Typography color="text.secondary">Recorded weight change</Typography><Typography variant="h5">{decimal(result.weight.change_g)} g</Typography>
          <Typography variant="caption">{result.weight.used_count} included weights · {decimal(result.weight.elapsed_days)} elapsed days</Typography></Box>
        <Box><Typography color="text.secondary">Average change per day</Typography><Typography variant="h5">{decimal(result.weight.average_daily_change_g)} g/day</Typography>
          <Typography variant="caption">Calculated between included endpoints</Typography></Box>
        <Box><Typography color="text.secondary">Recorded daily feed sum</Typography><Typography variant="h5">{decimal(result.feed.total_kg)} kg</Typography>
          <Typography variant="caption">{result.feed.basis} entries · {result.feed.complete_daily_coverage ? "Complete daily coverage" : "Complete period total unavailable"}</Typography></Box>
      </Box>
      <Typography variant="body2">{result.coverage.recorded_days} of {result.coverage.expected_days} culture days have rows · {result.coverage.missing_days} missing days.
        {" "}Weight: {result.weight.recorded_count} recorded, {result.weight.used_count} used. Feed: {result.feed.recorded_count} recorded, {result.feed.used_count} used.</Typography>
      <Typography variant="body2" sx={{ overflowWrap: "anywhere" }}>Weight endpoints: {result.weight.first?.source || "—"} → {result.weight.last?.source || "—"}.</Typography>
      <WeightChart rows={result.observations} />
      <Box><Typography variant="subtitle1" gutterBottom>What limits this review</Typography>
        <Stack spacing={1}>{result.limitations.map((text) => <Alert key={text} severity="info">{text}</Alert>)}</Stack></Box>
      <Box><Typography variant="subtitle1" gutterBottom>Measurement history</Typography>
        <Typography variant="body2">Statuses are declared during import. They are not independent verification of how a value was obtained.</Typography>
        <TableContainer><Table size="small" aria-label="Measurement history counts">
          <TableHead><TableRow><TableCell>Status</TableCell><TableCell>Weight values</TableCell><TableCell>Feed values</TableCell></TableRow></TableHead>
          <TableBody>{measurementStatuses.map((status) => <TableRow key={status}><TableCell>{status}</TableCell>
            <TableCell>{result.weight.statuses[status]}</TableCell><TableCell>{result.feed.statuses[status]}</TableCell></TableRow>)}</TableBody>
        </Table></TableContainer>
      </Box>
      <Box><Typography variant="subtitle1" gutterBottom>Recorded values and source cells</Typography>
        <TableContainer sx={{ maxHeight: 440 }}><Table stickyHeader size="small" aria-label="Cycle review observations" sx={{ minWidth: 760 }}>
          <TableHead><TableRow>{["Day", "Weight (g)", "Weight status", "Weight source", "Feed (kg)", "Feed status", "Feed source"].map((label) =>
            <TableCell key={label}>{label}</TableCell>)}</TableRow></TableHead>
          <TableBody>{result.observations.map((row) => <TableRow key={row.record_id}>
            <TableCell>{row.doc}</TableCell>
            {(["abw_g", "feed_given_kg"] as const).map((field) => <CellGroup key={field} point={row[field]} />)}
          </TableRow>)}</TableBody>
        </Table></TableContainer>
        <Typography variant="caption">Excluded values remain visible. The export includes original values, formulas, daily-change calculations and their source references.</Typography>
      </Box>
      {!!result.import_warnings.length && <Box><Typography variant="subtitle1">Dataset import warnings</Typography>
        {result.import_warnings.map((warning, index) => <Typography key={index} variant="body2">{warning.cell}: {warning.reason}</Typography>)}</Box>}
      <Typography variant="caption" color="text.secondary" sx={{ overflowWrap: "anywhere" }}>
        Dataset {review.provenance.snapshot_hash.slice(0, 12)} · source {review.provenance.source_name} · saved {new Date(review.created_at).toLocaleString()}
      </Typography>
    </Stack>
  </Paper>;
}

function CellGroup({ point }: { point: ReviewObservation["abw_g"] }) {
  return <><TableCell>{decimal(point.value)}{point.value !== null && !point.included && " (excluded)"}</TableCell>
    <TableCell>{point.value === null ? "missing" : point.status}</TableCell>
    <TableCell sx={{ overflowWrap: "anywhere" }}>{point.source || "—"}{point.formula && <Typography variant="caption" sx={{ display: "block" }}>{point.formula}</Typography>}</TableCell></>;
}

export default function CycleReviews({ snapshots, reviews, initialSnapshotId }: {
  snapshots: Snapshot[]; reviews: CycleReviewSummary[]; initialSnapshotId: string;
}) {
  const [snapshotId, setSnapshotId] = useState(initialSnapshotId || snapshots[0]?.id || "");
  const [cycleId, setCycleId] = useState("");
  const [startDay, setStartDay] = useState("");
  const [endDay, setEndDay] = useState("");
  const [measuredOnly, setMeasuredOnly] = useState(false);
  const [reviewId, setReviewId] = useState("");
  const snapshot = snapshots.find((item) => item.id === snapshotId);
  const cycles = snapshot?.cycle_ids || [];
  const cycle = cycles.includes(cycleId) ? cycleId : cycles[0] || "";
  const action = useResearchAction((data: CycleReviewRequest) => researchApi.post<CycleReviewDetail>("/reviews", data));
  const query = useCycleReview(reviewId);
  const validDay = (value: string) => !value || (Number.isInteger(Number(value)) && Number(value) >= 1);
  const validRange = validDay(startDay) && validDay(endDay) && (!startDay || !endDay || Number(startDay) <= Number(endDay));
  return <Stack spacing={3} sx={{ minWidth: 0 }}>
    <Paper variant="outlined" sx={panel}><Stack spacing={2}>
      <Typography variant="h6">Understand a cycle</Typography>
      <Typography color="text.secondary">Review recorded growth, interpretable feed totals and the limits of your data. Reviews use a frozen dataset and are saved for later inspection.</Typography>
      {!snapshots.length && <Alert severity="info">Import and freeze a dataset in Data to create a cycle review.</Alert>}
      <TextField select id="cycle-review-dataset" label="Review dataset version" value={snapshotId} onChange={(event) => {
        setSnapshotId(event.target.value); setCycleId(""); setStartDay(""); setEndDay("");
      }}>
        <MenuItem value="">Select a frozen dataset</MenuItem>{snapshots.map((item) => <MenuItem key={item.id} value={item.id}>{item.name} · {item.content_hash.slice(0, 8)}</MenuItem>)}
      </TextField>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextField select id="cycle-review-cycle" label="Review cycle" value={cycle} onChange={(event) => setCycleId(event.target.value)} fullWidth>
          {!cycles.length && <MenuItem value="">Select a dataset first</MenuItem>}{cycles.map((id) => <MenuItem key={id} value={id}>{id}</MenuItem>)}
        </TextField>
        <TextField label="From culture day (optional)" type="number" value={startDay} onChange={(event) => setStartDay(event.target.value)} fullWidth />
        <TextField label="Through culture day (optional)" type="number" value={endDay} onChange={(event) => setEndDay(event.target.value)} fullWidth />
      </Stack>
      {!validRange && <Alert severity="error">Use positive whole culture days, with the start no later than the end.</Alert>}
      <FormControlLabel control={<Checkbox checked={measuredOnly} onChange={(event) => setMeasuredOnly(event.target.checked)} />}
        label="Use only values labelled measured" />
      <Button variant="contained" disabled={!snapshotId || !cycle || !validRange || action.isPending} onClick={() => action.mutate({
        snapshot_id: snapshotId, cycle_id: cycle, measured_only: measuredOnly,
        ...(startDay ? { start_day: Number(startDay) } : {}), ...(endDay ? { end_day: Number(endDay) } : {}),
      }, { onSuccess: (review) => setReviewId(review.id) })}>{action.isPending ? "Creating review…" : "Review cycle"}</Button>
      {action.error && <Alert severity="error">{errorText(action.error)}</Alert>}
    </Stack></Paper>
    {!!reviews.length && <TextField select id="cycle-review-history" label="Saved cycle reviews" value={reviewId} onChange={(event) => setReviewId(event.target.value)}>
      <MenuItem value="">Select a saved review</MenuItem>{reviews.map((review) => <MenuItem key={review.id} value={review.id}>
        {review.snapshot_name} · {review.cycle_id} · days {review.period.start_day}–{review.period.end_day} · {review.measured_only ? "measured only" : "all recorded"} · {review.id.slice(0, 8)}
      </MenuItem>)}
    </TextField>}
    {reviewId && query.isPending && <CircularProgress aria-label="Loading cycle review" />}
    {query.error && <Alert severity="error">{errorText(query.error)}</Alert>}
    {query.data && <ReviewResults review={query.data} />}
  </Stack>;
}
