"""Synthetic scenarios executed through the existing ADG/biomass/feed stack."""
import csv
import math
import random
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from teramina.formulas.feed.feed_formula import Feed

from .artificial_worlds import investigate, seed_for


VERSION = "farm-model-world-learning-v1"
MECHANISMS = ("dpi", "temperature", "water_adjusted")
METHODS = {"dpi": "get_feed_given_at_init", "temperature": "get_feed_given_at_temp",
           "water_adjusted": "get_feed_given", "partial_harvest": "get_feed_given", "declining_survival": "get_feed_given"}
ACTIONS = tuple((day, temp, oxygen, ammonia) for day in (0, 7, 14) for temp in (20.0, 26.0, 30.0)
                for oxygen in (2.75, 5.0) for ammonia in (0.1, 1.0))
PROBES = tuple((day, temp, oxygen, ammonia) for day in (3, 10) for temp in (22.0, 29.0)
               for oxygen in (3.0, 7.0) for ammonia in (0.2, 0.6))
NOISE_KG = 0.02
TABLE_PATH = Path(__file__).resolve().parents[1] / "helpers/data_example/feed_table_temp.csv"
EXPLANATIONS = {
    "dpi": "Feed kg/day = biomass kg * DPI(weight, protein) / (10 * protein percent). Independent of water inputs.",
    "temperature": "Feed kg/day = biomass kg * interpolated temperature-table ration / 100. Independent of DO/NH3.",
    "water_adjusted": "Temperature-table feed multiplied by the repository's DO and NH3 suitability factors.",
}


@lru_cache(maxsize=1)
def feeding_table():
    with TABLE_PATH.open() as stream:
        return tuple({key: float(value) for key, value in row.items()} for row in csv.DictReader(stream))


@dataclass(frozen=True)
class FarmContext:
    initial_weight_g: float
    stocking_count: int
    survival_fraction: float

    def __post_init__(self):
        if not (math.isfinite(self.initial_weight_g) and 2 <= self.initial_weight_g <= 17.9
                and type(self.stocking_count) is int and 10000 <= self.stocking_count <= 200000
                and math.isfinite(self.survival_fraction) and 0.5 <= self.survival_fraction <= 1):
            raise ValueError("Scenario outside audited weight, stocking or survival domain")

    @property
    def initial_biomass_kg(self):
        return self.initial_weight_g * self.stocking_count * self.survival_fraction / 1000


def make_model(context, temperature, oxygen, ammonia, *, protein=36, scenario="water_adjusted"):
    """Use real constructors, a complete daily frame and a bounded forecast window."""
    if scenario not in METHODS or protein not in (32, 36, 40):
        raise ValueError("Unknown scenario or unsupported protein percentage")
    if not (math.isfinite(temperature) and 19 <= temperature <= 32
            and math.isfinite(oxygen) and 2 <= oxygen <= 9
            and math.isfinite(ammonia) and 0 <= ammonia <= 2.09):
        raise ValueError("Water inputs outside audited domain")
    survival = np.full(15, context.survival_fraction)
    if scenario == "declining_survival":
        survival = np.linspace(context.survival_fraction, context.survival_fraction - 0.2, 15)
    frame = pd.DataFrame({"doc": np.arange(2, 17), "temperature": temperature, "do": oxygen, "nh3": ammonia,
                          "abw": context.initial_weight_g, "sr": survival})
    partial = scenario == "partial_harvest"
    population = {"initial_stocking": context.stocking_count, "gamma": 0.001, "nh3_limit": 1,
                  "sr": context.survival_fraction, "doc_final": 16,
                  "partial_doc": [9] if partial else [],
                  "ph": [0.25 * context.stocking_count * context.survival_fraction] if partial else []}
    growth = {"w0": context.initial_weight_g, "wn": 45, "temp_condition": [0, 25, 32, 40],
              "do_condition": [2, 3.5, 9, 10], "nh3_condition": [0, 0, 0.25, 2.09]}
    return Feed(population, growth, frame, t0=1, t=16, required_columns=["temperature", "do", "nh3", "abw"],
                is_docfinal_similar_with_last=False, is_forecast=False, is_ph_as_biomass=False,
                feed_temp_data=pd.DataFrame(feeding_table()), protein_content=protein)


