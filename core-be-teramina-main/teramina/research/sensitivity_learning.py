"""Confidence-triggered temporal checks with signal selection and bounded retries."""
import numpy as np

from .artificial_worlds import paired_interval, seed_for
from .cumulative_learning import COHORTS, Investigator, run_experiment
from .farm_model_worlds import ACTIONS
from .temporal_learning import TemporalInvestigator


VERSION = "signal-scope-farm-learning-v1"
ARMS = ("scratch_active", "scope_active", "triggered_variance", "triggered_signal", "signal_retry")


class SensitivityInvestigator(TemporalInvestigator):
    def __init__(self, context, *, arm="scratch_active", memory=None, seed=0):
        if arm not in ARMS:
            raise ValueError("Unknown sensitivity experiment control")
        super().__init__(context, arm="scope_active" if arm == "scope_active" else "scratch_active", memory=memory, seed=seed)
        self.arm = arm
        self.check_actions = None
        self.check_steps = []
        self.check_limit = 0

    def check_rows(self):
        return [self.observations[index] for index in self.check_steps if index < len(self.observations)]

    def check_action(self):
        if self.check_actions is None:
            if len(self.observations) > 6 or self.belief()["status"] != "identified":
                return None
            weights = self.weights()
            means = self.table @ weights
            starts = [index for index, action in enumerate(ACTIONS) if action[0] == 0]
            if self.arm == "triggered_variance":
                variances = np.maximum(0, (self.table ** 2) @ weights - means ** 2)
                index = max(starts, key=lambda index: variances[index])
            else:
                index = max(starts, key=lambda index: min(means[index], means[ACTIONS.index((14, *ACTIONS[index][1:]))]))
            start = ACTIONS[index]
            self.check_actions = (start, (14, *start[1:]))
            self.check_limit = min(4 if self.arm == "signal_retry" else 2, 8 - len(self.observations))
        rows = self.check_rows()
        if len(rows) < 2:
            return self.check_actions[len(rows)]
        if len(rows) < self.check_limit:
            observed = {tuple(row["action"]) for row in rows if row["value"] is not None}
            return next((action for action in self.check_actions if action not in observed), None)
        return None

    def choose(self):
        if self.arm in ("scratch_active", "scope_active"):
            return super().choose()
        action = self.check_action()
        if action is None:
            action, reason = Investigator.choose(self), "active"
        else:
            reason = "check_start" if not self.check_rows() else "check_end" if len(self.check_rows()) == 1 else "retry_missing"
            if len(self.observations) not in self.check_steps:
                self.check_steps.append(len(self.observations))
        self.selection_trace.append({"attempt": len(self.observations) + 1, "action": action, "reason": reason})
        return action

    def finding(self):
        finding = super().finding()
        if self.arm in ("scratch_active", "scope_active"):
            return finding
        rows = self.check_rows()
        observed = {tuple(row["action"]) for row in rows if row["value"] is not None}
        return {**finding, "temporal_check": {
            "actions": self.check_actions, "attempts": len(rows),
            "measurement_attempts": [index + 1 for index in self.check_steps if index < len(self.observations)],
            "completed": self.check_actions is not None and all(action in observed for action in self.check_actions)}}


def run_sensitivity_experiment(**options):
    options.setdefault("seed", 314159)
    result = run_experiment(**options, arms=ARMS, investigator_class=SensitivityInvestigator,
                            candidate_arm="signal_retry", baselines=("scratch_active", "triggered_signal"), learn_memory=False)
    result["version"] = VERSION
    result["memory_used"] = False
    comparisons = {}
    for baseline in ARMS[:-1]:
        differences = [row["cohorts"]["novel"]["signal_retry"]["novel_rejection"]
                       - row["cohorts"]["novel"][baseline]["novel_rejection"] for row in result["replications"]]
        comparisons[baseline] = paired_interval(differences, seed_for(
            options["seed"], options.get("phase", "reserved"), baseline, "novel_rejection"))
    result["novel_rejection_comparisons"] = comparisons
    summary = result["summary"]
    rejection = comparisons["scratch_active"]
    checks = {
        "novel_rejection_gain": rejection["mean_reduction"] >= .05 and rejection["interval_95"][0] > 0,
        "known_prediction": all(summary[c]["signal_retry"]["post_evidence_loss"] <= 1.05 * summary[c]["scratch_active"]["post_evidence_loss"]
                                for c in ("familiar", "shifted")),
        "final_identification": all(summary[c]["signal_retry"]["final_false_identification"] <= summary[c]["scratch_active"]["final_false_identification"]
                                    for c in COHORTS)
                                and all(summary[c]["signal_retry"]["correct_identification"] >= summary[c]["scratch_active"]["correct_identification"]
                                        for c in ("familiar", "shifted")),
        "transient_confidence": all(summary[c]["signal_retry"]["false_confidence_fraction"] <= summary[c]["scratch_active"]["false_confidence_fraction"] + .01
                                    for c in COHORTS),
        "known_query_cost": all(summary[c]["signal_retry"]["queries_to_accuracy_capped"] <= summary[c]["scratch_active"]["queries_to_accuracy_capped"]
                                for c in ("familiar", "shifted")),
    }
    result["novelty_gate"] = {"baseline": "scratch_active", "passed": all(checks.values()), "checks": checks}
    result["limitations"].extend(["Selection-only experiment without learned memory or new equations",
                                  "Expected output is a sensitivity proxy; bounded retries do not guarantee a completed check"])
    return result
