# Signal strength and measurement completion in temporal checks

## Protocol fixed before execution on 17 October 2026

The [temporal study](TEMPORAL_LEARNING.md) found that its initial pair often used water conditions that attenuated the feed response to a population change. Missing measurements also left some pairs incomplete. This experiment tests when to start a temporal check, how to choose its signal strength and whether bounded retries help. It is a diagnostic selection experiment, without learned memory or new candidate equations.

The existing Gaussian observation noise, 15% missingness, nuisance-parameter grid, action/probe grids, hypothesis library, posterior updates and identification/rejection thresholds remain unchanged. In particular, identification and transient false confidence are scored normally before a temporal check completes. No claim is suppressed to improve the score.

Five controls receive the same nominal context, observation process and eight attempted queries:

| Control | Selection rule |
|---|---|
| `scratch_active` | Unchanged active baseline with uniform priors and 20% random exploration |
| `scope_active` | Previous temporal-only control: its first two attempts compare offsets 0 and 14, selecting the first endpoint by predictive variance |
| `triggered_variance` | Use active selection until the existing belief identifies a family, then attempt a temporal pair selected by day-0 predictive variance |
| `triggered_signal` | Same trigger, selecting the temporal pair by its minimum posterior-mean output across the two endpoints |
| `signal_retry` | Fixed candidate: same signal-based pair, with at most two extra attempts to replace missing endpoint measurements |

The last three controls start at most one check and only when at least two of the eight attempts remain. Both endpoints use identical temperature, DO and ammonia. They first attempt offset 0, then offset 14, even if the first measurement is missing. The retry control then retries missing endpoints, offset 0 first, within the remaining budget and a maximum of four check attempts. A completed or exhausted check returns to the unchanged active selector. Every missing attempt consumes budget; no additional queries are granted.

Within the supplied equations, feed output scales with population. Maximizing the smaller expected endpoint output is therefore a declared proxy for observing a proportional population departure against fixed absolute noise. The selector uses only its candidate predictions and current posterior. It receives no hidden mechanism, population trajectory, host outputs, evaluation probes or grades. This proxy could fail; it is not an empirically calibrated biological sensitivity measure.

The candidate is fixed at `signal_retry`. The other controls diagnose the effects of triggering, signal choice and retries; they are not a menu from which to select a winner after evaluation. All controls have uniform priors and ignore archived memory. No training worlds or memory-acquisition queries are needed. The runner still emits frozen empty-memory records to preserve the existing evaluation boundary.

## Data and acceptance rules

Use seed **314159**, separate from earlier studies. Development has three curricula and four worlds per familiar/shifted/novel cohort, for 36 scenarios and 180 five-control investigations. Reserved evaluation has eight curricula and 12 worlds per cohort, for 288 scenarios and 1,440 investigations. Each investigation has exactly eight attempts. These are fresh instances of the existing public task families, not new-family or external validation.

Retain MAE averaged over attempts 2–8, final error, capped queries to accuracy, final identification, novel rejection and transient false confidence. Novel prediction loss is not a success measure because rejection carries a fixed abstention cost. Report attempted queries and hypothesis-prediction work; equal attempts do not establish equal total compute.

The **existing transfer gate remains unchanged**, comparing the fixed candidate with both `scratch_active` and `triggered_signal`: at least 5% familiar post-evidence error reduction with a paired 95% interval above zero, at most 5% shifted regression, at most one percentage point extra transient false confidence in each cohort, no increased final false identification and no decreased novel rejection. Passing a different criterion cannot set this gate to true or establish cumulative learning.

A separate **novelty diagnostic gate**, against `scratch_active`, requires all of:

- At least five percentage points higher final novel rejection, with a paired 95% interval for the increase entirely above zero.
- No more than 5% higher familiar or shifted post-evidence MAE.
- No increase in final false identification in any cohort, and no decrease in final correct identification on familiar or shifted cases.
- At most one percentage point extra transient false confidence in each cohort.
- No mean increase in capped queries to accuracy on familiar or shifted cases.

Use the existing 2,000-resample paired bootstrap, with curriculum seeds as independent units. Report rejection differences against every control as diagnostics. These intervals describe an exploratory public benchmark. A diagnostic pass supports only the stated selection tradeoff within these scenarios; it does not establish memory transfer, biological validity or operational fitness.

Write the source/protocol manifest and reserved-seed commitment before execution. Run development, inspect for implementation defects, and evaluate the fixed candidate once on reserved cases. Do not tune after inspecting either phase's scores. A defect requires a documented correction and a new protocol/version before any affected result is treated as valid. Preserve failures and the unchanged baseline; no automatic operational promotion follows.

## Commands

```bash
cd core-be-teramina-main
.venv/bin/python -m teramina.research.cumulative_learning_cli --strategy sensitivity --phase development --output ../research_examples/sensitivity_development.json
.venv/bin/python -m teramina.research.cumulative_learning_cli --strategy sensitivity --phase reserved --output ../research_examples/sensitivity_reserved.json
```

`--training-worlds` is rejected for this strategy because it does not acquire memory. Existing output paths are refused. Each phase produces a JSON report, a source/protocol manifest and a compressed evidence journal. The local [baseline checkpoint manifest](research_examples/checkpoints/before_sensitivity_2026-10-17.json) identifies the pre-change research source and artifacts.

This study uses local synthetic scenarios. It does not require uploads, database access, model calls, credentials or a deployment. A6/A8 observation provenance and the farm simulator's biological validity remain separate unresolved questions.

