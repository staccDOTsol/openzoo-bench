# openzoo bench report

“published” = nearest official anchor; xAI published NO classic academics for grok-4.6,
so the official-protocol grok-4.6 columns here may be the first public measurements.

| benchmark | model | arm | score | n | $/task | wall(s) | med task(s) | published anchor |
|---|---|---|---|---|---|---|---|---|
| AIME 2024 | auto | clean (v1 harness) | 96.7% | 30 | $0.005268 | 580 | — | 91.7% (Grok 4 (AIME'25, official)) |
| AIME 2024 | auto | archive-attached | 90.0% | 30 | $0.156556 | 622 | — | 91.7% (Grok 4 (AIME'25, official)) |
| AIME 2024 | auto | official-protocol | 93.3% | 30 | $0.006208 | 482 | 15.9 | 91.7% (Grok 4 (AIME'25, official)) |
| AIME 2024 | x-ai/grok-4.6 | clean (v1 harness) | 90.0% | 30 | $0.005363 | 456 | — | 91.7% (Grok 4 (AIME'25, official)) |
| AIME 2024 | x-ai/grok-4.6 | archive-attached | 90.0% | 30 | $0.156570 | 635 | — | 91.7% (Grok 4 (AIME'25, official)) |
| AIME 2024 | x-ai/grok-4.6 | official-protocol | 96.7% | 30 | $0.006247 | 479 | 13.7 | 91.7% (Grok 4 (AIME'25, official)) |
| GPQA Diamond | auto | clean (v1 harness) | 92.0% | 50 | $0.003745 | 260 | — | 88.0% (Grok 4 (Jul 2025, official)) |
| GPQA Diamond | auto | archive-attached | 88.0% | 50 | $0.152665 | 503 | — | 88.0% (Grok 4 (Jul 2025, official)) |
| GPQA Diamond | auto | official-protocol | 88.4% | 198 | $0.003871 | 1271 | 5.6 | 88.0% (Grok 4 (Jul 2025, official)) |
| GPQA Diamond | x-ai/grok-4.6 | clean (v1 harness) | 90.0% | 50 | $0.003731 | 262 | — | 88.0% (Grok 4 (Jul 2025, official)) |
| GPQA Diamond | x-ai/grok-4.6 | archive-attached | 84.0% | 50 | $0.152665 | 505 | — | 88.0% (Grok 4 (Jul 2025, official)) |
| GPQA Diamond | x-ai/grok-4.6 | official-protocol | 88.4% | 198 | $0.003871 | 1274 | 5.5 | 88.0% (Grok 4 (Jul 2025, official)) |
| LiveCodeBench (stdin, test6) | auto | clean (v1 harness) | 91.7% | 12 | $0.004689 | 155 | — | 79.4% (Grok 4 (Jul 2025, official)) |
| LiveCodeBench (stdin, test6) | auto | archive-attached | 75.0% | 12 | $0.139160 | 204 | — | 79.4% (Grok 4 (Jul 2025, official)) |
| LiveCodeBench (stdin, test6) | x-ai/grok-4.6 | clean (v1 harness) | 91.7% | 12 | $0.004743 | 149 | — | 79.4% (Grok 4 (Jul 2025, official)) |
| LiveCodeBench (stdin, test6) | x-ai/grok-4.6 | archive-attached | 91.7% | 12 | $0.139161 | 211 | — | 79.4% (Grok 4 (Jul 2025, official)) |
| LiveCodeBench (test6, full suites) | auto | official-protocol | 75.0% | 24 | $0.006460 | 427 | 12.8 | 79.4% (Grok 4 (Jul 2025, official)) |
| LiveCodeBench (test6, full suites) | x-ai/grok-4.6 | official-protocol | 70.8% | 24 | $0.006456 | 435 | 14.9 | 79.4% (Grok 4 (Jul 2025, official)) |
| MMLU-Pro | auto | clean (v1 harness) | 86.0% | 50 | $0.003728 | 208 | — | 87.0% (Grok 4 (Jul 2025, official)) |
| MMLU-Pro | auto | archive-attached | 80.0% | 50 | $0.148687 | 418 | — | 87.0% (Grok 4 (Jul 2025, official)) |
| MMLU-Pro | auto | official-protocol | 84.0% | 100 | $0.004565 | 600 | 5.1 | 87.0% (Grok 4 (Jul 2025, official)) |
| MMLU-Pro | x-ai/grok-4.6 | clean (v1 harness) | 86.0% | 50 | $0.003780 | 209 | — | 87.0% (Grok 4 (Jul 2025, official)) |
| MMLU-Pro | x-ai/grok-4.6 | archive-attached | 84.0% | 50 | $0.148687 | 417 | — | 87.0% (Grok 4 (Jul 2025, official)) |
| MMLU-Pro | x-ai/grok-4.6 | official-protocol | 81.0% | 100 | $0.004594 | 603 | 4.8 | 87.0% (Grok 4 (Jul 2025, official)) |
| SWE-bench Verified (plausible-patch*, 8 oracle) | auto | clean (v1 harness) | 25.0% | 8 | $0.007107 | 426 | — | — |
| SWE-bench Verified (plausible-patch*, 8 oracle) | auto | archive-attached | 25.0% | 8 | $0.006831 | 690 | — | — |
| SWE-bench Verified (plausible-patch*, 8 oracle) | auto | official-protocol | 25.0% | 8 | $0.007183 | 199 | 30.7 | — |
| SWE-bench Verified (plausible-patch*, 8 oracle) | x-ai/grok-4.6 | clean (v1 harness) | 25.0% | 8 | $0.009073 | 658 | — | — |
| SWE-bench Verified (plausible-patch*, 8 oracle) | x-ai/grok-4.6 | official-protocol | 37.5% | 8 | $0.022955 | 291 | 33.4 | — |

_refs note: Nearest PUBLISHED anchors. xAI published NO classic academics (GPQA/AIME/MMLU-Pro/LCB) for grok-4.6 — pattern since grok-4.5. Grok 4 (Jul 2025) is the last official generation with academics; grok-4.5 GPQA low-90s circulates but is not vendor-confirmed._
