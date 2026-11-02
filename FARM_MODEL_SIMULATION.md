# Existing farm models in the artificial-world experiment

## Purpose and admission decision

The broader objective is to test whether accumulated findings improve research across meaningful aquaculture scenarios. This package connects the experiment to the repository's actual calculation stack, following a code and numerical audit. Admission is restricted to **conditional scenarios about the software models**. Biological validity, feeding efficacy and optimal interventions are not established by these checks.

The experiment calls real constructors and methods. It does not replace the existing models with renamed toy equations. The independent candidate explanations reproduce their declared equations and supplied lookup table, allowing the evaluator to detect disagreement with the actual implementation. This is identification within a known model library, not discovery of unknown biology.

## Audit of the available models

| Existing component | Observed assumptions and limits | Decision |
|---|---|---|
| `weight/weight_adg.py:Growth.wt` | Active recursive path adds exactly 0.15 g/day. It preprocesses environmental inputs but this growth path does not use them. Other argument combinations can return the supplied ABW column. | Include only the explicitly tested recursive path; no environmental growth claims. |
| `population/population_formula_based_adg.py:Population` | Population is stocking × interpolated supplied survival, minus cumulative harvested counts. Configured gamma/NH3 terms do not drive this path. Arbitrarily large harvests can yield negative population. Missing/irregular survival and unconstrained spline extrapolation are unsuitable for admission. | Include complete constant or linear survival schedules and one feasible partial harvest. Reject invalid outputs. |
| `biomass/biomass_formula_based_adg.py:Biomass` | Standing biomass is population × weight, in grams. It inherits the assumptions of both inputs. | Include, with explicit conversion to kg and identity checks. |
| `feed/feed_formula.py:Feed` and `feed/fr_main_formula.py` | DPI is a prescribed weight/protein equation. Temperature ration uses the supplied table. The full ration adds fixed DO/NH3 suitability multipliers. These prescribe feed amounts; they do not simulate the biological result of feeding. Blind feeding indexes the local series, so its age semantics need separate review. | Include `get_feed_given_at_init`, `get_feed_given_at_temp`, and `get_feed_given`, only for weights ≥2 g inside the table and without tray adjustments. |
| `weight/weight_formula.py` and `weight/weight_kalman.py` | Alternative fitted/environmental paths, missing-data imputation, spline integration, random parameter/state steps, and bounded fitting assumptions require independent calibration and numerical review. The active harvest optimizer uses ADG Growth instead. | Exclude from this first admitted simulator. |
| `harvest_optimization_formula.py` | Searches harvest schedules using prescribed forecast weight/population, prices and costs. It is a decision algorithm over forecasts, not an independent biological environment. | Exclude optimizer as ground truth; exercise feasible harvest accounting through Population/Biomass instead. |
| Cost and revenue models | Economic consequences are conditional on supplied prices, units and forecasts. Some paths extrapolate tables; energy cost unit contracts need a separate audit. | Exclude economic scoring from this experiment. |
| `sgr/growth_rate.py` | Returns absolute weight difference/day, and returns `None` for equal weights. | Do not interpret as a generative or relative-growth model. |
| Feeding ML | Learns historical feed supply; the service identifies its task as historical feeding imitation. | Exclude as ground truth for feed benefits or growth. |

An executable admission check runs before every CLI farm trial. It checks constant growth, lack of environmental growth feedback, prescribed population, biomass units, harvest conservation, the bounded declining-survival trajectory and agreement with independently implemented candidate equations. It also records a counterexample where a 200,000-animal harvest from 85,000 living animals produces a negative population in the legacy model. The adapter permits only the declared feasible event; it never silently clips an invalid model output. Existing farm code is preserved.

These checks establish numerical suitability only within the declared domain. No owner observations, parameter fit, empirical validation result or literature-calibrated biological mechanism is supplied by this experiment. The temperature table and suitability constants retain their repository provenance; their empirical applicability is unverified here.

## Scenario contract

Each query specifies a forecast offset in days, temperature in °C, DO in mg/L and the value passed to the repository's NH3 adjustment in nominal mg/L. The code does not model ammonia speciation or convert total ammonia into un-ionized NH3; interpreting that field biologically requires a separate measurement contract.

