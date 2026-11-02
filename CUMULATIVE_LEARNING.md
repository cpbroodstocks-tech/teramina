# Cumulative learning under uncertain farm scenarios

## Question and broader objective

Does reusing evidence-backed relationships and discriminating experiments improve a new investigation **after measurements have been collected**, beyond both an unchanged variance-based researcher and the same contrast strategy without learned memory?

This follows the toy and connected farm-model baselines. It changes the observation problem and memory mechanism, not the production farm formulas. Success is transferable research capability; matching the assumed simulator still does not establish biological validity.

## Protocol fixed before the reserved run

- Use the admitted Growth → Population → Biomass → Feed stack described in `FARM_MODEL_SIMULATION.md`.
- Hide initial stocking scale (0.7/0.85/1/1.15/1.3 times reported stocking), initial-weight offset (-0.5/0/+0.5 g), protein and calculation family. The researcher receives nominal starting context and a declared candidate library, not the true parameters.
- Add independent Gaussian observation noise with standard deviation 0.001 × nominal initial biomass in kg, plus 15% missing measurements. These are synthetic noise assumptions, not empirically calibrated sensor errors. Missing attempts consume the query budget. No observations are interpolated.
- Retain three known calculation families: DPI, temperature and water-adjusted feed. Supply all combinations of the nuisance parameters as candidate explanations. Novel evaluation worlds contain the existing prescribed partial-harvest or declining-survival paths, which are absent from the candidate library.
- Use paired experiments differing in temperature, oxygen, ammonia or forecast day. The archive stores the paired observations, relative response, inferred family, uncertainty, source experiment identities and contradicted predictions. These are conditional relationships within the supplied model scope.
- Build memory from training measurements only. Family labels in the archive come from the researcher's posterior, never simulator labels. Unresolved cases remain archived but do not train the contrast statistics.
- Compare four controls: uniform-prior variance selection; learned frequency-prior variance selection; learned contrast selection with a uniform family prior; and the same contrast strategy without learned statistics. The last control separates the engineered strategy from the value of accumulated evidence.
- The variance baseline chooses a query with large posterior prediction variance. The contrast strategies complete paired queries. Learned memory ranks pairs by between-family separation relative to observed within-family scatter. Without learned statistics, it rotates through the same pairs. Both keep random exploration. No strategy sees held-out answers or grades.
- Use Gaussian likelihood updates instead of exact bounded-noise elimination. Check library adequacy against the minimum candidate chi-square statistic, with a per-look threshold of 0.001/12. This bound relies on the supplied Gaussian-noise assumption. A family claim requires posterior ≥0.95 and at least two non-missing, distinct query contexts.
- Give every evaluation control eight attempted queries, including failed measurements. Record acquisition costs and prediction work separately; equal query budgets do not imply equal lifetime compute.

The primary known-world metric is normalized prediction MAE averaged over query steps **2 through 8**, excluding the zero- and one-query results. The evaluator uses the existing farm benchmark's separate probe grid. Abstention receives a fixed normalized loss of 0.1. Novel rejection, false identification and transient false confidence are reported separately; novel prediction loss is not a success measure.

Also report final prediction error, queries to two consecutive predictions below normalized MAE 0.001 (1 kg feed/day per 1,000 kg initial biomass), claim accuracy, missing-attempt counts and the full learning curve. A failed accuracy target is censored at budget+1; it is not silently omitted.

Use three development curricula for implementation/debugging and eight reserved curricula for the final exploratory comparison. Each reserved curriculum has 18 training worlds and 12 worlds per familiar/shifted/novel cohort. Training uses nominal initial weights 5/10 g, stocking 80,000/100,000, survival 0.8/0.9 and protein 32/36. Evaluation uses nominal weights 12/16 g, stocking 100,000/120,000, survival 0.75/0.85 and protein 40. All true contexts stay inside the admitted simulator domain. Familiar and shifted calculation-family proportions remain 10/20/70 and 70/20/10 percent.

Archive a reserved-seed commitment and all source/protocol hashes before execution. Freeze **all** training memories before evaluating any worlds. No selection or code change uses reserved scores. This is a logically withheld public benchmark, not a secret or independently administered external evaluation. Re-running it after inspection is exploratory reuse.

The transfer gate requires at least 5% familiar post-evidence loss reduction against both the variance baseline and contrast-without-memory, with paired 95% bootstrap intervals entirely above zero across curriculum seeds. It also requires no more than 5% shifted loss regression, no more than 0.01 increase in transient false-confidence fraction, no increase in final false identification, and no reduction in novel rejection against either control. Preserve negative results. Never promote the researcher operationally from this experiment.

## Reality check

