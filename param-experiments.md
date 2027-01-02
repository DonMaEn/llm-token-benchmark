# llama-swap parameter experiments — qwen4-35b-unbound-v2-iq3_xxs_test

Baseline recorded: 2026-12-30. Measured directly against llama-swap (127.0.0.1:8081),
not through the queue proxy (proxy buffers SSE and distorts first-token timing).

## Current params (config.yaml entry, line ~219)

    /app/llama-server
      -m /models/Qwen4-35B-A3B-Unbound-v2-IQ3_XXS-00001-of-00002.gguf
      --mmproj /models/Qwen4-35B-A3B-Unbound-v2-mmproj-Q8_0.gguf
      --ple /models/Qwen4-35B-A3B-Unbound-v2-engram-Q8_0.gguf
      --port ${PORT}
      -ngl 99
      --n-cpu-moe 40
      --moe-cache-mib 512
      -ot "per_layer_token_embd=CPU"
      --spec-type draft-mtp
      --spec-draft-n-max 3
      -c 196608
      -fa on
      -ctk q4_0
      -ctv q4_0
      --load-mode mmap
      --lazy-mode on
      --jinja
      --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0

## Measured speeds (this param set)

Server-reported timings (non-streaming, 36-token prompt, 269 tok generated):
- prompt: 36.9 tok/s (small-prompt, overhead-dominated)
- decode: 33.7 tok/s
- speculative decoding (draft-mtp, n_max 3): 207 draft tokens, 199 accepted (~96% acceptance)

Streaming benchmarks (benchmarks/bench_freetext.py, reasoning model — counts reasoning_content too):
- prefill, cold 8,028-token prompt: first token 0.38 s -> ~21,000 tok/s
- prefill, warm repeat: 0.14 s (prompt cache)
- decode, sustained 1,200-token generation: ~23.5 tok/s
- decode, short 269-token generation: ~33-37 tok/s
- first token after prompt processing: ~0.1-0.75 s warm

Summary for this param set: ~21k tok/s prefill (large prompts), ~24-37 tok/s output
depending on generation length.

## Experiment log

(append results here as params change; record: param change, prefill tok/s, decode tok/s, notes)

### Run 2026-12-30: qwen4-35b-unbound-v2-iq3_xxs (no spec decoding, exps on CPU)

Params (config.yaml line ~169) — differs from _test entry by:
- NO --spec-type draft-mtp / --spec-draft-n-max (no speculative decoding)
- NO --n-cpu-moe 40, NO --moe-cache-mib 512
- -ot "per_layer_token_embd=CPU" AND -ot "exps=CPU" (duplicate -ot: llama.cpp keeps
  only the LAST one, so effectively only exps=CPU is applied)
- Same: -ngl 99, -c 196608, -fa on, -ctk/-ctv q4_0, mmap/lazy, --jinja,
  --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0, same GGUF+mmproj+engram

Measured (benchmarks/bench_freetext.py, direct 8081):
- decode sustained (1,200 tok): 34.7 tok/s  (vs 23.5 for _test w/ spec decoding)
- decode short (259 tok): 34.8-36.2 tok/s   (vs 33.5-37.0)
- prefill cold 8k prompt: first token 11.98 s incl. model load; warm repeat 0.12 s
- first token warm: 0.15-0.96 s

Verdict vs _test baseline: without speculative decoding, sustained decode is
~48% faster (34.7 vs 23.5 tok/s); short generations about equal. The _test entry's
draft-mtp appears to hurt long-generation throughput (or its n-cpu-moe/moe-cache
settings do).

### Run 2026-12-30: _test params v2 (moe-cache-mib 1024, -c 131072)

Params changed vs the original _test baseline:
- --moe-cache-mib 512 -> 1024
- -c 196608 -> 131072
- (kept: --n-cpu-moe 40, -ot "per_layer_token_embd=CPU", --spec-type draft-mtp,
  --spec-draft-n-max 3, -fa on, -ctk/-ctv q4_0, mmap/lazy, same sampling)

Measured (benchmarks/bench_freetext.py, direct 8081, after clean server restart):
- decode short (269 tok): 49.7-58.4 tok/s  (was 33.5-37.0)
- decode sustained (1,200 tok): 28.6 tok/s  (was 23.5)
- prefill cold 8k prompt: first token 12.34 s incl. model load; warm repeat 0.13 s
- first token warm: 0.23-0.59 s

Verdict: both changes together give ~+50% short-decode and ~+22% sustained-decode
over the original _test baseline, and beat the plain iq3_xxs entry too (34.7 tok/s
sustained). The bigger moe cache (1024 MiB) and/or smaller context is the likely
driver; not yet isolated which.

### Run 2026-12-30: _test params v3 (moe-cache 1024, -c 64000, batch/ubatch tuned)

