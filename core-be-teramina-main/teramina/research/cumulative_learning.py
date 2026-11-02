"""Noisy, partially observed farm investigations and transferable experiment memory."""
import math
import random
import statistics
from dataclasses import asdict, dataclass

import numpy as np
from scipy.stats import chi2

from .artificial_worlds import average_metrics, digest, paired_interval, seed_for
from .farm_model_worlds import ACTIONS, PROBES, MECHANISMS, FarmContext, FarmHypothesis, FarmWorld


VERSION = "cumulative-farm-learning-v1"
BASE = (7, 26.0, 5.0, 0.1)
CONTRASTS = {
    "temperature_low": (BASE, (7, 20.0, 5.0, 0.1)),
    "temperature_high": (BASE, (7, 30.0, 5.0, 0.1)),
    "oxygen": (BASE, (7, 26.0, 2.75, 0.1)),
    "ammonia": (BASE, (7, 26.0, 5.0, 1.0)),
    "early": (BASE, (0, 26.0, 5.0, 0.1)),
    "late": (BASE, (14, 26.0, 5.0, 0.1)),
}
ARMS = ("scratch_active", "frequency_active", "structural_memory", "contrast_no_memory")
COHORTS = ("familiar", "shifted", "novel")


def candidates(context):
    return tuple(FarmHypothesis(family, protein, FarmContext(context.initial_weight_g + offset,
                 round(context.stocking_count * scale), context.survival_fraction))
                 for family in MECHANISMS for protein in (32, 36, 40)
                 for scale in (0.7, 0.85, 1.0, 1.15, 1.3) for offset in (-0.5, 0.0, 0.5))


@dataclass
class HiddenFarm:
    world: FarmWorld
    nominal: FarmContext

    @property
    def sigma(self):
        return 0.001 * self.nominal.initial_biomass_kg

    def measure(self, action, step):
        rng = random.Random(seed_for(self.world.seed, action, step, "observation"))
        return None if rng.random() < 0.15 else self.world.response(action) + rng.gauss(0, self.sigma)

    def describe(self):
        return {"mechanism": self.world.mechanism, "protein": self.world.protein,
                "true_context": asdict(self.world.context), "nominal_context": asdict(self.nominal),
                "seed": self.world.seed, "noise_sd_kg": self.sigma, "missing_probability": 0.15}


def generate_worlds(seed, split, count):
    rng = random.Random(seed_for(VERSION, seed, split))
    worlds = []
    for index in range(count):
        training = split == "training"
        family = (("partial_harvest", "declining_survival")[index % 2] if split == "novel" else
                  rng.choices(MECHANISMS, weights=(0.7, 0.2, 0.1) if split == "shifted" else (0.1, 0.2, 0.7))[0])
        nominal = FarmContext(rng.choice((5.0, 10.0) if training else (12.0, 16.0)),
                              rng.choice((80000, 100000) if training else (100000, 120000)),
                              rng.choice((0.8, 0.9) if training else (0.75, 0.85)))
        actual = FarmContext(nominal.initial_weight_g + rng.choice((-0.5, 0, 0.5)),
                             round(nominal.stocking_count * rng.choice((0.7, 0.85, 1, 1.15, 1.3))), nominal.survival_fraction)
        worlds.append(HiddenFarm(FarmWorld(family, rng.choice((32, 36)) if training else 40,
                                           actual, seed_for(seed, split, index, VERSION)), nominal))
    return worlds


