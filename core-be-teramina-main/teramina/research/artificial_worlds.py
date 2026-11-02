"""Host-owned artificial worlds, curriculum and independent numerical scoring."""
import hashlib
import json
import random
import statistics
from dataclasses import asdict, dataclass

from .world_researcher import MECHANISMS, NOISE_BOUND, Researcher, learn


VERSION = "artificial-world-learning-v1"
PROBES = tuple((feed / 8, oxygen / 8) for feed in (1, 3, 5, 7) for oxygen in (3, 5, 7))
ARMS = {"memory_active": (True, True), "scratch_active": (False, True),
        "memory_random": (True, False), "scratch_random": (False, False)}
COHORTS = ("familiar", "shifted", "novel")
ABSTENTION_LOSS = 2.0


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def seed_for(*parts):
    return int(digest(parts)[:16], 16)


@dataclass(frozen=True)
class World:
    mechanism: str
    gain: float
    offset: float
    seed: int

    def response(self, action):
        # Deliberately independent implementation of the planted known mechanisms.
        feed, oxygen = action
        if self.mechanism == "linear":
            return self.gain * feed + self.offset
        if self.mechanism == "saturation":
            return self.offset + (self.gain * 0.5 if feed > 0.5 else self.gain * feed)
        if self.mechanism == "oxygen_interaction":
            return self.gain * oxygen * feed + self.offset
        if self.mechanism == "oxygen_threshold":
            return self.offset + self.gain * feed * (0.3 if oxygen < 0.6 else 1.0)
        if self.mechanism == "feed_optimum":
            return self.offset + self.gain * 4 * feed * (1 - feed)
        raise ValueError("Unknown world mechanism")

    def measure(self, action, step):
        noise = random.Random(seed_for(self.seed, action, step)).uniform(-NOISE_BOUND, NOISE_BOUND)
        return self.response(action) + noise


def worlds(seed, cohort, count):
    rng = random.Random(seed_for(seed, cohort))
    result = []
    for index in range(count):
        if cohort == "novel":
            mechanism = ("oxygen_threshold", "feed_optimum")[index % 2]
        else:
            weights = (0.7, 0.2, 0.1) if cohort == "shifted" else (0.1, 0.2, 0.7)
            mechanism = rng.choices(MECHANISMS, weights=weights)[0]
        gain = rng.choice((0.6, 1.0)) if cohort == "training" else 1.4
        result.append(World(mechanism, gain, rng.choice((-0.1, 0.0, 0.1)), seed_for(seed, cohort, index)))
    return result


def score(researcher, world, *, probes=None, loss_scale=1.0):
    # Read the fitted state; never send probe inputs, outcomes or grades to the researcher.
    weights = researcher.weights()
    probes = PROBES if probes is None else probes
    predictions = [sum(weight * hypothesis.predict(action) for hypothesis, weight in weights.items())
                   for action in probes] if weights else None
    belief = researcher.belief()
    if predictions is None:
        loss = ABSTENTION_LOSS
    else:
        loss = statistics.mean(abs(prediction - world.response(action)) for action, prediction in zip(probes, predictions)) / loss_scale
    confident = max(belief["probabilities"].values()) >= 0.95
    proposed = max(belief["probabilities"], key=belief["probabilities"].get)
    return {"loss": loss, "abstained": predictions is None,
            "evaluation_prediction_work": len(probes) * len(weights),
            "confidently_wrong": confident and proposed != world.mechanism,
            "false_identification": belief["status"] == "identified" and belief["mechanisms"] != [world.mechanism],
            "identified_correctly": belief["status"] == "identified" and belief["mechanisms"] == [world.mechanism],
            "rejected_library": belief["status"] == "rejected_library"}


def investigate(world, counts, *, active, seed, budget, evaluate=True, researcher_options=None, probes=None, loss_scale=1.0):
    researcher = Researcher(counts, active=active, seed=seed, **(researcher_options or {}))
    curve = [score(researcher, world, probes=probes, loss_scale=loss_scale)] if evaluate else []
    for step in range(1, budget + 1):
        action = researcher.choose()
        researcher.observe(action, world.measure(action, step))
        if evaluate:
            curve.append(score(researcher, world, probes=probes, loss_scale=loss_scale))
    finding = researcher.finding()
    result = {"finding": finding}
    if evaluate:
        final = curve[-1]
        identification = next((step for step, row in enumerate(curve) if row["identified_correctly"]), None)
        rejection = next((step for step, row in enumerate(curve) if row["rejected_library"]), None)
        result.update({"curve": curve, "metrics": {
            "learning_curve_loss": statistics.mean(row["loss"] for row in curve), "final_loss": final["loss"],
            "abstention_fraction": statistics.mean(row["abstained"] for row in curve),
            "confidently_wrong_fraction": statistics.mean(row["confidently_wrong"] for row in curve),
            "false_identification": float(final["false_identification"]),
            "correct_identification": float(final["identified_correctly"]),
            "rejection_rate": float(final["rejected_library"]),
            "identification_steps_capped": identification if identification is not None else budget + 1,
            "rejection_steps_capped": rejection if rejection is not None else budget + 1,
            "prediction_work": finding["prediction_work"], "interventions": budget}})
        result["metrics"]["evaluation_prediction_work"] = sum(row["evaluation_prediction_work"] for row in curve)
    return result