Queries are independent computational scenarios, not sequential pond interventions. Their water settings are held constant over the 15-row forecast window; querying a feed recommendation does not apply that feed or alter the next query's state.

The output is **recommended feed kg/day**. The host records intermediate weight g, population count, standing biomass kg and harvested count. Only the noisy feed measurement is returned to the researcher. Public starting context contains initial weight, stocking and initial survival. Hidden fields include the feed calculation used, protein percentage, future survival/harvest event and random seed.

The adapter executes `Feed`, which inherits the existing ADG `Biomass`, `Population` and `Growth`. It supplies 15 complete daily rows and fixes `t0=1`, `t=16`. Legacy population output DOC 2 maps to forecast offset 0, DOC 9 to offset 7 and DOC 16 to offset 14. This explicit mapping avoids claiming that local array indices are the actual age of a pond. Final-harvest zeroing is disabled. Growth starts at the public weight and adds 0.15 g/day; no weights are taken from future observations.

Admission bounds are initial weight 2–17.9 g (all forecast weights stay within the 2–20 g feeding table), stocking 10,000–200,000, initial survival 0.5–1, temperature 19–32°C, DO 2–9 and nominal NH3 0–2.09. These are software experiment bounds, not husbandry recommendations. Prescribed scenarios can be physically incomplete even when their arithmetic is valid.

Three known calculation families are DPI, temperature-only and water-adjusted feeding. Training uses initial weights 5/10 g, stocking 80,000/100,000, survival 0.8/0.9 and protein 32/36%. Evaluation uses disjoint initial weights 12/16 g, stocking 120,000/160,000, survival 0.75/0.85 and protein 40%. Each family has three protein candidates; protein is observationally irrelevant in the temperature/water families, so identifying a family does not identify protein there.

Novel worlds use the actual water-adjusted feed stack with either a 25% partial harvest at offset 7, or survival declining by 0.2 over 14 days. Both are prescribed state changes absent from the candidate library. They are **not** newly invented biological mechanisms or causal water-induced mortality. The task is to recognize when constant-survival/no-harvest explanations become inadequate. A rejection does not identify which missing event occurred.

## Fixed comparison protocol

The researcher, four controls, frozen training memory, six-query budget, seed-level paired bootstrap and acceptance gates are inherited from [the original protocol](ARTIFICIAL_WORLD_RESEARCH.md). The learned transfer mechanism remains a frequency prior so this experiment changes the environment without simultaneously replacing the learning method.

The agent chooses among 36 queries: offsets 0/7/14 × temperatures 20/26/30 × DO 2.75/5 × NH3 0.1/1. The evaluator uses 16 different queries: offsets 3/10 × temperatures 22/29 × DO 3/7 × NH3 0.2/0.6. Neither evaluation inputs nor scores enter the researcher. Measurement noise is a declared synthetic uniform ±0.02 kg/day. The full model trace is attached by the host only after the investigation ends.

MAE is divided by the known initial biomass so large stocked populations do not automatically dominate the comparison. The primary loss averages this normalized error after zero through six queries. Abstention receives the same fixed loss 2; novel detection/false identification are assessed separately because that penalty makes novel prediction loss inappropriate as a success measure. Query counts are matched; model calls, acquisition and evaluation computation are not claimed to be equal lifetime compute.

The default pilot uses eight curricula, 18 training worlds and 12 worlds in each of the familiar, shifted and novel cohorts per curriculum. The familiar prior distribution is 10% DPI / 20% temperature / 70% water-adjusted; the shifted distribution is 70% / 20% / 10%. The familiar gate requires ≥5% loss reduction and a seed-level 95% interval entirely above zero. The broader gate additionally protects shifted performance, false identifications and novel rejection as in the original protocol. These gates are fixed before the farm pilot.

## Run and reproduce

```bash
cd core-be-teramina-main
.venv/bin/python -m teramina.research.artificial_worlds_cli \
  --world-family farm --seed 271828 \
  --output ../research_examples/farm_model_worlds_pilot.json
```

Run from the backend directory because the existing growth preprocessor loads its temperature CSV relative to that working directory. NumPy, Pandas and SciPy are required; no database, Django initialization, credentials or model API is used. The original `--world-family toy` remains the default.

