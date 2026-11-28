# Farm-cycle RSI campaign v1 — gpt-oss thinktank, qwen supporting — 2026-11-28

Configuration-level RSI on synthetic farm-model cycles with **gpt-oss:20b as the recursive-arm
proposer (main thinktank)** and **qwen3.5:4b as the frozen-arm proposer (supporting control)**,
run through the protected three-arm controller with random search as the third control.

## Why synthetic farm-model cycles

The real farm records contain two cycles (A6, A8). The RSI task gate requires at least six
eligible cycles for its disjoint development/selection/test split, so real records alone
cannot run today and the gate was not weakened. Each synthetic cycle instead runs the
audited feed/biomass stack ([`farm_model_worlds.py`](../../core-be-teramina-main/teramina/research/farm_model_worlds.py))
as a 15-day daily series under a seeded, day-varying water schedule plus measurement noise —
evidence kind `synthetic_existing_model`, recorded per world in the archive.

## Infrastructure added

| File | Change |
|---|---|
| `core-be-teramina-main/teramina/research/farm_world_records.py` | Synthetic farm-model cycle generator in RSI row format; 6–60 cycles, horizon-1 split geometry, per-world manifest |
| `core-be-teramina-main/teramina/research/local_proposer.py` | `local_genome_successors` now uses grammar-constrained structured output primary with two corrective retries; genome extraction/validation helper |
| `core-be-teramina-main/teramina/research/rsi.py` | Per-arm model routing: `model={"recursive": ..., "frozen_proposer": ...}` for the ollama proposer |
| `core-be-teramina-main/teramina/research/schemas.py` | Config-RSI `max_seconds` cap 300→7200 and `max_total_tokens` cap 100k→2M for slower local proposers |
| `core-be-teramina-main/teramina/research/rsi_cli.py` | Standalone config-RSI command: generates cycles, archives records + manifest, journals events, crash-archives errors |
| `tests/research/test_farm_world_records.py`, `test_local_proposer.py`, `test_rsi.py` | Generator, adapter and per-arm routing tests |

## Protocol (fixed before the runs)

- Tasks: 9 farm-model cycles per seed → 3 development / 3 selection / 3 test cycles,
  disjoint per cycle; target `feed_given_kg`, horizon 1 (the only horizon at which the
  15-day audited frame gives ≥3 examples in every per-cycle split).
- Budgets, identical across runs: 5 generations max, 3 candidates per generation,
  plateau stop at 2 stalled generations, 7200 s wall budget, 2048 output tokens per proposal
  call, 2M token budget. Arms matched on candidate slots.
- Proposers: recursive arm `gpt-oss:20b` (MXFP4, llamacpp), frozen arm `qwen3.5:4b`
  (nvfp4, MLX), both served by Ollama 0.40.18 with grammar-constrained output;
  random-search arm seeded. Seeds 20261128, 20261129, 20261130; fresh holdout per run.

## Results

| Seed | Gens | Stop | Final seed | Recursive (gpt-oss) | Frozen (qwen) | Random | Recursion advantage |
|---|---:|---:|---:|---:|---:|---:|---|
| 20261128 | 3 | plateau | 0.098961 | 0.098961 | 0.098961 | 0.098961 | **no** |
| 20261129 | 2 | plateau | 0.136672 | 0.136672 | 0.136672 | 0.136672 | **no** |
| 20261130 | 2 | plateau | 0.188654 | 0.188654 | 0.188654 | 0.188654 | **no** |

Proposal reliability: 9 of 9 provider calls (gpt-oss and qwen) parsed on the first
structured-output attempt. In seed 20261128, gpt-oss accepted one selection-gain candidate
and the recursion loop fed it back as the next parent (its generation-1 proposals depart
from the seed portfolio); the frozen arm accepted one candidate as well. None of the
accepted candidates beat the seed on the withheld test cycles.

## Findings

1. **Zero of three recursion advantages.** The thinktank explored the genome space under
   the gates; gains observed on selection cycles did not transfer to withheld test cycles.
   Consistent with the project's historical recursion result.
2. **The loop mechanics work end to end with local models**: per-arm model routing, gated
   acceptance, champion feedback into later proposals, matched candidate slots, archived
   negatives — all recorded in the event journals.
3. The acceptance gate did its job on the thinktank's proposals: mostly `insufficient_gain`,
   one `protected_regression`, one `selection_gain` that failed at the final gate.
4. Final losses identical across arms indicate the best policy per task is reached by the
   seed portfolio already; on these smooth synthetic series the search surface is flat
   near the optimum.

## Reproduce

From `core-be-teramina-main/`, with Ollama serving `gpt-oss:20b` and `qwen3.5:4b`:

```bash
.venv/bin/python -m teramina.research.rsi_cli \
  --output ../research_examples/farm_rsi_campaign_v1/REPEAT_seed20261128.json \
  --cycles 9 --seed 20261128 --generations 5 --candidates 3 \
  --max-seconds 7200 --max-output-tokens 2048 --max-total-tokens 2000000 --plateau 2 \
  --recursive-model gpt-oss:20b --frozen-model qwen3.5:4b
```

Each run writes `*.records.json` (records + world manifest), `*.events.jsonl` and the full
result JSON with archive, trajectory, provider usage and evidence-kind records.