The owner confirmed the A6/A8 example-directory files in the conversation. Treat them as owner-confirmed farm records, while retaining unknown measurement/interpolation provenance. The CSVs have only early-cycle data, different survival representations and incomplete water chemistry; they cannot automatically validate the admitted feeding simulator.

Run a read-only, versioned review of both files with explicit columns/units and original row references. Compare the existing fixed 0.15 g/day and rolling-ADG backtests against the reported ABW series at 7- and 14-day horizons, retaining only targets in the final 30% of reported culture days. Use only observations available at each forecast cutoff. This is a retrospective tail check, not a pristine external holdout or calibration of the simulator.

Flag repeated linear segments as possible interpolation, never proof. Report missing NH3/protein/biomass and the fraction of weights outside the feeding-table domain. No feed-efficacy, survival-effect or causal intervention claim is possible from these checks. Do not infer that an interpolated target is an independent measured outcome, tune the simulator to this review, or merge these records into the synthetic benchmark.

## Execution

```bash
cd core-be-teramina-main
.venv/bin/python -m teramina.research.cumulative_learning_cli --phase development --output ../research_examples/cumulative_development.json
.venv/bin/python -m teramina.research.cumulative_learning_cli --phase reserved --output ../research_examples/cumulative_reserved.json
.venv/bin/python -m teramina.research.farm_records_check --manifest ../research_examples/farm_records_manifest.json --output ../research_examples/farm_records_review.json
```

Run from the backend directory, using its installed numerical dependencies. No database, model API, credentials or external data transmission is required. Commands refuse to overwrite their artifacts. The experiment writes a source/protocol manifest before execution and a compressed JSONL evidence journal. The record review preserves source hashes, selected values and row references; it does not edit the source files.

## Results — 2026-10-12

Both phases ran with the fixed defaults and seed 161803. Development results were inspected before the reserved run; no implementation or selection-rule changes followed that inspection. Each pre-execution manifest preserves the protocol before this results section was added.

| Phase | Curricula | Training worlds | Evaluation worlds | Four-control investigations | Attempted queries, including training |
|---|---:|---:|---:|---:|---:|
| Development | 3 | 27 | 36 | 144 | 1,476 |
| Reserved | 8 | 144 | 288 | 1,152 | 10,944 |

These are 495 generated scenarios across both phases, not 495 farm datasets. The separate real-record review used **two files and 68 daily rows**. Reserved evaluation includes 96 scenarios in each of the familiar, shifted and novel cohorts. Its 144 training worlds produced 141 identified findings and three unresolved findings; all 141 identifications matched the host's hidden family in the subsequent audit. Host labels were not used to build memory.

Artifacts: [development report](research_examples/cumulative_development.json), [development manifest](research_examples/cumulative_development.manifest.json), [development journal](research_examples/cumulative_development.events.jsonl.gz); [reserved report](research_examples/cumulative_reserved.json), [reserved manifest](research_examples/cumulative_reserved.manifest.json), [reserved journal](research_examples/cumulative_reserved.events.jsonl.gz). Development and reserved runtimes were approximately 35.3 and 156.9 seconds on this machine, with other work running concurrently; these are not portable performance benchmarks.

### Reserved comparison

Errors below are kg feed/day per **1,000 kg nominal initial biomass**, averaged over query steps 2–8. The JSON stores normalized values, one thousandth of the displayed errors. Lower errors are better; higher novel rejection is better.

| Measure | Active, no memory | Active, frequency memory | Paired queries, learned memory | Paired queries, no memory |
|---|---:|---:|---:|---:|
| Familiar post-evidence MAE | 0.4240 | 0.3644 | 1.2587 | 1.7371 |
| Shifted post-evidence MAE | 0.4477 | 0.4827 | 1.0030 | 1.0129 |
| Familiar queries to accuracy, capped at 9 | 3.2604 | 3.1354 | 4.9375 | 5.9375 |
| Shifted queries to accuracy, capped at 9 | 3.0729 | 3.0313 | 4.3854 | 4.1250 |
| Novel rejection by query 8 | 81.25% | 80.21% | 21.88% | 19.79% |
| Novel final false identification | 18.75% | 19.79% | 68.75% | 77.08% |
| Novel transient false-confidence fraction | 32.42% | 33.46% | 55.21% | 35.16% |

**The transfer gate failed.** Learned contrasts reduced familiar error by 27.54% against the same paired-query strategy without memory. The paired 95% bootstrap interval for normalized loss reduction was [0.00001586, 0.00081463]. This is evidence of a benefit from accumulated measurements within that strategy on these tasks.