def average_metrics(rows):
    return {key: statistics.mean(row[key] for row in rows) for key in rows[0]}


def paired_interval(differences, seed):
    rng = random.Random(seed)
    samples = sorted(statistics.mean(rng.choices(differences, k=len(differences))) for _ in range(2000))
    return {"mean_reduction": statistics.mean(differences), "interval_95": [samples[49], samples[1949]],
            "unit": "independent curriculum seed", "replicates": len(differences)}


def run_trial(*, seed=1729, replicates=8, training_worlds=18, cohort_worlds=12, budget=6, checkpoint=None, benchmark=None):
    if not (2 <= replicates <= 32 and 3 <= training_worlds <= 60 and 2 <= cohort_worlds <= 60 and 1 <= budget <= 12):
        raise ValueError("Trial limits: 2–32 replicates, 3–60 training worlds, 2–60 worlds/cohort, 1–12 interventions")
    emit = checkpoint or (lambda event: None)
    mechanisms = benchmark.mechanisms if benchmark else MECHANISMS
    generate = benchmark.worlds if benchmark else worlds
    research = benchmark.investigate if benchmark else investigate
    describe = benchmark.describe if benchmark else asdict
    replications = []
    for replicate in range(replicates):
        trial_seed = seed_for(seed, replicate)
        counts = {name: 0 for name in mechanisms}
        training_work = 0
        for index, world in enumerate(generate(trial_seed, "training", training_worlds)):
            # Uniform research prior during acquisition; only observed findings enter memory.
            finding = research(world, None, active=True, seed=seed_for(trial_seed, "training_agent", index),
                                  budget=budget, evaluate=False)["finding"]
            counts = learn(counts, finding)
            training_work += finding["prediction_work"]
            emit({"kind": "training_finding", "replicate": replicate, "index": index,
                  "evidence_kind": "synthetic", "host_world": describe(world), "finding": finding,
                  "memory_after": counts})
        frozen_memory = dict(counts)
        memory_hash = digest(frozen_memory)
        emit({"kind": "memory_frozen", "replicate": replicate, "counts": frozen_memory, "hash": memory_hash})
        cohorts = {}
        for cohort in COHORTS:
            metrics = {arm: [] for arm in ARMS}
            for index, world in enumerate(generate(trial_seed, cohort, cohort_worlds)):
                for arm, (memory, active) in ARMS.items():
                    result = research(world, frozen_memory if memory else None, active=active,
                                         seed=seed_for(trial_seed, cohort, index, "agent"), budget=budget)
                    metrics[arm].append(result["metrics"])
                    emit({"kind": "evaluation", "replicate": replicate, "cohort": cohort, "index": index,
                          "arm": arm, "host_world": describe(world), "memory_hash": memory_hash if memory else None, **result})
            cohorts[cohort] = {arm: average_metrics(rows) for arm, rows in metrics.items()}
        assert digest(frozen_memory) == memory_hash
        replications.append({"replicate": replicate, "seed": trial_seed, "memory": frozen_memory,
                             "memory_hash": memory_hash, "training_interventions": training_worlds * budget,
                             "training_prediction_work": training_work, "cohorts": cohorts})
        emit({"kind": "replicate_complete", **replications[-1]})
    summary = {cohort: {arm: average_metrics([row["cohorts"][cohort][arm] for row in replications])
                       for arm in ARMS} for cohort in COHORTS}
    comparisons = {}
    for cohort in COHORTS:
        differences = [row["cohorts"][cohort]["scratch_active"]["learning_curve_loss"]
                       - row["cohorts"][cohort]["memory_active"]["learning_curve_loss"] for row in replications]
        baseline = summary[cohort]["scratch_active"]["learning_curve_loss"]
        comparison = paired_interval(differences, seed_for(seed, cohort, "bootstrap"))
        comparison["relative_reduction"] = comparison["mean_reduction"] / baseline if baseline else 0.0
        comparisons[cohort] = comparison
    familiar = comparisons["familiar"]
    familiar_benefit = familiar["relative_reduction"] >= 0.05 and familiar["interval_95"][0] > 0
    no_false_increase = all(summary[cohort]["memory_active"]["false_identification"]
                            <= summary[cohort]["scratch_active"]["false_identification"] for cohort in COHORTS)
    broad_transfer = (familiar_benefit and comparisons["shifted"]["relative_reduction"] >= -0.05 and no_false_increase
                      and summary["novel"]["memory_active"]["rejection_rate"] >= summary["novel"]["scratch_active"]["rejection_rate"])
    return {"version": benchmark.version if benchmark else VERSION, "evidence_kind": "synthetic", "summary": summary, "comparisons": comparisons,
            "familiar_memory_benefit_observed": familiar_benefit, "broader_transfer_gate_passed": broad_transfer,
            "replications": replications, "automatic_operational_promotion": False,
            "limitations": benchmark.limitations if benchmark else ["Finite supplied hypotheses; learned transfer is a mechanism-frequency prior",
                            "Known bounded noise; static intervention surfaces; no biological calibration",
                            "Public exploratory benchmark; no claim of never-exposed holdouts",
                            "Matched evaluation interventions; memory acquisition and total compute differ",
                            "Novel mechanism detection does not identify a replacement mechanism"]}
