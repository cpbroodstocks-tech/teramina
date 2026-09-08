import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  TextField,
  Typography,
} from "@mui/material";
import { useToastStore } from "store/toast.store";
import { useDashboardContextStore } from "store/dashboard-context.store";
import { useCreateControlLoop } from "components/agent-chat/queries";
import { useFeedingRecommendation, useFeedingScenario, useOverrideFeedingRecommendation } from "features/cycle-detail/queries";

const FeedingRecommendation = () => {
  const { cycle_id } = useParams();
  const { setToast } = useToastStore();
  const [showOverrideForm, setShowOverrideForm] = useState(false);
  const [overrideKg, setOverrideKg] = useState("");
  const [overrideReason, setOverrideReason] = useState("");
  const [overrideRecorded, setOverrideRecorded] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const context = useDashboardContextStore();

  const { data: currentData, isLoading } = useFeedingRecommendation(cycle_id);
  const [scenario, setScenario] = useState(null);
  const [assumptions, setAssumptions] = useState({});
  const [scenarioError, setScenarioError] = useState("");
  const [nextCheck, setNextCheck] = useState("");
  const { mutateAsync: generateScenario, isPending: generatingScenario } = useFeedingScenario(cycle_id);
  const data = scenario || currentData;
  const handleScenario = async () => {
    setScenarioError("");
    try {
      const values = Object.fromEntries(Object.entries(assumptions).filter(([, value]) => value !== "").map(([key, value]) => [key, Number(value)]));
      setScenario(await generateScenario({ doc: currentData.doc, ...values }));
      setAccepted(false);
    } catch {
      setScenarioError("Could not generate scenario. Check that assumptions are valid numbers.");
    }
  };
  const { mutate: override, isPending: submitting } = useOverrideFeedingRecommendation(cycle_id);
  const { mutateAsync: createControlLoop, isPending: recordingAction } = useCreateControlLoop();

  const recordFeedingAction = async (action, reason) => {
    await createControlLoop({
      farm_id: context.farm_id,
      pond_id: context.pond_id,
      cycle_id,
      source_type: "recommendation",
      source_id: data?.id || `feeding:${cycle_id}:${data?.doc || "today"}`,
      request_id: `feeding-action:${data?.id || cycle_id}:${action}`,
      source_snapshot: data?.input_snapshot || {},
      action,
      reason,
      expected_benefit: data?.adjustment_reason || "Follow the recommended feeding plan",
      next_check_at: new Date(nextCheck).toISOString(),
      tradeoff: "Experimental estimate: feeding changes may affect growth, costs and water quality",
      success_signal: "Feed response and water quality remain within the expected range",
      confidence: "medium",
    });
  };

  const handleAccept = async () => {
    try {
      await recordFeedingAction(
        `Feed ${data.recommended_ration_kg} kg`,
        data.adjustment_reason || "Accepted daily feeding recommendation",
      );
      setAccepted(true);
      setToast({ open: true, variant: "success", text: "Recommendation accepted and follow-up scheduled" });
    } catch {
      setToast({ open: true, variant: "error", text: "Failed to record recommendation action" });
    }
  };

  const handleOverrideSubmit = () => {
    override(
      { doc: data?.doc, recommendation_id: data?.id, actual_kg: parseFloat(overrideKg), override_reason: overrideReason },
      {
        onSuccess: async () => {
          let followUpRecorded = true;
          try {
            await recordFeedingAction(
              `Feed ${parseFloat(overrideKg)} kg instead of ${data?.recommended_ration_kg} kg`,
              overrideReason || "Operator override",
            );
          } catch {
            followUpRecorded = false;
          }
          setOverrideRecorded(true);
          setShowOverrideForm(false);
          setToast({
            open: true,
            variant: followUpRecorded ? "success" : "warning",
            text: followUpRecorded ? "Override recorded and follow-up scheduled" : "Override recorded, but follow-up could not be scheduled",
          });
        },
        onError: () => setToast({ open: true, variant: "error", text: "Failed to record override" }),
      }
    );
  };

  if (isLoading) {
    return (
      <Box style={{ display: "flex", justifyContent: "center", padding: 32 }}>
        <CircularProgress />
      </Box>
    );
  }

  if (!data) return null;

  return (
    <Box style={{ padding: "16px 0" }}>
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>Today&apos;s Feeding Recommendation</Typography>

          <Alert severity="warning" sx={{ mb: 2 }}>
            {data.status === "assumed_scenario" ? "Assumed scenario" : "Experimental suggestion"}. Predictive uncertainty is uncalibrated.
          </Alert>
          {data.input_snapshot && Object.entries(data.input_snapshot).map(([key, metric]) => (
            <Typography variant="caption" display="block" key={key}>
              {key}: {metric.value ?? "Unknown"} {metric.unit} · {metric.observed_at || "Date unknown"} · {metric.provenance}
            </Typography>
          ))}
          {currentData?.missing_inputs?.length > 0 && (
            <Box sx={{ my: 2 }}>
              <Typography>Record new measurements or explicitly enter assumptions for a hypothetical scenario.</Typography>
              {currentData.missing_inputs.map((key) => (
                <TextField key={key} label={`Assumed ${key}`} type="number" value={assumptions[key] ?? ""}
                  onChange={(event) => setAssumptions((prev) => ({ ...prev, [key]: event.target.value }))} size="small" sx={{ m: 0.5 }} />
              ))}
              <Button onClick={handleScenario} disabled={generatingScenario || currentData.missing_inputs.some((key) => !String(assumptions[key] ?? "").trim())}>
                Generate assumed scenario
              </Button>
              {scenarioError && <Alert severity="error">{scenarioError}</Alert>}
            </Box>
          )}
          <TextField label="Confirm next check (local time)" type="datetime-local" value={nextCheck}
            onChange={(event) => setNextCheck(event.target.value)} slotProps={{ inputLabel: { shrink: true } }} sx={{ my: 2 }} />
          {data.ml_comparison && <Alert severity="info">Experimental historical-behavior comparison: {data.ml_comparison.recommended_kg} kg. This does not establish an improved outcome.</Alert>}
          <Typography variant="h3" style={{ fontWeight: 700, marginBottom: 4 }}>
            {data.recommended_ration_kg ?? "Measurement needed"} <span style={{ fontSize: 18 }}>kg</span>
          </Typography>

          {data.adjustment_reason && (
            <Typography variant="body2" color="textSecondary" style={{ marginBottom: 8 }}>
              {data.adjustment_reason}
            </Typography>
          )}

          <Button component={Link} to={`/advisory/intake/farm-diagnostic-review?${new URLSearchParams({ farm_id: context.farm_id || "", pond_id: context.pond_id || "", cycle_id, recommendation_id: data.id || "" })}`}>
            Request expert review
          </Button>
          {data.model_layer && (
            <Typography variant="body2" style={{ marginBottom: 8 }}>
              Model: <strong>{data.model_layer}</strong>
            </Typography>
          )}

          {overrideRecorded || accepted ? (
            <Typography variant="body2" color="success.main">
              {overrideRecorded ? "Override recorded" : "Recommendation accepted; follow-up scheduled"}
            </Typography>
          ) : (
            <Box style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <Button
                variant="outlined"
                color="success"
                onClick={handleAccept}
                disabled={recordingAction || !nextCheck || data.recommended_ration_kg == null}
              >
                {recordingAction ? "Recording..." : "Accept"}
              </Button>
              <Button variant="text" onClick={() => setShowOverrideForm((prev) => !prev)}>
                Override
              </Button>
            </Box>
          )}

          {showOverrideForm && !overrideRecorded && (
            <Box style={{ marginTop: 16, padding: 12, border: "1px solid #e0e0e0", borderRadius: 8, display: "flex", flexDirection: "column", gap: 12 }}>
              <TextField
                label="Actual kg"
                type="number"
                size="small"
                value={overrideKg}
                onChange={(e) => setOverrideKg(e.target.value)}
                style={{ width: 160 }}
              />
              <TextField
                label="Reason"
                size="small"
                value={overrideReason}
                onChange={(e) => setOverrideReason(e.target.value)}
                fullWidth
              />
              <Box style={{ display: "flex", gap: 8 }}>
                <Button variant="contained" size="small" onClick={handleOverrideSubmit} disabled={submitting || !overrideKg || Number(overrideKg) < 0 || !nextCheck}>
                  {submitting ? <CircularProgress size={16} /> : "Submit"}
                </Button>
                <Button variant="text" size="small" onClick={() => setShowOverrideForm(false)}>
                  Cancel
                </Button>
              </Box>
            </Box>
          )}
        </CardContent>
      </Card>
    </Box>
  );
};

export default FeedingRecommendation;
