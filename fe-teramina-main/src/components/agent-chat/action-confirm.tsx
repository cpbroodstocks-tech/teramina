import { useState } from "react";
import { Alert, Box, Button, TextField, Typography } from "@mui/material";
import { useCreateControlLoop } from "./queries";

type Props = {
  farmId: string; pondId?: string; cycleId?: string; sourceId: string;
  action: string; reason?: string; tradeoff?: string; successSignal?: string;
  snapshot?: Record<string, unknown>;
};

export default function ActionConfirm(props: Props) {
  const [due, setDue] = useState("");
  const [saved, setSaved] = useState(false);
  const mutation = useCreateControlLoop();
  const save = async () => {
    await mutation.mutateAsync({
      farm_id: props.farmId, pond_id: props.pondId, cycle_id: props.cycleId,
      source_type: "recommendation", source_id: props.sourceId,
      request_id: `${props.sourceId}:${props.action}`.slice(0, 200),
      source_snapshot: props.snapshot || {}, action: props.action, reason: props.reason || "",
      tradeoff: props.tradeoff || "", success_signal: props.successSignal || "Record what changed",
      next_check_at: new Date(due).toISOString(), confidence: "low",
    });
    setSaved(true);
  };
  return (
    <Box sx={{ my: 1 }}>
      <Typography variant="body2">{props.action}</Typography>
      {saved ? <Alert severity="success">Action recorded; follow-up scheduled.</Alert> : <>
        <TextField type="datetime-local" label="Confirm next check (local time)" value={due}
          onChange={(event) => setDue(event.target.value)} slotProps={{ inputLabel: { shrink: true } }} size="small" />
        <Button disabled={!due || !props.farmId || mutation.isPending} onClick={() => { void save().catch(() => undefined); }}>
          Record this action
        </Button>
        {mutation.isError && <Alert severity="error">Could not record action. Please retry.</Alert>}
      </>}
    </Box>
  );
}
