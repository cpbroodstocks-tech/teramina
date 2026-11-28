# Local-model RSI campaign v1 — 2026-11-28

Time-boxed experiment: run the project's code-evolution RSI loop with **local Ollama models
as the AI proposer** instead of the Anthropic API, at matched budgets, and archive every
result per the negative-result discipline. This is Phase 5 machinery
([`code_rsi.py`](../../core-be-teramina-main/teramina/research/code_rsi.py)) pointed at the
synthetic software benchmark, extended with a local proposer backend.

## Infrastructure added

| File | Change |
|---|---|
| `core-be-teramina-main/teramina/research/local_proposer.py` | New Ollama proposer backend: grammar-constrained structured output primary, OpenAI-compatible fallback with two corrective retries, token/usage ledger events identical to the Anthropic path |
| `core-be-teramina-main/teramina/research/code_rsi.py` | `proposer="ollama"` branch; adapter added to the protected-file list |
| `core-be-teramina-main/teramina/research/rsi.py` | Same branch for configuration-level RSI (not exercised in this campaign) |
| `core-be-teramina-main/teramina/research/schemas.py` | `proposer` literal extended; code-RSI `max_seconds` cap raised 300→7200 and `max_total_tokens` cap 100k→2M for slower local proposers |
| `core-be-teramina-main/teramina/research/code_rsi_cli.py` | `--proposer ollama`, `--model`, explicit budget flags, crash archiving to `*.error.json` |
| `core-be-teramina-main/tests/research/test_local_proposer.py` | Adapter unit tests (extraction, retry, routing, model requirement) |

Protected controller hashes are recomputed at import and recorded in every run, as before.

## Protocol (fixed before the runs)

- Benchmark: `aquaculture-research-software-v1`, 12 tasks per split (grounded calculation,
  spreadsheet validation, forecasting), three disjoint splits per seed; final test evaluated
  only after search stops.
- Budgets, identical across every run: 5 generations max, 2 candidates per generation,
  plateau stop at 2 stalled generations, 7200 s wall budget, 4096 output tokens per proposal
  call, 1M token budget. Arms matched on candidate slots, as always.
- Proposers: `teramina-4b-tuned`, `teramina-4b-parent`, `cpf-4b-tuned`, `qwen3.5:4b`
  (all 4B-class, MLX, int4, served by Ollama 0.40.18) plus the deterministic control.
  Two seeds (17, 42); fresh holdout per run.

## Results

| Run | Gens | Stop | Final seed | Recursive | Frozen | Random | Recursion advantage |
|---|---|---:|---:|---:|---:|---:|---|
| deterministic_seed17 | 3 | plateau | 0.002908 | 0.002974 | 0.002974 | 0.002810 | **no** |
| teramina-4b-tuned_seed17 | 2 | plateau | 0.002908 | 0.002908 | 0.002908 | 0.002810 | **no** |
| teramina-4b-parent_seed17 | 2 | plateau | 0.002908 | 0.002908 | 0.002817 | 0.002810 | **no** |
| cpf-4b-tuned_seed17 | 2 | plateau | 0.002908 | 0.002908 | 0.002908 | 0.002810 | **no** |
| qwen3.5-4b_seed17 | 2 | plateau | 0.002908 | 0.002908 | 0.002908 | 0.002810 | **no** |
| deterministic_seed42 | 4 | plateau | 0.002670 | 0.002128 | 0.002366 | 0.001686 | **no** |
| teramina-4b-tuned_seed42 | 2 | plateau | 0.002670 | 0.002670 | 0.002670 | 0.001686 | **no** |
| teramina-4b-parent_seed42 | 2 | plateau | 0.002670 | 0.002670 | 0.002670 | 0.001686 | **no** |
| cpf-4b-tuned_seed42 | 4 | plateau | 0.002670 | 0.002366 | 0.002494 | 0.001686 | **no** |
| qwen3.5-4b_seed42 | 2 | plateau | 0.002670 | 0.002670 | 0.002670 | 0.001686 | **no** |

Three pre-fix crashes are preserved as `*.attempt1.error.json` + `*.attempt1.events.jsonl`:
the first adapter revision required the models to emit correctly escaped JSON, which the
4B models got wrong often enough to kill runs at generation 0. The archive records them
rather than hiding them.

## Findings

1. **Zero of ten recursion advantages.** Random search won every completed run; the recursive
   arm never beat both controls. This reproduces the project's own historical result
   (recursion tied random search) with local models as proposers.
2. **The only improvement came from cpf-4b-tuned (seed 42):** the recursive arm beat the seed
   (0.002366 vs 0.002670) and the frozen arm (0.002494), but not random search (0.001686).
   A real, gated gain — and a real, gated loss to the control.
3. **JSON escaping was the binding constraint, not model intelligence.** Grammar-constrained
   decoding (Ollama structured output) made proposals reliably parseable; before that,
   unescaped quotes inside embedded Python broke roughly half of all proposals. The models
   still frequently emit syntactically invalid Python (e.g. `invalid_agent` for 3 of 4
   teramina-4b-tuned candidates), which the WASM sandbox correctly rejects.
4. **Tuned vs parent showed no proposer advantage** at this benchmark, this budget, and
   these models — the honest reading is "not established," not "no difference."
5. Wall-clock cost: ~1.5 h total, models resident on the MacBook's GPU, zero API spend.

## Reproduce

From `core-be-teramina-main/`, with Ollama serving on `localhost:11434`:

```bash
.venv/bin/python -m teramina.research.code_rsi_cli \
  --output ../research_examples/local_rsi_campaign_v1/REPEAT_seed17.json \
  --generations 5 --seed 17 --candidates 2 --max-seconds 7200 \
  --max-output-tokens 4096 --max-total-tokens 1000000 --plateau 2 \
  --proposer ollama --model teramina-4b-tuned:7be19198ee1da8ac
```

Every run writes a `*.events.jsonl` journal and a full result JSON with the archive,
trajectory, provider usage, controller hashes and sandbox provenance.
