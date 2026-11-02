"""Fixed, finite-hypothesis researcher; no access to worlds or evaluation labels."""
import math
import random
from dataclasses import dataclass


MECHANISMS = ("linear", "saturation", "oxygen_interaction")
ACTIONS = tuple((feed / 4, oxygen / 4) for feed in range(5) for oxygen in range(1, 5))
NOISE_BOUND = 0.02
EXPLANATIONS = {
    "linear": "response = offset + gain * feed; oxygen has no effect",
    "saturation": "response = offset + gain * min(feed, 0.5); oxygen has no effect",
    "oxygen_interaction": "response = offset + gain * feed * oxygen",
}


@dataclass(frozen=True)
class Hypothesis:
    mechanism: str
    gain: float
    offset: float

    @property
    def identity(self):
        return f"{self.mechanism}:{self.gain}:{self.offset}"

    def predict(self, action):
        feed, oxygen = action
        if self.mechanism == "linear":
            response = feed
        elif self.mechanism == "saturation":
            response = min(feed, 0.5)
        else:
            response = feed * oxygen
        return self.offset + self.gain * response


HYPOTHESES = tuple(Hypothesis(mechanism, gain, offset) for mechanism in MECHANISMS
                   for gain in (0.6, 1.0, 1.4) for offset in (-0.1, 0.0, 0.1))


class Researcher:
    def __init__(self, counts=None, *, active=True, seed=0, hypotheses=HYPOTHESES,
                 actions=ACTIONS, noise_bound=NOISE_BOUND, explanations=None, scope=None):
        self.mechanisms = tuple(dict.fromkeys(hypothesis.mechanism for hypothesis in hypotheses))
        self.actions = actions
        self.noise_bound = noise_bound
        self.explanations = explanations if explanations is not None else EXPLANATIONS
        self.scope = scope or "Synthetic static responses; supplied hypothesis grid and noise bound only"
        counts = dict(counts or {name: 0 for name in self.mechanisms})
        if set(counts) != set(self.mechanisms) or any(type(value) is not int or value < 0 for value in counts.values()):
            raise ValueError("Memory must contain nonnegative integer mechanism counts")
        self.prior = {name: (counts[name] + 1) / (sum(counts.values()) + len(self.mechanisms)) for name in self.mechanisms}
        self.active = active
        self.rng = random.Random(seed)
        self.alive = list(hypotheses)
        self.observations = []
        self.prediction_work = len(hypotheses) * len(actions)
        self.table = {action: {hypothesis: hypothesis.predict(action) for hypothesis in hypotheses} for action in actions}

    def weights(self):
        total = sum(self.prior[hypothesis.mechanism] for hypothesis in self.alive)
        return {hypothesis: self.prior[hypothesis.mechanism] / total for hypothesis in self.alive} if total else {}

    def belief(self):
        weights = self.weights()
        probabilities = {name: sum(weight for hypothesis, weight in weights.items() if hypothesis.mechanism == name)
                         for name in self.mechanisms}
        mechanisms = sorted({hypothesis.mechanism for hypothesis in self.alive})
        return {"status": "rejected_library" if not mechanisms else "identified" if len(mechanisms) == 1 else "unresolved",
                "mechanisms": mechanisms, "probabilities": probabilities,
                "surviving_hypotheses": [hypothesis.identity for hypothesis in self.alive]}

    def predict(self, actions):
        weights = self.weights()
        self.prediction_work += len(actions) * len(weights)
        return [sum(weight * hypothesis.predict(action) for hypothesis, weight in weights.items())
                for action in actions] if weights else None

    def choose(self):
        available = [action for action in self.actions if action not in [row["action"] for row in self.observations]]
        if not available:
            raise ValueError("Intervention grid exhausted")
        if not self.active or not self.alive or self.rng.random() < 0.2:
            return self.rng.choice(available)
        weights = self.weights()
        def disagreement(action):
            values = self.table[action]
            mean = sum(weight * values[hypothesis] for hypothesis, weight in weights.items())
            return sum(weight * (values[hypothesis] - mean) ** 2 for hypothesis, weight in weights.items())
        return max(available, key=disagreement)

    def observe(self, action, measurement):
        if action not in self.actions or not math.isfinite(measurement):
            raise ValueError("Observation must use a permitted intervention and finite measurement")
        before = self.belief()
        prediction = self.predict([action])
        rejected = [hypothesis for hypothesis in self.alive
                    if abs(self.table[action][hypothesis] - measurement) > self.noise_bound + 1e-12]
        self.alive = [hypothesis for hypothesis in self.alive if hypothesis not in rejected]
        self.observations.append({"step": len(self.observations) + 1, "action": action, "measurement": measurement,
                                  "prediction_before_measurement": prediction[0] if prediction is not None else None,
                                  "before": before, "eliminated": [hypothesis.identity for hypothesis in rejected],
                                  "after": self.belief()})

    def finding(self):
        belief = self.belief()
        return {**belief, "explanations": {name: self.explanations[name] for name in belief["mechanisms"]},
                "observations": self.observations,
                "scope": self.scope,
                "falsifier": f"Any measurement differing from a candidate prediction by more than {self.noise_bound} eliminates that candidate",
                "prediction_work": self.prediction_work}


def learn(counts, finding):
    """Only experimentally unambiguous findings strengthen the reusable prior."""
    updated = dict(counts)
    if finding["status"] == "identified":
        updated[finding["mechanisms"][0]] += 1
    return updated
