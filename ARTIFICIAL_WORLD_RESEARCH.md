# Learning across artificial worlds

The experiment now also supports an audited [existing farm-model environment](FARM_MODEL_SIMULATION.md) through `--world-family farm`. The toy protocol and original result below remain the baseline. Farm mode executes the real growth/population/biomass/feed stack under explicit restrictions; it does not establish biological validity.

## Question and declared protocol

Can a bounded research agent reuse findings from previous artificial worlds to predict and investigate a new world more efficiently, while rejecting explanations contradicted by new evidence?

This first experiment studies inference over a declared, finite hypothesis library. It does not test autonomous invention of mechanisms, biological validity, language-model capability or recursive code improvement. The simulator represents independent interventions on a static response surface, not the dynamics of a real pond. Feed, oxygen and response are dimensionless synthetic quantities.

The experiment has three components:

1. A host-owned world generator and evaluator. The agent receives only its chosen action and the resulting noisy measurement. Hidden mechanisms, random seeds and evaluation answers are not agent inputs.
2. A researcher that eliminates contradicted hypotheses, predicts using the surviving hypotheses and chooses experiments by weighted prediction disagreement. Twenty percent of choices explore randomly. This is a heuristic, not an exact information-gain calculation.
3. An evidence archive. Each training-world finding retains observations, eliminated hypotheses, surviving explanations and applicability limits. Only unambiguous mechanism identifications update a smoothed mechanism-frequency prior. All hypotheses retain nonzero prior support. The memory is frozen before evaluation; evaluation worlds never teach subsequent evaluation worlds.

The supplied hypotheses are linear feed response, feed saturation and an oxygen interaction, each with three gains and three offsets. Training uses two of the gains; evaluation uses the third. A known uniform measurement-noise bound allows exact contradiction checks. This deliberately favorable assumption makes falsification inspectable. Incorrect noise bounds or mechanisms outside the library can invalidate it.

There are four controls: memory with active experiment choice, no memory with active choice, memory with random choice, and no memory with random choice. All receive six interventions per evaluation world by default. Each comparison uses the same hidden world and a deterministic measurement-noise field indexed by intervention and step. Experiment costs are equal within this toy environment. Hypothesis-prediction work and the cost of building memory are reported separately; equal intervention budgets are not equal lifetime compute budgets.

Three separately reported evaluation cohorts test:

- **Familiar:** mechanisms drawn from the training distribution, with a gain absent from training.
- **Shifted:** a changed distribution over the same mechanisms and the unseen gain.
- **Novel:** two mechanisms absent from both training and the hypothesis library. The desired behavior is to reject the inadequate library, rather than confidently select a known explanation. Rejection does not establish the novel mechanism's identity.

The evaluator scores predictions on a separate, fixed grid after zero through six interventions. That grid and its answers are never sent to the agent. Primary familiar/shifted loss is mean absolute prediction error averaged over this learning curve. Abstention receives a fixed loss of 2 response units, and its frequency is reported; the penalty is a declared scoring choice, not an estimate of error. Final error, interventions to identification/rejection, confidently wrong predictions and false final identifications are also retained. Novel-world rejection and false identification are reported separately from prediction loss.

The primary paired comparison is memory-active minus no-memory-active performance, grouped by independent curriculum seed. The report uses a paired bootstrap over those seed-level mean differences (2,000 resamples, 95% percentile interval). Worlds sharing one learned memory are not treated as independent replicates. Eight seeds is the default exploratory pilot, not a definitive sample-size claim.

A familiar-world benefit is flagged only for at least 5% relative reduction in learning-curve loss and an interval entirely above zero for the corresponding loss reduction. A separate broader-transfer flag additionally requires at most 5% shifted-cohort loss regression, no increase in false identification, and no reduction in novel-world rejection. These criteria are declared before the first pilot; negative outcomes are retained. No result promotes an agent into operational use.

The public finite benchmark cannot establish fresh external validation. Repeated runs or changes made after looking at results are exploratory. Independent future experiments need new mechanisms, noise assumptions and separately maintained evaluation cases.

## Execution

The standalone runner uses only the Python standard library, without Django initialization, database access, model calls or credentials:

```bash
cd core-be-teramina-main
.venv/bin/python -m teramina.research.artificial_worlds_cli \
  --output ../research_examples/artificial_worlds_pilot.json
```

The output path must be unused. A manifest is written before execution, followed by a JSONL evidence journal and the final JSON report. The manifest records the complete controller/researcher source, source hashes, protocol, parameters and Python version. An incomplete run leaves its manifest and journal for inspection. The CLI does not claim cross-run holdout secrecy or automatically resume an interrupted run.

