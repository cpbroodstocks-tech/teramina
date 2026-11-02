# Agent code evolution without owner data

Teramina now has a software development mode that runs research agents and their successor-proposal code inside WebAssembly. It generates synthetic aquaculture tasks, scores candidates with a protected host evaluator, archives exact source changes and compares recursive generations with frozen-proposer and random-search controls. Development does not require your farm records, Google account, model API key or Docker installation.

In the platform, open **Research → Agent improvement → Agent code · synthetic research benchmark**. The existing configuration mode continues to use your frozen Excel/Google Sheets datasets. Code mode stores its generated benchmark separately and never creates operational farm observations.

## Run independently

The standalone command needs the backend Python environment and installed requirements, but no Django settings, MongoDB, login, Redis or worker:

```bash
cd core-be-teramina-main
.venv/bin/python -m teramina.research.code_rsi_cli \
  --output ../research_examples/code_rsi_software_trial.json \
  --generations 3 --seed 17
```

It writes a complete report and an adjacent `.events.jsonl` journal. The report contains the initial and selected agents, every candidate's source and unified diff, decisions, numerical results, controller source snapshots, benchmark hash, runtime artifact hash and package versions. The journal records decisions and provider reservations during execution, so a failed run still has an inspectable history.

To continue or roll back, extract an agent's `genome.source` into a `.py` file and use `--source path/to/agent.py`. The platform instead offers saved code versions through **Starting agent version**. Only seed or accepted versions from completed runs can be reused; ownership and source hashes are checked.

The API route is `POST /api/research/code-rsi`. It creates a persisted run without `snapshot_id`, using the normal run inspection, export, cancellation and retry endpoints. Platform execution still needs the application's authentication, MongoDB and worker. A real Celery worker with an in-memory transport was exercised during development; production Redis transport remains a separate deployment check.

## What changes recursively

Each source artifact defines two functions:

```python
def solve(task):
    # Return a structured calculation, validation result or forecast.
    ...

def propose(source, feedback, count, generation, seed):
    # Return complete successor source strings and a proposal instruction.
    return {"sources": [...], "instruction": "..."}
```

The current accepted agent executes both functions inside the sandbox. Its `propose` function produces later source versions. Acceptance considers solving quality and a smoke check that the successor can still propose agents. A successor's implementation then controls the next generation; the frozen control always uses the original source to propose.

The default local proposer uses explicit source-template mutations. It changes forecast code, history windows and the mutation step used by descendants. This is useful for exercising real source execution and recursive lineage, while exposing the limits of a small, predefined mutation space. It does not claim autonomous invention of new algorithms.

With `--proposer anthropic`, the sandboxed agent's instruction guides a host-mediated model call that can return complete new `solve` and `propose` implementations. The provider receives current agent source and development summaries, without the host evaluator, hidden expected answers, owner workbooks or credential files. Set `ANTHROPIC_API_KEY` and optionally `RESEARCH_AGENT_MODEL` in the command environment. No key was configured during this development session, so live model-generated code remains unverified.

## Synthetic task families

The benchmark has 12 tasks per development, selection and final partition, with distinct seeded variants:

| Family | Checked behavior |
|---|---|
| Grounded calculation | Mean, sum and latest measurements; decimal commas; explicit unit conversion; missing versus zero; corrected records; exact supporting cell references |
| Spreadsheet validation | Required blanks, invalid negative values and duplicate identities; explicit zero remains valid |
| Forecasting | Linear, accelerating, decelerating, stationary, noisy and irregularly sampled numerical series |

The host generates expected values and cell references and retains them outside the guest. The guest receives only task inputs. Candidate-submitted grades or extra answer fields cannot replace the evaluator. Malformed answers receive maximal loss; missing or incorrect citations fail grounded tasks. Numerical loss is bounded relative error, averaged first within each family and then across the three families.

Selection requires the declared relative improvement and protects each family's loss against excessive regression. The defaults are 2% improvement and at most 5% family regression, with numerical floors. Final expected answers are scored only after all generation arms stop. Tests verify that changing final answers cannot change the selected agent code.

