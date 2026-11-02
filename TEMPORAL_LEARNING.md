# Temporal checks and bounded experimental memory

## Protocol fixed before execution — 2026-10-13

The previous [cumulative-learning study](CUMULATIVE_LEARNING.md) found that paired-query strategies concentrated on one time point and missed unfamiliar population changes. This follow-up tests whether a small temporal check and bounded memory guidance improve the active researcher. It does not change the farm formulas, observations, candidate equations or evidence thresholds.

Four controls receive identical nominal context and eight attempted measurements:

| Control | Selection rule |
|---|---|
| `scratch_active` | Unchanged variance-based active researcher, uniform prior and 20% random exploration |
| `scope_active` | First two attempts compare day 0 and day 14 under identical water conditions; remaining attempts use active selection |
| `hybrid_no_scope` | Active selection with bounded learned environmental-contrast guidance, without the temporal check |
| `hybrid_memory` | Temporal check followed by active selection with bounded learned guidance |

For the temporal pair, choose the highest predictive-variance day-0 action, then measure day 14 at the same temperature, oxygen and ammonia. Missing attempts still consume the budget; no retries are added. The pair reserves attempts, not guaranteed successful observations. All posterior updates and rejection/confidence rules remain identical across controls, including before the temporal pair completes.

For memory guidance, use the previous acquisition method and frozen evidence archive. Rank environmental contrasts by inferred between-family separation relative to within-family scatter. Match the changed environmental endpoint to available actions irrespective of day. Scale scores by their maximum and multiply predictive variance by a factor between 1 and 1.25. Thus a memory preference cannot select an action with less than 80% of the maximum variance unless random exploration selects it. Zero learned scores fall back to variance selection. Priors remain uniform; no training label from the host enters memory. Transferring an environmental response across time is an explicit assumption being tested.

The candidate is fixed at `hybrid_memory`; no best-arm selection follows evaluation. The other memory arm diagnoses the temporal component, and `scope_active` isolates the contribution of memory. The new design is manually specified from the old failure, not autonomously invented by the research agent.

## Data, budget and acceptance

Use seed **271829**, separate from the previous study. Development uses three curricula, nine training worlds per curriculum and four evaluation worlds per cohort. Reserved evaluation uses eight curricula, 18 training worlds per curriculum and 12 evaluation worlds per familiar/shifted/novel cohort. The previous reserved tasks are exposed development evidence and are not reused for a new validation claim. All new memories freeze before any evaluation; retain immutable source/protocol manifests and compressed evidence journals. Fresh seeds provide new instances of the same task families, not external or new-family validation.

Keep the prior study's hidden stocking/weight/protein grid, noise, 15% missingness, three known mechanisms, two unfamiliar population-change mechanisms and separate probe grid. The primary metric remains normalized prediction MAE averaged over attempts 2–8. Novel rejection and false confidence remain separate: the 0.1 rejection loss makes lower novel prediction loss unsuitable as a success measure. Count training costs separately; equal evaluation queries do not imply equal lifetime compute. The prediction-work counter counts hypothesis predictions, not every scoring operation or evaluator calculation.

The candidate must meet the previous prediction/safety gate against **both** `scratch_active` and `scope_active`: at least 5% familiar error reduction with a paired 95% bootstrap interval above zero; at most 5% shifted error regression; at most 0.01 extra transient false-confidence fraction in each cohort; no increased final false identification; and no decreased novel rejection. Additionally, familiar mean queries to accuracy must improve with a paired 95% interval above zero against both controls, with no mean slowdown on shifted cases. Accuracy means two consecutive normalized errors at most 0.001; unsuccessful runs receive the budget-plus-one value of 9. Intervals use curriculum seeds as independent units. These are exploratory public-benchmark intervals.

Run the declared development batch, inspect it for implementation defects, then evaluate the fixed candidate once on fresh reserved cases. Do not tune parameters after inspecting reserved scores. A failed gate retains the baseline and the negative evidence. No automatic operational promotion or biological-validation claim follows this study.

## Commands

```bash
cd core-be-teramina-main
.venv/bin/python -m teramina.research.cumulative_learning_cli --strategy temporal --phase development --output ../research_examples/temporal_development.json
.venv/bin/python -m teramina.research.cumulative_learning_cli --strategy temporal --phase reserved --output ../research_examples/temporal_reserved.json
```

The original CLI mode and all previous artifacts remain available. No real-record changes, calibration, hypothesis invention, database access, paid model calls or deployment are part of this comparison. A6/A8 measurement provenance remains unknown.

## Results — 2026-10-13

The declared candidate ran unchanged through development and reserved evaluation. Development failed its gate; no parameter tuning followed. The reserved comparison also failed both the prediction/safety gate and the speed gate. Retain the unchanged active baseline.

| Phase | Training worlds | Evaluation worlds | Four-control investigations | Total attempted queries |
|---|---:|---:|---:|---:|
| Development, 3 curricula | 27 | 36 | 144 | 1,476 |
| Reserved, 8 curricula | 144 | 288 | 1,152 | 10,944 |

