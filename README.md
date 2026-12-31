# Token-speed benchmarks for llama-swap model tuning

Run against llama-swap directly (127.0.0.1:8081), NOT through the queue proxy
(8080) — the proxy buffers SSE and distorts first-token timing.

- `bench_freetext.py` — free-text generation: short cold, 8k-prompt prefill
  (cold + warm), sustained 1,200-token decode. Counts reasoning_content too.
- `bench_tools.py` — structured output: forced tool call, auto tool choice,
  multi-tool batch (3 calls), and a 1,200-token free-form JSON control.

Both target MODEL = "qwen4-35b-unbound-v2-iq3_xxs_test" at the top of each file;
edit that line to benchmark another model. Results go into
../param-experiments.md (append a dated run section with the full param block).

## Getting the full config for the model under test

The canonical source is /llama-swap-config/config.yaml (the llama-swap container
mounts it; edit there, not inside the container). To pull the full command block
for a model, print the entry by name:

    grep -n -A 30 '"qwen4-35b-unbound-v2-iq3_xxs_test":' /llama-swap-config/config.yaml

Paste that block into the run section of ../param-experiments.md so every result
is paired with the exact params that produced it. Note: the `cmd: >` block is a
YAML folded scalar — `#` comments inside it become part of the command string,
so comment out params by deleting the lines, not with `#`.

Older scratch versions (tokbench.py … tokbench4.py, deleted 2026-12-30) were
superseded by bench_freetext.py; the tools benchmark was added 2026-12-30.