@dataclass
class FarmWorld:
    mechanism: str
    protein: int
    context: FarmContext
    seed: int
    _cache: dict = field(default_factory=dict, repr=False)

    def output(self, action):
        day, temperature, oxygen, ammonia = action
        if type(day) is not int or not 0 <= day <= 14:
            raise ValueError("Forecast day must be an integer from 0 to 14")
        key = (temperature, oxygen, ammonia)
        if key not in self._cache:
            model = make_model(self.context, temperature, oxygen, ammonia, protein=self.protein, scenario=self.mechanism)
            weight = model.weight
            population = model.get_population_values()
            biomass = model.get_biomass_values() / 1000
            harvested = model.get_harvest_population_values()
            feed = getattr(model, METHODS[self.mechanism])()
            arrays = (weight, population, biomass, harvested, feed)
            if any(len(values) != 15 or not np.all(np.isfinite(values)) or np.any(values < 0) for values in arrays):
                raise ValueError("Existing model produced an invalid scenario; do not clip or impute it")
            if not np.allclose(biomass, population * weight / 1000, rtol=0, atol=1e-9):
                raise ValueError("Biomass unit/conservation contract failed")
            self._cache[key] = [{"weight_g": float(weight[i]), "population_count": float(population[i]),
                                 "biomass_kg": float(biomass[i]), "harvested_count": float(harvested[i]),
                                 "feed_kg_per_day": float(feed[i])} for i in range(15)]
        return dict(self._cache[key][day])

    def response(self, action):
        return self.output(action)["feed_kg_per_day"]

    def measure(self, action, step):
        return self.response(action) + random.Random(seed_for(self.seed, action, step)).uniform(-NOISE_KG, NOISE_KG)


@dataclass(frozen=True)
class FarmHypothesis:
    """Independent equation implementation; does not invoke the host farm stack."""
    mechanism: str
    protein: int
    context: FarmContext

    @property
    def identity(self):
        return f"{self.mechanism}:protein={self.protein}"

    def predict(self, action):
        day, temperature, oxygen, ammonia = action
        weight = self.context.initial_weight_g + 0.15 * day
        biomass = weight * self.context.stocking_count * self.context.survival_fraction / 1000
        if self.mechanism == "dpi":
            dpi = (44.7 if self.protein < 39 else 53.64) * weight ** -0.714
            return biomass * dpi / (10 * self.protein)
        bands = ((15, 19, "15-19"), (19, 21, "19-21"), (21, 24, "21-24"),
                 (24, 28, "24-28"), (28, 32, "28-32"), (32, 33, "33"))
        column = next(column for low, high, column in bands if low <= temperature < high)
        table = feeding_table()
        lower, upper = next((a, b) for a, b in zip(table, table[1:]) if a["ABW"] <= weight <= b["ABW"])
        fraction = (weight - lower["ABW"]) / (upper["ABW"] - lower["ABW"])
        ration = (lower[column] + fraction * (upper[column] - lower[column])) / 100
        if self.mechanism == "water_adjusted":
            ration *= max(0, min(1, (oxygen - 2) / 1.5, 10 - oxygen))
            ration *= max(0, min(1, (2.09 - ammonia) / 1.84))
        return biomass * ration


class FarmBenchmark:
    version = VERSION
    mechanisms = MECHANISMS
    limitations = ["Existing farm code is a conditional scenario generator, not a calibrated pond simulator",
                   "Constant 0.15 g/day growth and prescribed survival; no causal feed-to-growth or water-to-mortality feedback",
                   "Known candidate equations and table; transfer is a learned frequency prior, not equation invention",
                   "Normalized feed-recommendation error is not feeding efficacy or optimality",
                   "Public exploratory benchmark, matched query budgets, unequal lifetime compute"]

    @staticmethod
    def describe(world):
        return {"mechanism": world.mechanism, "protein": world.protein, "context": asdict(world.context), "seed": world.seed,
                "model_method": f"Feed.{METHODS[world.mechanism]}", "evidence_kind": "synthetic_existing_model",
                "scenario_count_cached": len(world._cache)}

    @staticmethod
    def worlds(seed, cohort, count):
        rng = random.Random(seed_for(seed, cohort, VERSION))
        result = []
        for index in range(count):
            mechanism = (("partial_harvest", "declining_survival")[index % 2] if cohort == "novel"
                         else rng.choices(MECHANISMS, weights=(0.7, 0.2, 0.1) if cohort == "shifted" else (0.1, 0.2, 0.7))[0])
            training = cohort == "training"
            context = FarmContext(rng.choice((5.0, 10.0) if training else (12.0, 16.0)),
                                  rng.choice((80000, 100000) if training else (120000, 160000)),
                                  rng.choice((0.8, 0.9) if training else (0.75, 0.85)))
            result.append(FarmWorld(mechanism, rng.choice((32, 36)) if training else 40,
                                    context, seed_for(seed, cohort, index, VERSION)))
        return result

    @staticmethod
    def investigate(world, counts, **kwargs):
        # Only the known starting state enters the researcher, never hidden method/protein/future events.
        hypotheses = tuple(FarmHypothesis(name, protein, world.context) for name in MECHANISMS for protein in (32, 36, 40))
        result = investigate(world, counts, researcher_options={"hypotheses": hypotheses, "actions": ACTIONS,
                             "noise_bound": NOISE_KG, "explanations": EXPLANATIONS,
                             "scope": "Feed recommendations in kg/day; ADG=0.15 g/day, constant survival, no harvest, supplied library only"},
                             probes=PROBES, loss_scale=world.context.initial_biomass_kg, **kwargs)
        # Host audit attachments are added only after all agent choices have completed.
        result["finding"]["public_context"] = asdict(world.context)
        for row in result["finding"]["observations"]:
            row["host_model_output"] = world.output(row["action"])
        return result
