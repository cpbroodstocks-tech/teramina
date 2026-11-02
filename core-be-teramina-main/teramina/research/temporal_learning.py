"""Bounded memory guidance with an explicit temporal applicability check."""
import numpy as np

from .artificial_worlds import paired_interval, seed_for
from .cumulative_learning import CONTRASTS, Investigator, run_experiment
from .farm_model_worlds import ACTIONS


VERSION = "temporal-farm-learning-v1"
ARMS = ("scratch_active", "scope_active", "hybrid_no_scope", "hybrid_memory")


class TemporalInvestigator(Investigator):
    def __init__(self, context, *, arm="scratch_active", memory=None, seed=0):
        if arm not in ARMS:
            raise ValueError("Unknown temporal experiment control")
        super().__init__(context, arm="scratch_active", memory=memory, seed=seed)
        self.arm = arm
        self.scope_endpoint = None
        self.selection_trace = []

    def choose(self):
        if self.arm == "scratch_active":
            return super().choose()
        weights = self.weights()
        means = self.table @ weights
        variances = np.maximum(0, (self.table ** 2) @ weights - means ** 2)
        protected = self.arm in ("scope_active", "hybrid_memory")
        if protected and not self.observations:
            indices = [i for i, action in enumerate(ACTIONS) if action[0] == 0]
            index = max(indices, key=lambda i: variances[i])
            action = ACTIONS[index]
            self.scope_endpoint = (14, *action[1:])
            reason = "temporal_start"
        elif protected and len(self.observations) == 1:
            action, reason = self.scope_endpoint, "temporal_end"
        elif self.rng.random() < 0.2:
            action, reason = self.rng.choice(ACTIONS), "exploration"
        else:
            scores = variances.copy()
            if self.arm in ("hybrid_memory", "hybrid_no_scope"):
                # Transfer environmental contrasts across times, with bounded influence.
                # This is a hypothesis about applicability, tested by the scope pair.
                learned = {name: self.contrast_score(name) for name in CONTRASTS
                           if name not in ("early", "late")}
                bonuses = np.array([max((score for name, score in learned.items()
                                        if action[1:] == CONTRASTS[name][1][1:]), default=0)
                                    for action in ACTIONS])
                if np.max(bonuses) > 0:
                    scores *= 1 + 0.25 * bonuses / np.max(bonuses)
            action, reason = ACTIONS[int(np.argmax(scores))], "ranked_variance"
        self.selection_trace.append({"attempt": len(self.observations) + 1, "action": action, "reason": reason})
        return action

    def finding(self):
        return {**super().finding(), "selection_trace": self.selection_trace}


def run_temporal_experiment(**options):
    options.setdefault("seed", 271829)
    result = run_experiment(**options, arms=ARMS, investigator_class=TemporalInvestigator,
                            candidate_arm="hybrid_memory", baselines=("scratch_active", "scope_active"))
    result["version"] = VERSION
    result["prediction_and_safety_gate_passed"] = result["transfer_gate_passed"]
    speed = {}
    for baseline in ("scratch_active", "scope_active"):
        speed[baseline] = {}
        for cohort in ("familiar", "shifted"):
            differences = [row["cohorts"][cohort][baseline]["queries_to_accuracy_capped"]
                           - row["cohorts"][cohort]["hybrid_memory"]["queries_to_accuracy_capped"]
                           for row in result["replications"]]
            speed[baseline][cohort] = paired_interval(differences, seed_for(
                options["seed"], result["phase"], baseline, cohort, "speed"))
    result["speed_comparisons"] = speed
    speed_passed = all(values["familiar"]["interval_95"][0] > 0
                       and values["shifted"]["mean_reduction"] >= 0 for values in speed.values())
    result["speed_gate_passed"] = speed_passed
    result["transfer_gate_passed"] &= speed_passed
    result["limitations"].append("Two temporal attempts can be missing; they do not guarantee observed temporal coverage")
    return result