However, familiar error was 196.85% higher than the active baseline, with reduction interval [-0.00133832, -0.00042361]. Shifted error was 124.03% higher than the active baseline. Against paired queries without memory, shifted improvement was only 0.98%, with an interval crossing zero. The memory strategy also increased transient false confidence and rejected far fewer unfamiliar mechanisms than the active baseline. Development likewise failed its gate; its negative result was retained without tuning the candidate before reserved evaluation.

The novel-world error fields in the machine report must not be read as evidence that the paired strategies are better: rejecting an inadequate library incurs the declared 0.1 abstention loss. A confidently incorrect explanation can therefore score a lower prediction loss than rejection. The separate novelty and false-confidence measures determine adequacy here. Even the retained active baseline falsely identified 18 of 96 novel cases at the final step; it remains an experimental comparator, not a validated operational researcher.

### What the traces suggest

Post-hoc inspection found that each paired-query strategy spent 720 of 768 novel-world attempts (93.75%) at day 7. The active baseline spent 141 of 768 at day 7 and 627 at the temporal endpoints. The learned criterion rewards separation between known families; temporal changes that challenge all supplied explanations can receive little attention. The fixed pair order without memory also delays temporal checks beyond most eight-query budgets.

This supports a concrete failure hypothesis: recognizing a familiar environmental response can crowd out experiments that test whether the explanation applies across time. The traces show the allocation imbalance, but do not independently prove its causal contribution. A future revision should compare a protected temporal scope check plus uncertainty-based selection against the unchanged baseline on fresh reserved seeds. This is a research decision arising from the result, not a tested improvement or a reason to reinterpret the failed gate.

The archive contains measurements, inferred relationships, provenance and counterexamples. This implementation reuses family counts or contrast statistics; it does not invent new equations or demonstrate general cumulative understanding. The broader requirement is knowledge that improves experiment selection while preserving the ability to say that none of the available explanations fits.

### Qualified real-record review

The owner confirmed that measured versus interpolated ABW rows are **unknown** and requested qualified retrospective results. That uncertainty remains explicit in the [mapping manifest](research_examples/farm_records_manifest.json) and [record-review report](research_examples/farm_records_review.json). Source files were read without modification.

| Record | Days / rows | Horizon | Forecasts per model | Fixed 0.15 g/day MAE (g) | Rolling ADG MAE (g) |
|---|---:|---:|---:|---:|---:|
| A6 | 1–32 / 32 | 7 days | 10 | 0.31934 | 0.42739 |
| A6 | 1–32 / 32 | 14 days | 10 | 0.91571 | 0.90639 |
| A8 | 1–36 / 36 | 7 days | 11 | 0.31619 | 0.13411 |
| A8 | 1–36 / 36 | 14 days | 11 | 0.70609 | 0.52451 |

Only targets in the final 30% of each reported series were scored. Each prediction uses data available at its cutoff; overlapping targets and possible interpolation mean these are not independent biological samples. There are 84 model predictions across 42 cutoff/horizon cases.

At 14 days, the fixed model overpredicted both recorded series: mean signed errors +0.91571 g for A6 and +0.70609 g for A8. Rolling ADG reduced these errors but underpredicted on average and was worse at A6's seven-day horizon. There is no uniformly superior growth model established here. These discrepancies motivate testing growth that varies with stage, after obtaining identifiable measured targets; they do not justify calibrating biological dynamics from this review.

61 of 68 reported weights are below the feeding table's 2 g minimum. NH3 is absent in both files; reported DO is constant at 6. Survival is represented differently (100 in A6 and 1 in A8), and this review retains the raw values rather than silently harmonizing them. A6 has several exactly linear ABW segments, flagged as possible interpolation, not proof. These files cannot establish the feeding simulator's biological validity or causal effects of feed and water conditions.

### Verification and decision

The full backend suite passed **691 tests**, with **68.77% coverage** against the 57% requirement. The 22 new focused checks cover hidden-information boundaries, missing measurements, frozen memory, paired controls, source provenance, invalid records and forecast leakage. Manifest/source/journal hashes were verified; all memories were frozen before evaluation and unchanged afterward; training/evaluation and development/reserved world seeds were disjoint. Original CSV hashes still match the review.

Retain the active baseline, the negative result and the evidence archive. Do not promote the learned paired-query strategy. The completed experiment makes the next improvement falsifiable: spend measurements on both discrimination among known explanations and checks that can invalidate the entire explanation set. Real-record provenance remains a separate requirement for biological validation.

The [temporal-check follow-up](TEMPORAL_LEARNING.md) implements this next comparison with bounded memory guidance, a separate temporal-check control and fresh scenario seeds. This study's reserved cases are now exposed development evidence; its artifacts remain unchanged.