Full current config of "qwen4-35b-unbound-v2-iq3_xxs_test" (config.yaml line 219):

    /app/llama-server
      -m /models/Qwen4-35B-A3B-Unbound-v2-IQ3_XXS-00001-of-00002.gguf
      --mmproj /models/Qwen4-35B-A3B-Unbound-v2-mmproj-Q8_0.gguf
      --ple /models/Qwen4-35B-A3B-Unbound-v2-engram-Q8_0.gguf
      --port ${PORT}
      -ngl 99
      --n-cpu-moe 40
      --moe-cache-mib 1024
      -ot "per_layer_token_embd=CPU"
      --spec-type draft-mtp
      --spec-draft-n-max 3
      -c 64000
      --batch-size 2048
      --ubatch-size 1024
      -fa on
      -ctk q4_0
      -ctv q4_0
      --load-mode mmap
      --lazy-mode on
      --jinja
      --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0

Changes vs v2: -c 131072 -> 64000, added --batch-size 2048 --ubatch-size 1024.

Measured (benchmarks/bench_freetext.py, direct 8081):
- decode short (269 tok): 63.4 / 73.4 tok/s  (v2: 49.7-58.4; baseline: 33.5-37.0)
- decode sustained (1,200 tok): 32.5 tok/s   (v2: 28.6; baseline: 23.5)
- prefill cold 8k prompt: first token 7.83 s incl. model load; warm repeat 0.107 s
- first token warm: 0.19-0.58 s

Verdict: best run so far. Short decode +~30% over v2, sustained decode +14% over
v2 and +38% over the original baseline. The smaller context (64k) and/or the
explicit batch/ubatch sizes appear to help; still not isolated which change drove
it (v2 vs v3 differ in both).

### Run 2026-12-30: _test params v4 (spec-draft-n-max 3 -> 2)

Only change vs v3: --spec-draft-n-max 3 -> 2 (rest identical, see v3 config block).

Measured (benchmarks/bench_freetext.py, direct 8081):
- decode short (259 tok): 65.3 / 70.1 tok/s  (v3: 63.4 / 73.4 — same)
- decode sustained (1,200 tok): 37.9 tok/s   (v3: 32.5 — +17%)
- prefill cold 8k prompt: first token 7.92 s incl. model load; warm repeat 0.111 s
- first token warm: 0.14-0.67 s

Verdict: fewer draft tokens (n_max 2) helps sustained decode notably (+17% over
v3, +61% over the original baseline) with short decode unchanged. Suggests the
3rd draft slot was costing more than it gained on long generations.

### Run 2026-12-30: _test params v5 (no draft head — spec decoding removed)

Only change vs v4: --spec-type / --spec-draft-n-max lines deleted (folded into the
cmd: > block they had been broken as shell comments; now removed properly).
Rest identical to v4 (see v3 config block for the full command).

Measured (benchmarks/bench_freetext.py, direct 8081):
- decode short (269 tok): 46.6 / 49.0 tok/s  (v4: 65.3 / 70.1 — down ~30%)
- decode sustained (1,200 tok): 39.6 tok/s   (v4: 37.9 — up ~4%)
- prefill cold 8k prompt: first token 7.29 s incl. model load; warm repeat 0.109 s
- first token warm: 0.15-0.64 s

Verdict: dropping the draft head entirely trades short-generation speed for a
small sustained gain. Best sustained so far (39.6 vs 37.9 v4, 32.5 v3, 23.5
baseline) but short decode regresses badly. If short responses matter more, keep
draft-mtp n_max 2; if long generations matter, no draft head wins.

### Tool-call / structured-output benchmark (benchmarks/bench_tools.py, 2026-12-30)

New benchmark: forced tool call (get_weather schema, tool_choice required),
auto tool choice, multi-tool batch (3 calls, 199 comp tok), and a 1,200-token
free-form JSON array as a structured-text control. Temperature 0, streaming,
counts tool-call argument chunks.

v5 (no draft head):
- toolcall-forced: 34.8 / 38.3 tok/s (33B JSON)
- toolcall-auto: 39.0 / 39.3 tok/s
- toolcall-multi (3 calls): 36.2 / 37.2 tok/s (128B JSON)
- json-freeform 1,200 tok: 40.8 / 41.8 tok/s — structured text slightly FASTER
  than free-text sustained (39.6)

v4 (draft-mtp n_max 2, same benchmark):
- toolcall-forced: 23.7 tok/s; toolcall-auto: 23.1 tok/s
- toolcall-multi: 21.7 / 22.0 tok/s
- json-freeform: 21.0 / 21.4 tok/s

