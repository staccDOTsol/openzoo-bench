# openzoo-bench — open, reproducible LLM benchmarks with a $/task column

Five-arm study run 2026-08-21 against real benchmark datasets (GPQA Diamond full 198,
MMLU-Pro official 5-shot CoT, AIME 2024 all 30, LiveCodeBench test6 full suites,
SWE-bench Verified oracle setting). Every result row carries score, n, $/task, and
wall time. Grading is open: seeded option shuffling, letter/boxed extraction, and
LiveCodeBench solutions are executed against the dataset's own test cases.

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