class Investigator:
    """Trusted fixed researcher. Only nominal context, observations and frozen memory enter."""
    def __init__(self, context, *, arm="scratch_active", memory=None, seed=0):
        if arm not in ARMS:
            raise ValueError("Unknown investigation control")
        self.context, self.arm, self.memory = context, arm, memory or {"counts": {}, "contrasts": {}}
        self.rng = random.Random(seed)
        self.hypotheses = candidates(context)
        self.table = np.array([[hypothesis.predict(action) for hypothesis in self.hypotheses] for action in ACTIONS])
        self.family_indices = {name: np.array([h.mechanism == name for h in self.hypotheses]) for name in MECHANISMS}
        self.log_prior = np.array([math.log(1 + self.memory["counts"].get(h.mechanism, 0))
                                  if arm == "frequency_active" else 0.0 for h in self.hypotheses])
        self.squared_errors = np.zeros(len(self.hypotheses))
        self.observations = []
        self.pending = None
        self.visits = {name: 0 for name in CONTRASTS}
        self.prediction_work = self.table.size

    @property
    def sigma(self):
        return 0.001 * self.context.initial_biomass_kg

    def weights(self):
        values = self.log_prior - self.squared_errors / 2
        weights = np.exp(values - np.max(values))
        return weights / np.sum(weights)

    def belief(self):
        weights = self.weights()
        probabilities = {name: float(np.sum(weights[index])) for name, index in self.family_indices.items()}
        valid = [row for row in self.observations if row["value"] is not None]
        rejected = bool(valid) and float(np.min(self.squared_errors)) > chi2.ppf(1 - 0.001 / 12, len(valid))
        family = max(probabilities, key=probabilities.get)
        identified = probabilities[family] >= 0.95 and len({tuple(row["action"]) for row in valid}) >= 2
        return {"status": "rejected_library" if rejected else "identified" if identified else "unresolved",
                "family": family if identified and not rejected else None, "probabilities": probabilities,
                "valid_observations": len(valid), "minimum_chi_square": float(np.min(self.squared_errors))}

    def observe(self, action, value):
        if action not in ACTIONS or (value is not None and not math.isfinite(value)):
            raise ValueError("Invalid action or nonfinite observation")
        before = self.belief()
        predictions = self.table[ACTIONS.index(action)]
        mean = float(predictions @ self.weights())
        variance = float(((predictions - mean) ** 2) @ self.weights()) + self.sigma ** 2
        if value is not None:
            self.squared_errors += ((predictions - value) / self.sigma) ** 2
            self.prediction_work += len(predictions)
        self.observations.append({"action": action, "value": value, "prediction_before": mean, "before": before,
                                  "counterexample_to_predictive_band": value is not None and abs(value - mean) > 3 * math.sqrt(variance)})

    def contrast_score(self, name):
        learned = self.memory["contrasts"].get(name, {})
        if len(learned) < 2:
            return 0.0
        probabilities = self.belief()["probabilities"]
        supported = {family: probabilities[family] for family in learned}
        total = sum(supported.values())
        if total < 1e-12:
            return 0.0
        mean = sum(supported[family] * row["mean"] for family, row in learned.items()) / total
        separation = sum(supported[family] * (row["mean"] - mean) ** 2 for family, row in learned.items()) / total
        scatter = sum(supported[family] * row["variance"] for family, row in learned.items()) / total
        return total * separation / (scatter + 0.03 ** 2) / (1 + self.visits[name])

    def choose(self):
        if self.pending is not None:
            action, self.pending = self.pending, None
            return action
        if self.rng.random() < 0.2:
            return self.rng.choice(ACTIONS)
        if self.arm in ("structural_memory", "contrast_no_memory"):
            if self.arm == "structural_memory" and any(self.contrast_score(name) > 0 for name in CONTRASTS):
                name = max(CONTRASTS, key=self.contrast_score)
            else:
                name = min(CONTRASTS, key=self.visits.get)
            self.visits[name] += 1
            first, self.pending = CONTRASTS[name]
            return first
        weights = self.weights()
        means = self.table @ weights
        variances = (self.table ** 2) @ weights - means ** 2
        return ACTIONS[int(np.argmax(variances))]

    def finding(self):
        return {**self.belief(), "context": asdict(self.context), "observations": self.observations,
                "prediction_work": self.prediction_work, "contrast_visits": self.visits,
                "scope": "Supplied farm-model equations, Gaussian noise, declared starting-state grid; not calibrated biology"}


