> **Support independent research (one-time or monthly):** [Sponsor on GitHub Sponsors](https://github.com/sponsors/staccDOTsol)

<a href="https://fullstacc.fun"><img src="https://fullstacc.fun/hero.svg" alt="FullStacc Radio — Night Shift 24/7. Listen live." width="100%"></a>

▶ **[Listen live — FullStacc Radio 24/7](https://fullstacc.fun)** · [Embed the player](https://fullstacc.fun/embed) · [Stream URL](https://fullstacc.fun/stream)

---

# openzoo-bench — open, reproducible LLM benchmarks with a $/task column

Five-arm study run 2026-08-21 against real benchmark datasets (GPQA Diamond full 198,
MMLU-Pro official 5-shot CoT, AIME 2024 all 30, LiveCodeBench test6 full suites,
SWE-bench Verified oracle setting). Every result row carries score, n, $/task, and
wall time. Grading is open: seeded option shuffling, letter/boxed extraction, and
LiveCodeBench solutions are executed against the dataset's own test cases.

## What this is, four ways

**ELI5.** Robots can answer questions. We asked two of them about 1,550 exam
questions in all and wrote down two things for each answer: was it right, and what did it
cost. Then we gave them a giant pile of notes and asked again, to see if having
notes helped or just got in the way. Sometimes the notes helped a lot. Sometimes
they made things worse. We wrote down both.

**ELI18.** An open benchmark harness with a `$/task` column. Real datasets (GPQA
Diamond all 198, MMLU-Pro official 5-shot CoT, AIME 2024, LiveCodeBench test6 with
executed tests, SWE-bench Verified), open grading, per-question receipts. Five arms
vary one thing: whether the model has retrieval memory attached, and how much.
Result you can act on: attaching *irrelevant* memory lowered 6 of 8 exam scores (4
exams, 2 models) by 2.0 to 16.7 points, left 2 unchanged and raised none, at 36x the
cost ($42.87 against $1.18; 29x to 41x by exam); binding *relevant* material and
recalling slices took SWE-bench
plausible-patch from 25% to 62.5% at 1.85x lower cost (auto) and from 37.5% to 62.5%
at 5.6x lower cost (grok-4.6). Reproduce it against any
OpenAI-compatible endpoint.

**ELI-Vitalik.** The measurement claim is the point, not the scores. Vendor evals
are unfalsifiable — CursorBench publishes no instance count, no test set, no
harness, so its numbers cannot be independently reproduced even in principle. This
repo inverts that: public datasets, open grader, per-question artifacts (answers,
token counts, latency, gateway-reported counterfactual cost), and SWE-bench patches
in official docker-harness format so a third party can rerun the strictest metric
themselves. The interference finding is the falsifiable part — we publish the case
where our own product makes results *worse*, with the number attached. Payment rides
x402 (HTTP 402, on-chain settlement, no account), which is what makes the study
reproducible by anyone with a wallet rather than an enterprise contract: 1,261 tasks
cost $7.48, and the 292 with irrelevant memory attached cost $42.92 more.

**ELI-Moose.** leCore/HRR under real load, measured end to end. Corpus 2.43M tokens,
recall slice ~48-52k, so ~2% surfaced per call. Two regimes, both now quantified:
below break-even the default `scaleTopK` breadth *overshoots* — bound few-shot
exemplars produced a 5-6k-token payload against a 3k inline block, so the body grew
and price followed tokens exactly as the law says (billed == direct, 1.0x, never
above OpenRouter). Sending `X-HRR-Top-K: 5` cut it to 1,577 median input tokens at
84% — parity with resend, and the right-sizing knob is one header. Above break-even
it is not close: 2.43M bound versus a 500k window means direct is chunk-and-reduce,
and the gateway's own `savesVsDirect` reported ~40x on identical questions. The
retrieval-breadth ceiling from the earlier work shows up here as the whole story:
what you retrieve matters more than what you store.

## Arms
1. clean — no memory attached (v1 harness; kept for the audit trail)
2. official-protocol — the citable arm (full sets / official templates)
3. archive-attached — 2.4M tokens of IRRELEVANT memory on every call: measures the
   interference tax (6 of 8 exam scores fell by 2.0 to 16.7 pts, 2 did not move;
   242 of 284 answers right against 255 without it) and the counterfactual
   (gateway-reported ~40x)
4. bound-relevant — exemplars/oracle files bound once, recalled per call.
   Headline: SWE-bench plausible-rate 25% -> 62.5% at 1.85x lower $/task (auto) and
   37.5% -> 62.5% at 5.6x lower $/task (grok-4.6), because
   binding FULL files beats truncating them inline.
5. bound + X-HRR-Top-K:5 — right-sized recall for few-shot substitution

## Reproduce
    pip install -r requirements.txt
    python3 setup_official_benchmarks.py     # pulls datasets (GPQA CSV, MMLU-Pro parquet, ...)
    cp .env.example .env                     # any OpenAI-compatible endpoint works
    python3 official_benchmark_runner.py
    python3 compare_report.py                # -> REPORT.md

The runs here used the openzoo gateway (https://x402-tokens.fly.dev/v1 — pay-per-call
x402, or a subscription key). Any OpenAI-compatible endpoint that returns usage.cost
reproduces the $/task column; others still reproduce the scores.

Note on grok-4.6: xAI has published no classic academics (GPQA/AIME/MMLU-Pro/LCB) for
it — the official-protocol numbers in REPORT.md may be the first public measurements.
Anchors cited in published_refs.json are Grok 4 (Jul 2025), the last official generation
with academic scores.

Raw per-question details (answers, latency, tokens, gateway-reported direct cost) are in
benchmark_results_*.json / memory_arm2_results.json / arm5_results.json. SWE-bench patch
predictions are in swebench_predictions_*.jsonl (official format, docker-harness ready).

## SWE-bench docker harness (the strict metric)

The strict harness now runs on GitHub Actions (`.github/workflows/swebench-eval.yml`,
`ubuntu-latest` = x86_64 + real Docker; Apple Silicon cannot run the amd64-only
eval images, and neither could two RunPod CPU pod attempts — both arm64). Use
`SWE-bench/SWE-bench_Verified` (the new org, has the `image` column);
`princeton-nlp/SWE-bench_Verified` crashes swebench 5.x with `KeyError: 'image'`.

**Strict results** (run [32526416508](https://github.com/staccDOTsol/openzoo-bench/actions/runs/32526416508),
8 oracle instances per arm, official `run_evaluation`):

| arm | resolved | empty patch | apply-failed | plausible (patch-shape) |
|---|---|---|---|---|
| openzoo/auto | **2/8** | 4 | 2 | 25% |
| x-ai/grok-4.6 | **2/8** | 4 | 0 | 37.5% |
| auto + bound memory | **2/8** | 0 | 5 | 62.5% |
| grok-4.6 + bound memory | **1/8** | 2 | 4 | 62.5% |
| auto + corpus repair (arm 6) | **4/8** | 0 | 2 | 87.5% |
| grok-4.6 + corpus repair (arm 6) | **3/8** | 0 | 4 | 100% |

**Arm 6 — the feedback loop** (`memory_arm3_corpus.py`, run
[32529416079](https://github.com/staccDOTsol/openzoo-bench/actions/runs/32529416079)):
bind per instance, out-of-band via the gateway's `X-HRR-Corpus` header (recall
appends a trailing system message — never edits the message list): the full
files at base_commit + every prior arm's patch + that patch's strict-harness
verdict and apply log; prompt carries exact ±40-line excerpts around every
previously-touched region. auto resolved 4/8 — double the best single-shot
arm — including django-13810, which no prior arm resolved; total generation
cost $0.07 (auto) / $0.44 (grok). Memory that includes *what failed and why*
beats memory that only includes the code.

Two honest findings:

1. **The plausible-patch metric flattered the bound arms.** Bound memory made
   auto always *attempt* a patch (0 empty vs 4 empty on vanilla) and grok-4.6 more
   often (2 empty vs 4), but the patches were written against recalled slices rather than exact file bytes,
   so hunks mis-anchor and `git apply` rejects them. Strict resolution:
   bound ≈ vanilla, not the 2.5x (auto) or 1.7x (grok-4.6) the shape-check suggested.
2. **Coverage is complementary, not redundant.** Vanilla arms resolved
   {sphinx-9591, sympy-17139}; bound arms resolved {django-11728,
   scikit-learn-14894} — zero overlap. Union across arms: 4/8. Memory changes
   *which* problems get solved, not (yet) how many.

Harness bug worth knowing: `git apply` requires a trailing newline. The
extractor's `strip()` removed it and every patch in the first CI run failed
with `patch unexpectedly ends in middle of line` — fixed in both runners.

## Agent loops: correctness beat savings, on purpose

Running `codex-security` naked against the gateway surfaced three bugs, all
fixed in x402-tokens: `/v1/responses` 404'd (Responses clients silently fall
back to api.openai.com and report `401 invalid_api_key`), and BOTH leCore
`attach` and the dedup layer edited tool conversations — a stateful tool API
correlates `function_call_output` to `function_call` by server-side id, so any
edit 400s with `No tool call found for function call output with call_id …`.

The fix is a guard: when a conversation carries tool calls, forward it intact.
That makes agent loops work and turns memory OFF for them —
`codex_security_naked_scan.log` shows 935,510 input tokens by its last
line, 0 cached, and ends without saving the scan. Honest
statement of the tradeoff: for stateful-tool agents this gateway is currently a
correctness win and a savings no-op. Out-of-band binding (bind the repo once,
reference it by id, never mutate the live message list) is the shape that would
recover the savings; it is not built.
