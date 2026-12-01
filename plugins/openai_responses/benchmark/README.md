# OpenAI Responses Benchmark Tools

This directory holds the OpenAI Responses plugin's benchmark runners. These
tools are not part of the runtime plugin; they are maintainer utilities for
measuring tier/latency behavior against the checked-in model and pricing
snapshots the plugin ships.

The snapshot refresh scripts (`refresh_openai_responses_models.py`,
`refresh_openai_responses_pricing.py`) live in `../scripts/`. See
`../docs/development/model-update.md` for the full model-update runbook.

## Scripts

### Tier matrix benchmark

`run_openai_responses_tier_matrix.py` runs a matrix of OpenAI Responses
requests across auth modes (`api`, `chatgpt`), service tiers (`default`,
`flex`, `priority`, `ultrafast`), and models. It records per-run usage,
latency, and status into a cumulative JSON results store and writes a text
artifact under `artifacts/`.

The per-auth cases are:

- `api`: `api-default`, `api-flex`, `api-priority`, `api-ultrafast`
- `chatgpt`: `chatgpt-default`, `chatgpt-priority`, `chatgpt-ultrafast`

The `*-priority` cases set `fast_mode_tier: "fast"`. The `*-ultrafast` cases
set `fast_mode_tier: "ultrafast"` (wire value `ultrafast` on both backends).
The other cases leave `fast_mode_tier` unset.

Useful options:

- `--model` or `--models` (comma-separated)
- `--repeat`
- `--case-names` (comma-separated subset of the cases above)
- `--execution-mode sequential|parallel`
- `--run-scope api|chatgpt|both`
- `--desired-input-tokens`
- `--desired-output-tokens`
- `--profile` (free-form label recorded in the results store)
- `--agent-config-json` (path to a benchmark agent config JSON; see
  `kimi_ollama_benchmark_agent.json` for an Ollama-cloud example)

The script saves a text artifact under `artifacts/` containing:

- the benchmark configuration
- one section per model/tier/repeat run
- actual usage and duration metrics
- aggregate summaries per model/tier row

Cumulative results are appended to
`artifacts/openai_responses_tier_runs.json` (see
`openai_responses_tier_matrix_store.py` for the store helpers).

A light tier-latency recipe for one model with the saved ChatGPT login
(three repeats, ~2k input / ~500 output tokens):

```bash
CHATGPT_TEST_STATE_DIR="$HOME/.crystal" \
python plugins/openai_responses/benchmark/run_openai_responses_tier_matrix.py \
  --run-scope chatgpt --model gpt-6.2-sol \
  --case-names chatgpt-default,chatgpt-priority,chatgpt-ultrafast \
  --repeat 3 --desired-input-tokens 2000 --desired-output-tokens 500
```

### Tier run summarizer

`summarize_openai_responses_tier_runs.py` reads the cumulative results store
and prints aggregate summaries filtered by profile, model, and case name.

```bash
python plugins/openai_responses/benchmark/summarize_openai_responses_tier_runs.py
python plugins/openai_responses/benchmark/summarize_openai_responses_tier_runs.py \
  --profiles standard-3k-500 --models gpt-5.4,gpt-5.6-sol
```

### Tier speedup check

The summarizer also has a speedup-check mode that verifies tier latency
behavior: for one model, each higher tier must be at least `--min-speedup`
(default 20%) faster than the tier below it, per auth scope with recorded
runs (`chatgpt-default` → `chatgpt-priority` → `chatgpt-ultrafast`, and the
`api-*` equivalents). This is the decisive check when the endpoint does not
report the applied tier: saved-login runs on `gpt-6.2-sol` (2026-11-21) had
`priority` and `ultrafast` requests accepted but reported as `default`, so
only the measured latency shows whether the tier was applied.

```bash
python plugins/openai_responses/benchmark/summarize_openai_responses_tier_runs.py \
  --speedup-check gpt-6.2-sol --min-speedup 0.20
```

A higher tier whose runs all errored (for example the backend rejecting
`ultrafast` with 400) is reported as `rejected/unavailable`; the check exits
non-zero only when an available higher tier fails the threshold.

### Ollama cloud benchmark sequence

`run_ollama_cloud_benchmark_sequence.py` runs the tier matrix runner against a
local Ollama cloud endpoint for a fixed set of models and profiles. It uses
`kimi_ollama_benchmark_agent.json` as the benchmark agent config. State and
logs are written under `/tmp/`.

### Codex models snapshot refresh

The models snapshot refresh script moved to
`plugins/openai_responses/scripts/refresh_openai_responses_models.py`. See
`../docs/development/model-update.md` for the runbook.

### Pricing snapshot refresh

The pricing snapshot refresh script moved to
`plugins/openai_responses/scripts/refresh_openai_responses_pricing.py`. See
`../docs/development/model-update.md` for the runbook.

## Running the unit tests

The benchmark scripts have unit tests in the plugin test suite that load them
via `importlib.util.spec_from_file_location`:

```bash
pytest plugins/openai_responses/tests/test_run_openai_responses_tier_matrix_unit.py -q
pytest plugins/openai_responses/tests/test_openai_responses_tier_matrix_store_unit.py -q
```

## Environment

The benchmark runner loads the repo-root `.env` via `python-dotenv` so
`OPENAI_API_KEY` and other credentials can live there. ChatGPT-auth benchmark
cases use saved credentials under
`plugins/chatgpt-auth-app/tests/.manual-state` by default, or
`CHATGPT_TEST_STATE_DIR` when overridden.