These are synthetic software tasks with shared families across partitions. The benchmark is public and is not calibrated against shrimp biology. Final variants test software behavior; they do not prove general intelligence, biological efficacy or transfer to new task families.

## Execution boundary and limits

The runtime uses a pinned MicroPython WASI artifact from [micropython-wasm](https://github.com/simonw/micropython-wasm) and [Wasmtime](https://docs.wasmtime.dev/security.html). Every operation starts a fresh interpreter in a separate host worker process. Candidate source is parsed on the host but is executed only inside WebAssembly. This is a MicroPython subset of Python; NumPy, Pandas, Django and arbitrary CPython packages are unavailable.

The worker supplies no preopened host directories, inherited environment, sockets or host callbacks. WASM linear memory is limited to 32 MiB, fuel to 100 million instructions per call, combined stdout/stderr to 256 KiB, and WASM stack to 256 KiB. Guest execution has a four-second epoch timer, the worker has a POSIX CPU limit, and the parent terminates calls exceeding eight seconds. Fuel counts instruction progress, not identical physical compute across machines.

Source artifacts are limited to 16,000 bytes and input packets to 128 KiB. The linear-memory limit does not cap total native worker RSS; Wasmtime compilation and host Python use additional memory. The fixed trusted WASM artifact and bounded streams limit the exposed surface, but this experimental runtime is not a complete multi-tenant security certification. macOS/Linux development is the supported path.

Adversarial tests exercised real host-file read attempts, environment access, socket imports, host callbacks, infinite computation, growing allocations and output flooding. All were denied or stopped. Each candidate has an isolated guest state. The evaluator and controller remain outside the candidate's executable environment; their source snapshots and hashes are retained in the report.

## Budgets and recovery

The default trial uses three generations, two candidates per arm, a 180-second execution-attempt budget and 32,000 provider tokens. All three arms receive equal candidate slots and per-call fuel ceilings. The random control samples bootstrap window/step templates; it does not uniformly sample arbitrary programs or match the full AI-generated source space. Actual fuel and token consumption can differ; failed executions may use a recorded conservative fuel upper bound. Selection-evaluation counts exclude development and final calls. Results therefore do not assert equal total compute.

Optional model calls count input tokens before generation and persist input-plus-maximum-output reservations. Returned usage settles the reservation before parsing generated code, including malformed JSON. Unsettled reservations survive retries. This bounds proposal tokens within a run; it is not an account-wide monetary cap. Platform retries preserve the request and ledger and restart the search rather than resuming an exact instruction.

The standalone journal similarly preserves provider reservations when reusing its output path. Changing output paths creates another local trial. CLI freshness checks use that output path; the platform checks completed trials with the same benchmark hash for the owner. Neither check establishes that a public benchmark has never been inspected elsewhere. Repeated results remain exploratory.

No accepted source automatically edits the application repository or replaces the operational assistant. Generated agents execute as versioned research artifacts. Broader CPython tools and whole-application changes need another isolated execution service and a suitable benchmark before adoption.

## Development evidence

A browser trial began with no uploaded datasets, queued a run through a real Celery worker using memory transport, executed code in WebAssembly and exported the report. Desktop and 390-pixel checks had no browser exceptions or global page overflow. Test authentication and the database were isolated; no owner farm records were used.

At seed 17, the three-generation trial produced mean final losses near 0.002908 for the original agent, 0.002974 for recursive successors, 0.002974 for the frozen proposer and 0.002810 for random search. The selected recursive source improved on selection tasks and regressed on final tasks. The report records no recursion advantage. This negative outcome verifies that the comparison can reject apparent improvement after selection.

The platform UI adds code mode alongside configuration mode. Its total JavaScript allowance was increased from 3 MiB to 3.1 MiB to accommodate this feature; the 500 KiB individual-chunk limit remains enforced. Final verification passed 632 backend tests (68.08% coverage) and 235 frontend tests across 39 files (coverage thresholds met), plus type checking, lint, production build and bundle checks. The final bundle totals 3,146,894 bytes. One intermediate concurrent run timed out in an existing commercial-form test; the frontend-only rerun passed without changing that feature. The [standalone trial report](research_examples/code_rsi_software_trial.json) includes complete source artifacts and controller snapshots.