The pre-execution manifest includes the admission result, exact research and farm source, lookup-table contents, source hashes and installed numerical package versions. The report and full JSONL journal retain findings, counterexamples, intermediate outputs, controls and negative outcomes. An existing output path is refused. Cached deterministic model outputs are shared across controls for efficiency; observations have the same action/step-indexed noise field. Cache size in host metadata is an execution detail, never an agent input.

## Broader decision boundary

This connection should tell us whether the research machinery can interrogate the platform's existing assumptions and detect when they stop explaining its outputs. It cannot prove those assumptions describe a real pond. Improving simulation fidelity, improving memory reuse and validating biology are distinct research steps. A positive result in one is not evidence for the others, and a negative result is preserved before choosing the next step.

## First connected pilot

Executed on 2026-10-12 with seed 271828 and the declared defaults: eight curricula, 144 training worlds, 288 evaluation worlds, four controls and 7,776 total queries including acquisition. The model-linked pilot took approximately 64.6 seconds on the development machine while the backend suite ran concurrently; this is not a portable timing benchmark. The [report](research_examples/farm_model_worlds_pilot.json), [pre-execution manifest](research_examples/farm_model_worlds_pilot.manifest.json) and [evidence journal](research_examples/farm_model_worlds_pilot.events.jsonl) retain the complete experiment. The manifest preserves the protocol before results were inspected.

For readability, the following errors are expressed as kg feed/day **per 1,000 kg of initial biomass** (the JSON stores the value divided by 1,000):

| Measure | Memory + active | No memory + active | Memory + random | No memory + random |
|---|---:|---:|---:|---:|
| Familiar learning-curve MAE | 0.46364 | 0.57659 | 0.57142 | 0.70105 |
| Shifted learning-curve MAE | 0.70329 | 0.62470 | 0.72670 | 0.64621 |
| Familiar mean queries to identify family | 1.0104 | 1.0104 | 1.2604 | 1.2604 |
| Shifted mean queries to identify family | 1.0000 | 1.0000 | 1.0417 | 1.0417 |
| Novel rejection by query 6 | 100% | 100% | 100% | 100% |
| Novel mean queries to reject library | 1.1563 | 1.1146 | 1.5313 | 1.5313 |

Memory reduced familiar learning-curve error by 19.6%, satisfying the predeclared familiar gate. The paired 95% interval for normalized loss reduction was [0.00008310, 0.00014747]. Under the shifted distribution, error increased 12.6%, with reduction interval [-0.00011616, -0.00004727]. The broader-transfer gate therefore failed. These are exploratory intervals across eight independently seeded curricula, not biological confidence intervals.

All training findings identified a family. All controls eventually identified known families and rejected the 96 novel state-change scenarios. Transient confidence errors still occurred before rejection: the memory-active researcher was confidently wrong at 2.08% of novel-world scored time points, versus 1.49% without memory. Zero final false identifications does not imply every intermediate claim was sound.

Post-hoc inspection of the learning curves shows that approximately 98% of the familiar active-control loss reduction came from the **zero-query prediction**. Mean queries to identify the family did not improve. This pilot demonstrates useful prior weighting in a matching scenario distribution, not improved discovery of mechanisms. The new environment is easy for a researcher already given its candidate equations: the known families are usually distinguishable with one carefully chosen query.

The broader next decision is to retain this as a model-integration and falsification baseline. A stronger cumulative-understanding experiment should test reuse of conditional relationships and discriminating queries under partial observability, protect against transient false confidence, and require an advantage after evidence collection on separately reserved tasks. More realistic biological feedback must come from justified model development and calibration, not from labelling this prior-weighting gain as pond understanding.

Verification: 669 backend tests passed with 68.54% coverage against the 57% requirement, including 21 new farm-integration checks. The focused formula/research run passed 80 tests. The original eight-curriculum toy result reproduced exactly after the shared runner was extended. Farm source, lookup-table contents, manifest and journal hashes were checked against the archived run. No production farm formulas, frontend flows or deployment settings were changed.

## Follow-up completed

The [cumulative-learning study](CUMULATIVE_LEARNING.md) implements the proposed harder observation problem, conditional experiment memory, reserved post-evidence comparison and retrospective A6/A8 record check. It preserves this original pilot. The new memory strategy failed its transfer gate, and the real records remain qualified because measured and interpolated weights cannot be distinguished. See that study for the source snapshots, exact counts, results and research decision.