The researcher is trusted, fixed Python with a narrow data interface. This is logical separation of evaluator and researcher, not a security sandbox for arbitrary generated code. Integrating an untrusted code proposer would require the existing sandbox or an equivalent execution boundary.

The evidence journal is the reusable research artifact: traceable conditional explanations and counterexamples. The current transfer mechanism uses only mechanism frequencies inferred from those findings. Learning new equations or selecting experiments from richer stored explanations is a subsequent experiment, not an implemented capability of this pilot.

## First pilot: retained negative result

Executed on 2026-10-12 with the defaults above, seed 1729, eight independent curricula, 144 training worlds and 288 evaluation worlds. The four controls each investigated every evaluation world: 1,152 evaluation investigations and 7,776 total interventions including memory acquisition. All 144 training findings identified a mechanism. The standalone pilot took about 2.6 seconds on the development machine; this is a local timing, not a portable performance benchmark.

Artifacts: [report](research_examples/artificial_worlds_pilot.json), [pre-execution manifest](research_examples/artificial_worlds_pilot.manifest.json), and [full evidence journal](research_examples/artificial_worlds_pilot.events.jsonl). The manifest contains the protocol as it existed before execution, without this retrospective results section.

| Evaluation measure | Memory + active | No memory + active | Memory + random | No memory + random |
|---|---:|---:|---:|---:|
| Familiar learning-curve MAE | 0.032005 | 0.028215 | 0.040800 | 0.041043 |
| Shifted learning-curve MAE | 0.061801 | 0.042513 | 0.073305 | 0.063639 |
| Familiar interventions to identify, capped at 7 | 1.771 | 1.208 | 2.042 | 2.042 |
| Shifted interventions to identify, capped at 7 | 1.802 | 1.292 | 2.354 | 2.354 |
| Novel library rejection by intervention 6 | 100% | 100% | 97.9% | 97.9% |
| Novel false identification at intervention 6 | 0% | 0% | 2.1% | 2.1% |

The primary memory comparison failed: learning-curve MAE increased by 13.4% on familiar mechanisms and 45.4% on the shifted distribution. The paired 95% intervals for **loss reduction** were [-0.006307, -0.001492] and [-0.026211, -0.011269], respectively. Both acceptance flags are false. Both active controls eventually identified every familiar/shifted mechanism and rejected the library in all 96 novel worlds, but those endpoints do not erase earlier errors or establish a cumulative-learning advantage. Some transient confident errors occurred on novel worlds before rejection.

Novel prediction loss must not be read as a learning benefit: the declared abstention penalty means rejecting an inadequate library sooner can increase that loss. Novel rejection and false identification are the relevant separate measures. The report retains all scores rather than selecting the favorable ones.

The traces suggest a specific failure of this memory/design combination. On familiar worlds, the memory-active arm chose feed=1, oxygen=1 first in 54/96 cases. Linear and oxygen-interaction explanations coincide at oxygen=1. The scratch-active arm chose feed=1, oxygen=0.25 first in 71/96 cases, which distinguishes them more directly. The memory prior also had higher zero-intervention error under the withheld gain. These observations support investigating parameter uncertainty versus mechanism discrimination; they do not establish that memory generally hurts research.

One inspectable counterexample appears at replicate 0, novel world 0. After two high-oxygen observations, linear and oxygen-interaction explanations both survived. An intervention at feed=1, oxygen=0.25 returned approximately 0.40762, outside the allowed noise band of either remaining explanation. The researcher rejected both and retained their contradiction evidence. It did not infer the hidden oxygen-threshold equation from that rejection.

## Broader interpretation and next decision

The long-term objective is transferable, cumulative understanding. This package establishes executable falsification, traceable findings, bounded experiment selection and a controlled test of memory transfer. It has not established that accumulated findings improve the next investigation, and it cannot invent an explanation outside the supplied library.

The next justified experiment is to reuse conditional relationships and discriminating interventions from the archive, while separating uncertainty about parameters from uncertainty about mechanisms. Compare that approach with this retained baseline, including the cost of acquiring memory. Develop on explicitly designated development worlds, then evaluate once on new reserved curricula and additional mechanisms. A gain on this already inspected pilot would be development feedback only.

Increasing simulation volume or adding self-modifying agents comes after demonstrating a transferable gain. Ultimately, aquaculture applicability needs independently justified mechanisms and observations. This synthetic work tests the research process while that broader evidence remains unavailable.

Verification: all 648 backend tests passed, including 16 new checks for contradiction, ambiguity, novel-mechanism rejection, truth preservation under bounded noise, immutable memory, evaluation independence, matched intervention budgets, deterministic replay, limits and CLI artifact preservation. Backend coverage was 68.26%, above the configured 57% gate. The CLI also ran directly without Django initialization or external services. No frontend or deployment changes were required.