## Results on 17 October 2026

The candidate ran unchanged through development and reserved evaluation. Both phases failed the original transfer gate and the separate novelty diagnostic gate. The reserved run demonstrated better rejection of unfamiliar mechanisms, but its increase in queries to accuracy violated the declared cost criterion. Retain the active baseline.

| Phase | Generated scenarios | Five-control investigations | Attempted queries |
|---|---:|---:|---:|
| Development | 36 | 180 | 1,440 |
| Reserved | 288 | 1,440 | 11,520 |

These are 324 synthetic scenarios, with no training worlds or real farm data added. The reserved comparison has 96 scenarios per cohort. Development and reserved manifests preserve the same pre-execution protocol, source and numerical environment, along with the same reserved-seed commitment.

Artifacts: [development report](research_examples/sensitivity_development.json), [development manifest](research_examples/sensitivity_development.manifest.json), [development journal](research_examples/sensitivity_development.events.jsonl.gz); [reserved report](research_examples/sensitivity_reserved.json), [reserved manifest](research_examples/sensitivity_reserved.manifest.json), [reserved journal](research_examples/sensitivity_reserved.events.jsonl.gz). The [independent artifact audit](research_examples/sensitivity_verification.json) includes its verification source and results.

### Reserved comparison

MAE below is kg feed/day per 1,000 kg nominal initial biomass, averaged over attempts 2–8. Machine reports store one thousandth of these errors. Query counts use the same capped accuracy measure as the earlier studies.

| Measure | Active baseline | Initial variance pair | Triggered variance | Triggered signal | Signal with retries |
|---|---:|---:|---:|---:|---:|
| Familiar post-evidence MAE | 0.30861 | 0.48303 | 0.31593 | 0.31983 | 0.31649 |
| Shifted post-evidence MAE | 0.44666 | 0.68055 | 0.45803 | 0.45533 | 0.45012 |
| Familiar queries to accuracy | 2.92708 | 3.35417 | 2.95833 | 2.95833 | 2.95833 |
| Shifted queries to accuracy | 3.08333 | 3.54167 | 3.11458 | 3.20833 | 3.20833 |
| Novel rejection by attempt 8 | 84.38% | 78.13% | 94.79% | 94.79% | 98.96% |
| Novel final false identification | 15.63% | 21.88% | 5.21% | 5.21% | 1.04% |
| Novel transient false-confidence fraction | 29.56% | 38.41% | 20.05% | 19.79% | 17.19% |

The candidate rejected 95 of 96 novel cases, versus 81 for the active baseline: an increase of **14.58 percentage points**, with a paired 95% interval of **8.33–21.88 points** across the eight curriculum seeds. Final novel false identifications fell from 15 to one, and transient false confidence also decreased. Compared with the same triggered signal rule without retries, four additional novel cases were rejected; the paired rejection-gain interval was 1.04–7.29 percentage points.

Familiar and shifted error point estimates increased 2.56% and 0.77% against the active baseline. Their loss-reduction intervals crossed zero. Both stayed inside the novelty diagnostic's 5% regression allowance, but neither established the familiar prediction gain required by the original transfer gate. All controls eventually identified every familiar and shifted family correctly.

The novelty diagnostic failed its query-cost check. Familiar cases used **0.03125 more queries** on average and shifted cases **0.125 more queries** to reach the accuracy criterion. These correspond to three and 12 extra queries across the respective 96 cases. The declared gate required no mean increase; the threshold was retained despite the safety benefit. No alternative control was selected after inspecting the results.

### Completion and remaining failure

The retry candidate started checks in 277 of 288 investigations and completed 272. The signal control without retries started the same 277 checks and completed 195. Its 103 retry attempts were charged to the original eight-query budgets. The variance and signal controls selected identical action sequences in 278 of the 288 investigations, so this run provides limited separation between their scoring rules.

The remaining false identification is an inspectable counterexample: reserved curriculum 0, novel case 9. All eight measurements were present, and the temporal pair completed at attempts 3 and 4. The researcher still classified a declining-survival scenario as the known water-adjusted family. Completing a high-signal pair does not guarantee that the supplied explanation library is adequate.

This comparison establishes a bounded tradeoff in the public simulator: better detection of unsupported explanations, alongside slightly slower accuracy on known cases. It does not establish cumulative learning, general research improvement or biological validity. The next selection candidate would need to preserve the observed novelty benefit while meeting the declared quality and query-cost constraints on fresh cases. These reserved scenarios are now exposed evidence.

### Verification and disposition

The 40 focused checks passed, including 19 new sensitivity checks. The full backend suite passed **718 tests**, with **68.92% coverage** against the 57% requirement. The original cumulative-development result reproduced exactly after the shared runner gained the option to skip memory acquisition. The old active and initial-pair controls also match their prior implementation exactly on a paired test case.

The artifact audit verified manifests, embedded source, current numerical source, journals, matching pre-execution protocols and seed commitments. It checked identical measurements for repeated action/step pairs across controls, frozen empty memories before evaluation, exactly eight attempts per investigation, the confidence trigger, fixed water conditions, charged retries, and reported loss/confidence scores against the raw curves. New development and reserved world seeds were disjoint from each other and from 990 earlier training/evaluation world seeds.

The pre-change 114-file research checkpoint remains intact. Production farm formulas, real records and operational model selection were preserved. The candidate remains an archived research variant; no operational promotion follows either the novelty gain or completion of the experiment.