def acquire_memory(seed, count, emit):
    counts = {name: 0 for name in MECHANISMS}
    samples = {name: {} for name in CONTRASTS}
    evidence_ids = []
    work = 0
    for index, world in enumerate(generate_worlds(seed, "training", count)):
        agent = Investigator(world.nominal, seed=seed_for(seed, index, "acquire"))
        pairs = {}
        for name, actions in CONTRASTS.items():
            rows = []
            for action in actions:
                value = world.measure(action, len(agent.observations) + 1)
                agent.observe(action, value)
                rows.append(value)
            pairs[name] = rows
        finding = agent.finding()
        identity = digest([seed, index, finding])
        evidence_ids.append(identity)
        work += finding["prediction_work"]
        if finding["status"] == "identified":
            family = finding["family"]
            counts[family] += 1
            for name, (base, changed) in pairs.items():
                if base is not None and changed is not None and base > 3 * world.sigma:
                    samples[name].setdefault(family, []).append({"relative_response": (changed - base) / base, "evidence_id": identity})
        emit({"kind": "training_finding", "id": identity, "index": index, "host_world": world.describe(),
              "finding": finding, "paired_measurements": pairs})
    contrasts = {name: {family: {"mean": statistics.mean(row["relative_response"] for row in rows),
                                "variance": statistics.pvariance(row["relative_response"] for row in rows),
                                "count": len(rows), "evidence_ids": [row["evidence_id"] for row in rows]}
                        for family, rows in groups.items()} for name, groups in samples.items()}
    return {"counts": counts, "contrasts": contrasts, "evidence_ids": evidence_ids,
            "acquisition_queries": count * 2 * len(CONTRASTS), "prediction_work": work,
            "applicability": "Relative response to one changed input; fixed growth, prescribed survival, no harvest; confirm in each new world"}


def evaluate_state(agent, world, probes=PROBES):
    # All probe evaluation remains in the host; no scores or probe rows are agent inputs.
    belief = agent.belief()
    predictions = np.array([[h.predict(action) for h in agent.hypotheses] for action in probes]) @ agent.weights()
    actual = np.array([world.world.response(action) for action in probes])
    loss = (float(np.mean(np.abs(predictions - actual))) / world.nominal.initial_biomass_kg
            if belief["status"] != "rejected_library" else 0.1)
    return {"loss": loss, "false_confidence": belief["family"] is not None and belief["family"] != world.world.mechanism,
            "correct_identification": belief["family"] == world.world.mechanism,
            "rejected": belief["status"] == "rejected_library", "belief": belief}


def investigate(world, memory, arm, seed, budget=8, investigator_class=Investigator):
    agent = investigator_class(world.nominal, arm=arm, memory=memory, seed=seed)
    curve = [evaluate_state(agent, world)]
    for step in range(1, budget + 1):
        action = agent.choose()
        agent.observe(action, world.measure(action, step))
        curve.append(evaluate_state(agent, world))
    first_accurate = next((step for step in range(2, len(curve))
                           if curve[step - 1]["loss"] <= 0.001 and curve[step]["loss"] <= 0.001), budget + 1)
    metrics = {"post_evidence_loss": statistics.mean(row["loss"] for row in curve[2:]), "final_loss": curve[-1]["loss"],
               "queries_to_accuracy_capped": first_accurate,
               "false_confidence_fraction": statistics.mean(row["false_confidence"] for row in curve[1:]),
               "final_false_identification": float(curve[-1]["false_confidence"]),
               "correct_identification": float(curve[-1]["correct_identification"]),
               "novel_rejection": float(curve[-1]["rejected"]),
               "missing_attempts": sum(row["value"] is None for row in agent.observations),
               "queries": budget, "prediction_work": agent.prediction_work}
    return {"metrics": metrics, "curve": curve, "finding": agent.finding()}