This follow-up adds 495 generated scenarios, not real farm datasets. Each reserved evaluation cohort contains 96 scenarios. The paired strategies receive no extra measurements. Development and reserved elapsed times were 20.5 and 213.5 seconds with other checks running concurrently; these are not portable timing benchmarks.

Artifacts: [development report](research_examples/temporal_development.json), [development source/protocol manifest](research_examples/temporal_development.manifest.json), [development journal](research_examples/temporal_development.events.jsonl.gz); [reserved report](research_examples/temporal_reserved.json), [reserved source/protocol manifest](research_examples/temporal_reserved.manifest.json), [reserved journal](research_examples/temporal_reserved.events.jsonl.gz). The manifests preserve this protocol before results were added.

### Reserved evidence

MAE is expressed below as kg feed/day per 1,000 kg nominal initial biomass, averaged over attempts 2–8. The machine reports store one thousandth of these error values. Query counts use the declared capped accuracy metric.

| Measure | Active baseline | Temporal check only | Memory only | Temporal check + memory |
|---|---:|---:|---:|---:|
| Familiar post-evidence MAE | 0.3541 | 0.5821 | 0.3592 | 0.5880 |
| Shifted post-evidence MAE | 0.4576 | 0.6176 | 0.4704 | 0.6562 |
| Familiar queries to accuracy | 2.8854 | 3.4167 | 2.8854 | 3.4167 |
| Shifted queries to accuracy | 3.1563 | 3.5417 | 3.1667 | 3.4688 |
| Novel rejection by attempt 8 | 73.96% | 71.88% | 77.08% | 73.96% |
| Novel final false identification | 26.04% | 28.13% | 22.92% | 26.04% |
| Novel transient false-confidence fraction | 40.89% | 44.40% | 38.80% | 43.49% |

The candidate's familiar error increased **66.06%** against the active baseline. The paired 95% interval for normalized loss reduction was [-0.00038493, -0.00011755]. Shifted error increased **43.42%**, with reduction interval [-0.00031840, -0.00008671]. Familiar investigations took 0.53125 more queries on average, with a query-saving interval of [-0.79167, -0.27083]. Shifted investigations took 0.3125 more queries on average.

Against the same temporal strategy without memory, the candidate had 1.01% higher familiar error; the interval crossed zero. Shifted error increased 6.26%, exceeding the allowed 5% regression. Familiar speed was unchanged. Novel rejection matched the original baseline (71 of 96 cases), but transient false confidence increased by 2.60 percentage points, beyond the allowed one-point increase. All controls ultimately identified the known families without false identification on familiar and shifted cases. Correct final identification alone therefore misses the learning-speed and novelty failures.

Memory without the temporal check rejected three more novel cases than the baseline, but its familiar and shifted point-estimate errors were higher. This is a secondary diagnostic result, not a selected winner or proof of reliable improvement. Lower novel prediction loss is not a benefit: the fixed abstention cost makes rejecting an inadequate library costly in that metric. Use rejection and false identification to interpret novelty.

### What this comparison resolves

The temporal-only control also increased familiar and shifted error relative to the baseline. That comparison isolates a cost of this temporal selection rule; the main regression cannot be attributed only to memory. Memory changed the candidate's action sequence relative to the temporal-only control in 35 familiar, 78 shifted and 10 novel cases. It was active, but did not add the required benefit.

All 96 novel candidate investigations selected the same initial environmental conditions: temperature 30, DO 2.75 and NH3 1. At those conditions, the existing water-adjustment factors multiply temperature-based feed by approximately 0.296. This attenuates the feed-output response to a population change relative to DO 5 and NH3 0.1. Only 67 of the 96 reserved temporal pairs had both measurements present. These are post-hoc diagnostics: they suggest sensitivity and missingness matter in addition to time coverage, but do not establish how much each caused the regression.

The broader conclusion is narrower than “temporal checks do not work.” This particular two-attempt check, selected by variance among known explanations, did not improve research under the declared budget. It still depends on a criterion optimized to distinguish supplied hypotheses. A future candidate should explicitly test sensitivity to departures from those hypotheses, with measurement completion accounted for inside the same budget. Any such candidate needs new reserved cases; this run is now exposed evidence, not a reusable validation set.

### Verification and disposition

The 21 focused tests passed, including eight new temporal-selection checks. The full backend suite passed **699 tests**, with **68.84% coverage** against the 57% requirement. The original cumulative-development result reproduced exactly after the shared runner was extended. Source/protocol/journal hashes were verified, every memory froze before evaluation, evaluation memory hashes remained unchanged, and all old/new development/reserved world-seed sets were disjoint. Each investigation used exactly eight attempts; every protected pair held water conditions fixed at offsets 0 and 14.

No candidate was promoted, and no production farm formulas or real records were changed. This completes the authorized selection change and fresh controlled evaluation. It establishes another bounded negative result, not improved cumulative understanding or biological validity.