Verdict: the draft head badly hurts structured output — ~22 tok/s vs ~38-42
without it (-45%). Acceptance on JSON/tool-call text must be low (draft model
doesn't predict structured tokens well), so each step pays the draft-pass cost
for little gain. For agentic work (tool calls, JSON), NO draft head is the
better config; the draft head only wins on free-text short bursts.

### Run 2026-12-30: _test params v6 (-c 131072, ubatch 512, --parallel 1)

Changes vs v5: -c 64000 -> 131072, --ubatch-size 1024 -> 512, added --parallel 1.
(Draft head still off; the two # commented spec lines sit at the end of the cmd
block and are harmless there.)

Measured (bench_freetext.py + bench_tools.py, direct 8081):
- decode short (269 tok): 40.2 / 42.4 tok/s  (v5: 46.6 / 49.0 — down ~12%)
- decode sustained (1,200 tok): 36.3 tok/s   (v5: 39.6 — down ~8%)
- prefill warm 8k: 0.108 s; first token warm 0.13-0.49 s
- toolcall-forced: 30.2 / 34.5; toolcall-auto: 35.2 / 35.6; multi: 32.9 / 33.7
- json-freeform 1,200 tok: 37.7 tok/s        (v5: 40.8 / 41.8 — down ~8%)

Verdict: all three changes together cost ~8-12% vs v5 on every measure. The
smaller ubatch (512) and/or the bigger context are the likely culprits; not
isolated. v5 remains the best config so far.

### Run 2026-12-30: _test params v7 (n-cpu-moe 40 -> 35)

Only change vs v6: --n-cpu-moe 40 -> 35 (rest identical: -c 131072, ubatch 512,
batch 2048, --parallel 1, no draft head).

Measured (bench_freetext.py + bench_tools.py, direct 8081):
- decode short (269 tok): 46.3 / 49.0 tok/s  (v6: 40.2 / 42.4; v5: 46.6 / 49.0)
- decode sustained (1,200 tok): 42.3 tok/s   (v6: 36.3; v5: 39.6 — best yet)
- prefill warm 8k: 0.108 s; first token warm 0.10-0.42 s
- toolcall-forced: 35.4 / 39.5; toolcall-auto: 40.4 / 41.0; multi: 37.9 / 38.8
- json-freeform 1,200 tok: 44.1 / 44.9 tok/s (v6: 37.7; v5: 40.8 / 41.8 — best yet)

Verdict: dropping 5 CPU MoE layers (40 -> 35) is a clear win — sustained decode
+17% over v6 and +7% over v5, structured output +17% over v6 and +8% over v5.
Fewer CPU-offloaded experts means less CPU/GPU transfer per token. This is the
best config measured so far on every metric.

### Run 2026-12-30: live entry qwen4-35b-unbound-v2-iq3_xxs, --threads 6

User changed --threads to 6 on the live (non-_test) entry and asked for a
re-benchmark. Config block (from /llama-swap-config/config.yaml line 97):

    "qwen4-35b-unbound-v2-iq3_xxs":
      cmd: >
        /app/llama-server
        -m /models/Qwen4-35B-A3B-Unbound-v2-IQ3_XXS-00001-of-00002.gguf
        --mmproj /models/Qwen4-35B-A3B-Unbound-v2-mmproj-Q8_0.gguf
        --ple /models/Qwen4-35B-A3B-Unbound-v2-engram-Q8_0.gguf
        --port ${PORT}
        -ngl 99
        --n-cpu-moe 35
        --moe-cache-mib 1024
        -ot "per_layer_token_embd=CPU"
        -c 131072
        --batch-size 2048
        --ubatch-size 512
        -fa on
        -ctk q4_0
        -ctv q4_0
        --load-mode mmap
        --lazy-mode on
        --jinja
        --parallel 1
        --threads 6
        --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0

Otherwise identical to the v7 _test params (n-cpu-moe 35, -c 131072, ubatch
512, batch 2048, parallel 1, no draft head). Model was already loaded
(warmup 0.3 s), so no load-time inflation.

Measured (bench_freetext.py + bench_tools.py, direct 8081):
- decode short (269 tok): 46.2 / 49.3 tok/s  (v7 _test: 46.3 / 49.0 — same)
- decode sustained (1,200 tok): 41.9 tok/s   (v7: 42.3 — same within noise)
- prefill cold 8k prompt: first token 9.43 s incl. model load; warm 0.106 s
  (~75.6k tok/s warm prefill)
- first token warm: 0.08-0.24 s
- toolcall-forced: 35.4 / 38.9; toolcall-auto: 40.1 / 40.7; multi: 37.6 / 38.6
- json-freeform 1,200 tok: 43.8 / 44.5 tok/s (v7: 44.1 / 44.9 — same)

Verdict: --threads 6 changed nothing measurable vs the v7 _test numbers on
every metric (all within noise). The thread count is not a bottleneck at this
batch size; v7-level numbers stand as the best config.

### Run 2026-12-30: live entry, --threads 12 (was 6)

User changed --threads 6 -> 12 on the live entry (config mtime 20:40).
Everything else identical to the previous run (v7 params: n-cpu-moe 35,
-c 131072, ubatch 512, batch 2048, parallel 1, no draft head).

Measured (bench_freetext.py + bench_tools.py, direct 8081):
- decode short (269 tok): 46.2 / 49.3 tok/s  (threads 6: 46.2 / 49.3 — identical)
- decode sustained (1,200 tok): 41.9 tok/s   (threads 6: 41.9 — identical)
- prefill cold 8k prompt: first token 9.46 s (8k prefill compute, not load);
  warm repeat 0.098 s (~82k tok/s)
- first token warm: 0.10-0.23 s
- toolcall-forced: 35.1 / 39.7; toolcall-auto: 39.8 / 41.0; multi: 37.8 / 38.8
- json-freeform 1,200 tok: 43.8 / 44.8 tok/s (threads 6: 43.8 / 44.5)

Verdict: threads 12 is indistinguishable from threads 6 on every metric —
decode, prefill and structured output all land within run-to-run noise.
Thread count is not a lever for this config; the v7-level numbers stand.

### Run 2026-12-30: qwen4-35b-unbound-v2-Q4_K_M (threads 6, moe-cache 256)

First benchmark of the Q4_K_M entry (config line 69). Differences vs the
iq3_xxs live entry: bigger weights (Q4_K_M vs IQ3_XXS), --moe-cache-mib 256
(vs 1024), no --mmproj (text-only), --threads 6, rest identical (n-cpu-moe 35,
-c 131072, ubatch 512, batch 2048, parallel 1, no draft head).

Config block:

    "qwen4-35b-unbound-v2-Q4_K_M":
      cmd: >
        /app/llama-server
        -m /models/Qwen4-35B-A3B-Unbound-v2-Q4_K_M-00001-of-00002.gguf
        --ple /models/Qwen4-35B-A3B-Unbound-v2-engram-Q8_0.gguf
        --port ${PORT}
        -ngl 99
        --n-cpu-moe 35
        --moe-cache-mib 256
        -ot "per_layer_token_embd=CPU"
        -c 131072
        --batch-size 2048
        --ubatch-size 512
        -fa on
        -ctk q4_0
        -ctv q4_0
        --load-mode mmap
        --lazy-mode on
        --jinja
        --threads 6
        --parallel 1
        --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0

Measured (bench_freetext.py + bench_tools.py, direct 8081):
- decode short (259 tok): 18.3 / 20.5 tok/s  (iq3_xxs: 46.2 / 49.3 — ~57% slower)
- decode sustained (1,200 tok): 20.5 tok/s   (iq3_xxs: 41.9 — ~51% slower)
- prefill cold 8k prompt: first token 17.0 s (iq3_xxs: 9.4 s); warm 0.168 s
  (~47.7k tok/s warm prefill; iq3_xxs: 0.098 s / ~82k)
- first token warm: 0.13-0.29 s
- toolcall-forced: 16.6 / 21.2; toolcall-auto: 21.4 / 21.6; multi: 18.9 / 20.6
- json-freeform 1,200 tok: 21.2 / 22.4 tok/s (iq3_xxs: 43.8 / 44.5)

Verdict: Q4_K_M is ~2x slower than iq3_xxs on every metric — decode, prefill
and structured output alike. The larger weights double the bytes moved per
token through the same memory bandwidth (35 MoE layers still CPU-offloaded),
and the smaller moe-cache (256 vs 1024 MiB) may add pressure. Quality gain is
whatever Q4 buys over IQ3_XXS; speed cost is roughly half throughput.

### Run 2026-12-30: qwen3.5-9b-Q4_K_M-heretic (new model, 9B vs 35B)

First benchmark of the qwen3.5-9b-Q4_K_M-heretic entry (loaded directly via
llama-swap on 8081). This is a ~4x smaller model than the 35B entries, so
expect faster decoding and lower latency at the cost of capability.

Benchmark (bench_freetext.py + bench_tools.py, direct 8081, temp 0):

short-cold runs:
- prompt: 24 tokens, comp: 300
- first_tok cold: 0.172 s -> ~140 tok/s prefill
- first_tok warm: 0.065 s -> ~370 tok/s prefill
- decode sustained (1,200 tok): 60.3 tok/s (both runs identical)

long8k run:
- prompt: 8,016 tokens, comp: 16
- first_tok cold: 2.726 s (prefill compute dominates, not load)
- first_tok warm: 0.058 s
- decode: 61.1 tok/s (both runs identical)

decode-heavy run:
- prompt: 21 tokens, comp: 1,200
- first_tok: 0.107 s
- decode: 60.0 tok/s (1180 chunks streamed)

tool-call / structured runs:
- toolcall-forced: 60.5 tok/s decode (33B JSON), both runs identical
- toolcall-auto: 60.6 tok/s decode, both runs identical
- toolcall-multi (3 calls): 60.1 tok/s decode (128B JSON)
- json-freeform 1,200 tok: 60.0 tok/s

Verdict: qwen3.5-9b-Q4_K_M-heretic is ~2x faster decode than the 35B iq3_xxs
entry (60 vs 42 tok/s). The 9B size means far less compute per token and
lighter memory pressure, so sustained throughput wins. First-token latency is
low (warm ~0.06 s), making it ideal for latency-sensitive, lower-complexity
tasks. For anything requiring long-context reasoning or tool orchestration,
the 35B entries still outperform in capability despite the speed gap.

## 2026-12-30 — qwen4-35b-unbound-v2-Q4_K_M benchmark

Config block (config.yaml lines 69-90):
  cmd: /app/llama-server -m Qwen4-35B-A3B-Unbound-v2-Q4_K_M-00001-of-00002.gguf
       --ple engram-Q8_0 --port ${PORT} -ngl 99 --n-cpu-moe 37 --moe-cache-mib 1280
       -ot per_layer_token_embd=CPU -c 131072 --batch-size 2048 --ubatch-size 512
       -fa on -ctk q4_0 -ctv q4_0 --load-mode mmap --lazy-mode on --jinja
       --threads 6 --parallel 1 --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0

Free-text bench (bench_freetext.py):
- short-cold run1: first_tok 1.628s, decode 26.4 tok/s
- short-cold run2 (warm): first_tok 0.234s, decode 33.5 tok/s
- long8k cold: first_tok 17.193s -> 467 tok/s prefill (cold compute, not load)
- long8k warm repeat: 50,383 tok/s (cache hit, not real prefill)
- decode-heavy 1,200 tok: 25.9 tok/s sustained

Tools bench (bench_tools.py):
- toolcall-forced warm: 26.3 tok/s decode (33B JSON)
- toolcall-auto: 27.0-27.4 tok/s decode
- toolcall-multi (3 calls): 26.3 tok/s decode (128B JSON)
- json-freeform 1,200 tok: 30.1-33.1 tok/s

Verdict: Q4_K_M 35B runs ~26-33 tok/s decode sustained, ~467 tok/s cold 8k
prefill. Slower than the 9B heretic entry (~60 tok/s) as expected for the
larger model, but comparable to the iq3_xxs 35B baseline (~23.5 tok/s
sustained) with a modest speed edge. Structured output stays healthy (~26-33
tok/s), no draft-head penalty observed.

## 2026-12-30 — qwen4-35b-unbound-v2-Q4_K_M benchmark (rerun)

Same config as previous run. Warm-up request fired before benching.

Free-text bench:
- short-cold run1: first_tok 1.033s, decode 27.8 tok/s
- short-cold run2 (warm): first_tok 0.194s, decode 34.6 tok/s
- long8k cold: first_tok 16.806s -> 478 tok/s prefill
- long8k warm repeat: 52,232 tok/s (cache hit)
- decode-heavy 1,200 tok: 26.3 tok/s sustained

Tools bench:
- toolcall-forced warm: 27.2 tok/s decode (33B JSON)
- toolcall-auto: 27.6-28.0 tok/s decode
- toolcall-multi (3 calls): 27.1 tok/s decode (128B JSON)
- json-freeform 1,200 tok: 30.4-33.8 tok/s

Verdict: rerun matches the first run within noise (~1-2 tok/s). Sustained
decode ~26 tok/s, short warm ~34 tok/s, cold 8k prefill ~478 tok/s.
Structured output 27-34 tok/s, no draft-head penalty.

## 2026-12-30 — qwen4-35b-unbound-v2-iq3_xxs benchmark (current model)

Config block (config.yaml lines 98-120, mtime 2026-12-30 22:15:26):
  cmd: /app/llama-server -m Qwen4-35B-A3B-Unbound-v2-IQ3_XXS-00001-of-00002.gguf
       --mmproj mmproj-Q8_0 --ple engram-Q8_0 --port ${PORT} -ngl 99
       --n-cpu-moe 38 --moe-cache-mib 2048 -ot per_layer_token_embd=CPU
       -c 131072 --batch-size 2048 --ubatch-size 512 -fa on -ctk q4_0 -ctv q4_0
       --load-mode mmap --lazy-mode on --jinja --parallel 1 --threads 12
       --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0

Free-text bench:
- short-cold run1: first_tok 0.376s, decode 58.4 tok/s
- short-cold run2 (warm): first_tok 0.124s, decode 60.7 tok/s
- long8k cold: first_tok 9.084s -> 884 tok/s prefill
- long8k warm repeat: 83,560 tok/s (cache hit)
- decode-heavy 1,200 tok: 49.6 tok/s sustained

Tools bench:
- toolcall-forced warm: 46.9 tok/s decode (33B JSON)
- toolcall-auto: 47.8-48.0 tok/s decode
- toolcall-multi (3 calls): 45.9 tok/s decode (128B JSON)
- json-freeform 1,200 tok: 51.9-53.1 tok/s

Verdict: big jump vs the old iq3_xxs baseline (~23.5 tok/s sustained) —
now ~50 tok/s sustained, ~60 tok/s short warm, 884 tok/s cold 8k prefill.
Config changed today (n-cpu-moe 38, moe-cache-mib 2048, threads 12, mmproj
added). Structured output healthy at 46-53 tok/s, no draft-head penalty.

## 2027-01-01 — qwen4-35b-unbound-v2-iq3_xxs benchmark (current model)

Config block (config.yaml lines 98-118, mtime 2027-01-01 17:42:17):
  cmd: /app/llama-server -m Qwen4-35B-A3B-Unbound-v2-IQ3_XXS-00001-of-00002.gguf
       --mmproj mmproj-Q8_0 --ple engram-Q8_0 --port ${PORT} -ngl 99
       -fa on -ctk q8_0 -ctv q8_0 -c 131072 --n-cpu-moe 50
       --load-mode mmap --lazy-mode on --jinja --parallel 1 --threads 12
       --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0 --fit on --fit-target 512

Diff vs the 2026-12-30 block: n-cpu-moe 38 -> 50; dropped --moe-cache-mib 2048,
-ot per_layer_token_embd=CPU, --batch-size 2048, --ubatch-size 512; KV q4_0 ->
q8_0; added --fit on --fit-target 512.

Free-text bench:
- short-cold run1: first_tok 0.894s, decode 29.5 tok/s
- short-cold run2 (warm): first_tok 0.232s, decode 32.0 tok/s
- long8k cold: first_tok 12.074s -> 665 tok/s prefill
- long8k warm repeat: first_tok 0.147s -> 54,555 tok/s (cache hit)
- decode-heavy 1,200 tok: 29.9 tok/s sustained

Tools bench:
- toolcall-forced warm: 29.3 tok/s decode (33B JSON); cold run 25.2
- toolcall-auto: 31.9 / 30.6 tok/s decode
- toolcall-multi (3 calls): 28.1 tok/s warm, 16.0 cold (128B JSON)
- json-freeform 1,200 tok: 24.0 / 25.2 tok/s

Verdict: every metric is down ~40-50% vs the 2026-12-30 run — sustained decode
49.6 -> 29.9 tok/s, short warm 60.7 -> 32.0, cold 8k prefill 884 -> 665 tok/s,
structured output 46-53 -> 24-32 tok/s. The regression tracks the config diff:
n-cpu-moe 50 puts 12 more MoE layers on the CPU side than the 38 that produced
the 50 tok/s run, and losing --moe-cache-mib 2048 plus the q4_0 KV removes the
two caches that were absorbing that offload. --fit on --fit-target 512 is the
other new variable and has not been isolated. No draft-head penalty visible;
the structured-output drop is proportional to the free-text drop, so it is a
throughput regression, not a tool-call path regression.


## 2027-01-01 (evening) — qwen4-35b-unbound-v2-iq3_xxs benchmark (current model)

Config block (config.yaml lines 98-119, mtime 2027-01-01 18:10:33):
  cmd: /app/llama-server -m Qwen4-35B-A3B-Unbound-v2-IQ3_XXS-00001-of-00002.gguf
       --mmproj mmproj-Q8_0 --ple engram-Q8_0 --port ${PORT} -ngl 99
       -fa on -ctk q8_0 -ctv q8_0 -c 131072 --n-cpu-moe 38
       --moe-cache-mib 1024 --load-mode mmap --lazy-mode on --jinja
       --parallel 1 --threads 12 --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0
       --fit on --fit-target 512

Diff vs the 2027-01-01 afternoon block: n-cpu-moe 50 -> 38; --moe-cache-mib
re-added at 1024 (was dropped entirely; the 2026-12-30 run had 2048). KV stays
q8_0; --fit on --fit-target 512 unchanged.

Free-text bench:
- short-cold run1: first_tok 0.633s, decode 42.5 tok/s
- short-cold run2 (warm): first_tok 0.222s, decode 44.5 tok/s
- long8k cold: first_tok 10.798s -> 743 tok/s prefill
- long8k warm repeat: first_tok 0.131s -> 61,075 tok/s (cache hit)
- decode-heavy 1,200 tok: 37.8 tok/s sustained

Tools bench:
- toolcall-forced warm: 32.0 tok/s decode (33B JSON); cold run 28.9
- toolcall-auto: 35.8 / 36.3 tok/s decode
- toolcall-multi (3 calls): 33.6 tok/s warm, 30.6 cold (128B JSON)
- json-freeform 1,200 tok: 38.8 / 41.0 tok/s

Verdict: partial recovery vs the afternoon run (sustained decode 29.9 -> 37.8
tok/s, short warm 32.0 -> 44.5, cold 8k prefill 665 -> 743 tok/s, structured
output 24-32 -> 32-41 tok/s) but still well below the 2026-12-30 peak (49.6
sustained, 60.7 short, 884 prefill). The n-cpu-moe 50 -> 38 revert plus the
1 GiB MoE cache recovered about half the gap; the remaining deficit vs the
12-30 run is consistent with the q4_0 -> q8_0 KV switch (more memory traffic
per token) and/or the --fit flag, neither isolated yet. No draft-head penalty;
structured output tracks free-text proportionally.


## 2027-01-01 (night) — qwen4-35b-unbound-v2-Q3_K_M benchmark (current model)

Config block (config.yaml lines 127-147):
  cmd: /app/llama-server -m /models/Qwen4-35B-A3B-Unbound-v2-Q3_K_M-00001-of-00002.gguf
       --ple /models/Qwen4-35B-A3B-Unbound-v2-engram-Q8_0.gguf --port ${PORT}
       -ngl 99 -fa on -ctk q8_0 -ctv q8_0 -c 131072 --n-cpu-moe 37
       --moe-cache-mib 1224 --load-mode mmap --lazy-mode on --jinja
       --parallel 1 --threads 12 --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0
       --fit on --fit-target 512

Free-text bench:
- short-cold run1: first_tok 0.432s, decode 42.7 tok/s
- short-cold run2 (warm): first_tok 0.149s, decode 45.9 tok/s
- long8k cold: first_tok 10.602s -> 757 tok/s prefill
- long8k warm repeat: first_tok 0.116s -> 69,409 tok/s (cache hit)
- decode-heavy 1,200 tok: 38.7 tok/s sustained

Tools bench:
- toolcall-forced: 29.8 cold / 34.5 warm tok/s decode (33B JSON)
- toolcall-auto: 35.1 / 35.6 tok/s decode
- toolcall-multi (3 calls): 33.6 cold / 34.6 warm tok/s (128B JSON)
- json-freeform 1,200 tok: 38.6 / 39.6 tok/s

Verdict: Q3_K_M tracks the iq3_xxs evening run closely (sustained 38.7 vs
37.8, short warm 45.9 vs 44.5, cold 8k prefill 757 vs 743 tok/s, structured
output 30-40 tok/s) despite n-cpu-moe 37 and a 1224 MiB MoE cache — the extra
quant precision costs nothing measurable here. Both remain below the
2026-12-30 iq3_xxs peak (49.6 sustained, 60.7 short, 884 prefill).

## 2027-01-01 (night) — qwen4-35b-GSQ-RCO-Q3_K_M benchmark (current model)

Config block (config.yaml lines 183-203, file mtime 2027-01-01 18:45:42.693527624 -0600):
  cmd: /app/llama-server -m /models/Qwen4-35B-A3B-GSQ-RCO-Q3_K-00001-of-00002.gguf
       --ple /models/Qwen4-35B-A3B-GSQ-RCO-ngram-Q8_0.gguf --port ${PORT}
       -ngl 99 -fa on -ctk q8_0 -ctv q8_0 -c 131072 --n-cpu-moe 37
       --moe-cache-mib 1224 --load-mode mmap --lazy-mode on --jinja
       --parallel 1 --threads 12 --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0
       --fit on --fit-target 512

Diff vs the previous run (unbound-v2-Q3_K_M): different model (GSQ-RCO vs
Unbound-v2), same server params — n-cpu-moe 37, moe-cache-mib 1224, KV q8_0,
--fit on --fit-target 512, threads 12. No mmproj (text-only entry).

Free-text bench:
- short-cold run1: first_tok 0.590s, decode 46.9 tok/s
- short-cold run2 (warm): first_tok 0.148s, decode 48.8 tok/s
- long8k cold: first_tok 10.061s -> 798 tok/s prefill
- long8k warm repeat: first_tok 0.113s -> 70,761 tok/s (cache hit)
- decode-heavy 1,200 tok: 44.5 tok/s sustained

Tools bench:
- toolcall-forced: 44.4 cold / 49.2 warm tok/s decode (33B JSON)
- toolcall-auto: 50.5 / 51.0 tok/s decode
- toolcall-multi (3 calls): 38.6 cold / 39.4 warm tok/s (128B JSON)
- json-freeform 1,200 tok: 44.5 / 44.8 tok/s

Verdict: GSQ-RCO Q3_K_M is the fastest qwen4-35b variant bench-marked to date.
Sustained decode 44.5 tok/s vs 38.7 for unbound-v2-Q3_K_M (+15%) and 37.8 for
iq3_xxs evening; short warm 48.8 vs 45.9; cold 8k prefill 798 vs 757 tok/s.
Structured output improved most: toolcall-auto 50.5-51.0 tok/s (vs 35.1-35.6),
forced toolcall 44.4-49.2 (vs 29.8-34.5), json-freeform 44.5-44.8 (vs 38.6-
39.6). No draft-head penalty; tool JSON sizes identical (33B/128B). Still
below the 2026-12-30 iq3_xxs peak (49.6 sustained, 60.7 short, 884 prefill)
on sustained/short metrics, but close on prefill.

## 2027-01-01 — qwen4-35b-unbound-v2-Q4_K_M (ANOMALOUS RUN)

Config block (config.yaml mtime 2027-01-01 19:38:51 -0600):

    "qwen4-35b-unbound-v2-Q4_K_M":
      cmd: >
        /app/llama-server
        -m /models/Qwen4-35B-A3B-Unbound-v2-Q4_K_M-00001-of-00002.gguf
        --ple /models/Qwen4-35B-A3B-Unbound-v2-engram-Q8_0.gguf
        --port ${PORT}
        -ngl 99
        -fa on
        -ctk q8_0
        -ctv q8_0
        -c 131072
        --n-cpu-moe 39
        --moe-cache-mib 1224
        --load-mode mmap
        --lazy-mode on
        --jinja
        --parallel 1
        --threads 12
        --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0
        --fit on
        --fit-target 512

Raw results (bench_freetext.py + bench_tools.py, temp 0, direct 8081):

| metric | run1 | run2 |
|---|---|---|
| short-cold first_tok | 30.487 s | 0.786 s |
| short-cold decode | 4.5 tok/s | 4.9 tok/s |
| 8k prefill (warm) | 8,558 tok/s | 11,930 tok/s |
| sustained 1,200-tok decode | 4.5 tok/s | — |
| toolcall-forced decode | 3.2 / 3.4 tok/s | |
| toolcall-auto decode | 3.6 / 3.8 tok/s | |
| toolcall-multi decode | 3.6 / 3.6 tok/s | |
| json-freeform 1,200 tok decode | 4.4 / 4.4 tok/s | |

Verdict: NOT comparable to earlier runs. Sustained decode ~4.4-4.9 tok/s and
warm prefill 8.5-12k tok/s are ~5x below the iq3_xxs baseline (~23.5 tok/s
decode, ~21k prefill) — far beyond what Q4_K_M quantization alone explains.
Cold first token 30.5 s also abnormal. Likely environmental: llama-swap
container was recreated around this time (sshd gone, ssh refused), GPU
visibility unverified (no nvidia-smi access). Note the config carries
--n-cpu-moe 39 (39 MoE layers on CPU) plus --fit on; that could also explain
the decode collapse if GPU offload is not actually taking effect. Re-bench
after confirming GPU state before trusting any of these numbers.

## 2027-01-01 — qwen4-35b-Unsloth-UD-Q3_K_M (new entry, config mtime 2027-01-01 21:41)

New model entry (model file Qwen4-35B-A3B-Unsloth-UD-Q3_K_XL-00001-of-00002.gguf
+ engram --ple). Config block:

    cmd: >
      /app/llama-server
      -m /models/Qwen4-35B-A3B-Unsloth-UD-Q3_K_XL-00001-of-00002.gguf
      --ple /models/Qwen4-35B-A3B-Unsloth-engram-Q8_0.gguf_file
      --port ${PORT}
      -ngl 99
      -fa on
      -ctk q8_0
      -ctv q8_0
      -c 131072
      --n-cpu-moe 37
      --moe-cache-mib 1024
      --load-mode mmap
      --lazy-mode on
      --jinja
      --parallel 1
      --threads 12
      --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0
      --fit on
      --fit-target 512

Raw results (bench_freetext.py + bench_tools.py, temp 0, direct 8081, warmed up):

| metric | run1 | run2 |
|---|---|---|
| short-cold first_tok | 1.100 s | 0.275 s |
| short-cold decode | 32.3 tok/s | 35.6 tok/s |
| 8k prefill cold | 597 tok/s (13.46 s TTFT) | — |
| 8k prefill warm (prompt cache) | 48,583 tok/s (0.165 s TTFT) | |
| sustained 1,200-tok decode | 32.5 tok/s | — |
| toolcall-forced decode | 24.4 / 30.6 tok/s | |
| toolcall-auto decode | 31.3 / 31.2 tok/s | |
| toolcall-multi decode | 30.0 / 31.3 tok/s | |
| json-freeform 1,200 tok decode | 34.2 / 34.9 tok/s | |

Verdict: healthy GPU run (unlike the 2026-12-30 environmental-collapse note
above). Sustained decode ~32.5 tok/s vs ~23.5 for the iq3_xxs baseline —
~38% faster; structured/tool-call output 30–35 tok/s (no draft head, so no
structured-output penalty). Warm 8k prefill TTFT 0.165 s is prompt-cache
territory; cold 8k prefill is ~600 tok/s effective on first load.