def run_experiment(*, phase="reserved", seed=161803, replicates=None, training_worlds=None, cohort_worlds=None, emit=None,
                   arms=ARMS, investigator_class=Investigator, candidate_arm="structural_memory",
                   baselines=("scratch_active", "contrast_no_memory"), learn_memory=True):
    if phase not in ("development", "reserved"):
        raise ValueError("Unknown experiment phase")
    replicates = replicates if replicates is not None else (3 if phase == "development" else 8)
    training_worlds = training_worlds if training_worlds is not None else (9 if phase == "development" else 18)
    cohort_worlds = cohort_worlds if cohort_worlds is not None else (4 if phase == "development" else 12)
    if not (2 <= replicates <= 8 and 3 <= training_worlds <= 18 and 2 <= cohort_worlds <= 12):
        raise ValueError("Experiment exceeds bounded pilot sizes")
    emit = emit or (lambda event: None)
    memories = []
    # Finish every training curriculum before opening any evaluation world.
    for replicate in range(replicates):
        train_seed = seed_for(seed, phase, replicate, "training")
        memory = (acquire_memory(train_seed, training_worlds, lambda event: emit({"replicate": replicate, **event})) if learn_memory else
                  {"counts": {}, "contrasts": {}, "evidence_ids": [], "acquisition_queries": 0, "prediction_work": 0})
        memories.append(memory)
        emit({"kind": "memory_frozen", "replicate": replicate, "hash": digest(memory), "memory": memory})
    frozen_hash = digest(memories)
    replications = []
    for replicate, memory in enumerate(memories):
        cohorts = {}
        for cohort in COHORTS:
            metrics = {arm: [] for arm in arms}
            evaluation_seed = seed_for(seed, phase, replicate, "evaluation")
            for index, world in enumerate(generate_worlds(evaluation_seed, cohort, cohort_worlds)):
                for arm in arms:
                    result = investigate(world, memory, arm, seed_for(evaluation_seed, cohort, index, "agent"),
                                         investigator_class=investigator_class)
                    metrics[arm].append(result["metrics"])
                    emit({"kind": "evaluation", "replicate": replicate, "cohort": cohort, "index": index,
                          "arm": arm, "memory_hash": digest(memory), "host_world": world.describe(), **result})
            cohorts[cohort] = {arm: average_metrics(rows) for arm, rows in metrics.items()}
        replications.append({"replicate": replicate, "cohorts": cohorts})
        emit({"kind": "replicate_complete", **replications[-1]})
    assert digest(memories) == frozen_hash
    summary = {cohort: {arm: average_metrics([row["cohorts"][cohort][arm] for row in replications]) for arm in arms} for cohort in COHORTS}
    comparisons = {}
    gates = []
    for baseline in baselines:
        comparisons[baseline] = {}
        for cohort in COHORTS:
            differences = [row["cohorts"][cohort][baseline]["post_evidence_loss"]
                           - row["cohorts"][cohort][candidate_arm]["post_evidence_loss"] for row in replications]
            comparison = paired_interval(differences, seed_for(seed, phase, baseline, cohort, "bootstrap"))
            baseline_loss = summary[cohort][baseline]["post_evidence_loss"]
            comparison["relative_reduction"] = comparison["mean_reduction"] / baseline_loss if baseline_loss else 0
            comparisons[baseline][cohort] = comparison
        familiar = comparisons[baseline]["familiar"]
        protected = all(summary[c][candidate_arm]["false_confidence_fraction"] <= summary[c][baseline]["false_confidence_fraction"] + 0.01
                        and summary[c][candidate_arm]["final_false_identification"] <= summary[c][baseline]["final_false_identification"] for c in COHORTS)
        gates.append(familiar["relative_reduction"] >= 0.05 and familiar["interval_95"][0] > 0
                     and comparisons[baseline]["shifted"]["relative_reduction"] >= -0.05 and protected
                     and summary["novel"][candidate_arm]["novel_rejection"] >= summary["novel"][baseline]["novel_rejection"])
    return {"version": VERSION, "phase": phase, "summary": summary, "comparisons": comparisons,
            "transfer_gate_passed": all(gates), "automatic_operational_promotion": False,
            "memories_hash": frozen_hash, "replications": replications,
            "counts": {"curricula": replicates, "training_worlds": training_worlds * replicates if learn_memory else 0,
                       "evaluation_worlds": 3 * cohort_worlds * replicates, "evaluation_investigations": 3 * cohort_worlds * replicates * len(arms),
                       "acquisition_queries": sum(m["acquisition_queries"] for m in memories),
                       "evaluation_queries": 3 * cohort_worlds * replicates * len(arms) * 8},
            "limitations": ["Synthetic Gaussian noise and missingness, not empirically calibrated",
                            "Known finite hypothesis grammar, not autonomous equation invention",
                            "Public logically reserved benchmark, not independently administered validation",
                            "Matched queries but unequal acquisition and computation costs"]}
