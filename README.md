# openzoo-bench — open, reproducible LLM benchmarks with a $/task column

Five-arm study run 2026-08-21 against real benchmark datasets (GPQA Diamond full 198,
MMLU-Pro official 5-shot CoT, AIME 2024 all 30, LiveCodeBench test6 full suites,
SWE-bench Verified oracle setting). Every result row carries score, n, $/task, and
wall time. Grading is open: seeded option shuffling, letter/boxed extraction, and
LiveCodeBench solutions are executed against the dataset's own test cases.

## What this is, four ways

**ELI5.** Robots can answer questions. We gave five of them the same 1,500 exam
questions and wrote down two things for each answer: was it right, and what did it
cost. Then we gave them a giant pile of notes and asked again, to see if having
notes helped or just got in the way. Sometimes the notes helped a lot. Sometimes
they made things worse. We wrote down both.

**ELI18.** An open benchmark harness with a `$/task` column. Real datasets (GPQA
Diamond all 198, MMLU-Pro official 5-shot CoT, AIME 2024, LiveCodeBench test6 with
executed tests, SWE-bench Verified), open grading, per-question receipts. Five arms
vary one thing: whether the model has retrieval memory attached, and how much.
Result you can act on: attaching *irrelevant* memory costs 2–17 accuracy points and
41x the money; binding *relevant* material and recalling slices took SWE-bench
plausible-patch from 25% to 62.5% at ~6x lower cost. Reproduce it against any
OpenAI-compatible endpoint.

**ELI-Vitalik.** The measurement claim is the point, not the scores. Vendor evals
are unfalsifiable — CursorBench publishes no instance count, no test set, no
harness, so its numbers cannot be independently reproduced even in principle. This
repo inverts that: public datasets, open grader, per-question artifacts (answers,
token counts, latency, gateway-reported counterfactual cost), and SWE-bench patches
in official docker-harness format so a third party can rerun the strictest metric
themselves. The interference finding is the falsifiable part — we publish the case
where our own product makes results *worse*, with the number attached. Payment rides
x402 (HTTP 402, on-chain settlement, no account), which is what makes a 1,500-task
study cost under $10 and reproducible by anyone with a wallet rather than an
enterprise contract.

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
   interference tax (−2..−17 pts) and the counterfactual (gateway-reported ~40x)
4. bound-relevant — exemplars/oracle files bound once, recalled per call.
   Headline: SWE-bench plausible-rate 25% -> 62.5% at ~6x lower $/task, because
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
