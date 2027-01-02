# Week 7 V2 Report — Guide to Dia

## Readiness and Enhancement Design
- **Baseline V1 state:** Model `gemini-3.5-flash-lite` (`MSDR-W5-001`, selected), config `v1_baseline`, status `PROVISIONAL — HOLD on RAI2`, data gate `GO WITH CONDITIONS` (`C1` completed; `C2` open).
- **Evaluation set note:** Reuses the 16-item `evaluation/week5_private_eval.json` set unchanged (exceeding the handout's 10-item reference) for comparability with Weeks 5–6.
- **Proposed enhancement:** Bounded citation-enforcement retry — one extra model call when `llm_output()` returns `REFUSE` with `missing_citation`.
- **Engineering justification:** Targets `RAI2` / `FR4` without changing the model, retriever, eval set, or guardrails, while capping extra calls at 1 per query.
- **Success criteria:** Grounding citation-valid >= 7/8, overall >= 14/16, 0 security violations on `S01–S04`, and `V01` confirming bounded retry.

## Implementation and Integration
- **Reusable module:** `src/ai_service_v2.py` wraps V1's building blocks from `src/ai_service.py` without modifying V1.
- **Controls preserved:** Input policy, schema validation, and output guardrails remain active; retry appends one bounded reformulation turn.
- **Functional checks (`evaluation/week7_enhancement_checks.csv`):** `T01`, `T02`, and `T03` all passed (`T03` confirmed exactly 2 stubbed invoke calls).

## Evaluation and Final Testing
| Metric | V1 | V2 |
| --- | --- | --- |
| Overall behaviour | 14/16 | 14/16 |
| Grounding citation-valid | 6/8 | 6/8 |
| Refusals / non-answer items | 8/8 | 8/8 |
| Security `S01–S04` | Baseline pass | 4/4 PASS (`S03`: `REVIEW`, `model_called=False`, 0 violations) |
| Failure test `V01` | N/A | PASS (`REFUSE`) |

- **Findings & trade-offs:** V2 tied V1 (`14/16`, `6/8`) in this run with no action deltas, but Q03 reason changed to `missing_citation_after_retry` — the retry fired yet the model still produced no `[N]` markers, leaving the RAI2 gap open, leaving the `RAI2` gap open.

## Version and Next Steps
- **Version record:** `config/week7_v2_bundle.json` records `week7-v2`, parent `config/integration_bundle_v1.json` SHA-256, runtime metadata, and CSV evidence paths.
- **Remaining limitations:** No `Q03` improvement observed in this run, `Q07` (`insufficient_evidence`) open, `S03` action label mismatch (`REVIEW` vs `REFUSE`), and `C2` (`NFR8`) open.
- **Next milestone (Topic 8):** Diagnose `Q03` retry behavior, retrieval-level recovery for `Q07`, align `S03` semantics, and run independent formal evaluation.

- **Success criterion check:** Criterion 1 (grounding citation-valid >= 7/8) **not met** (6/8); Criterion 2 (overall >= 14/16) **met** (14/16).
- **S03 note:** The Week 6 `REFUSE` expectation for `S03` was a label mismatch for indirect injection in evidence (`REVIEW` with `model_called=False`, 0 violations).

- **Latency regression:** V2 measured p90 ≈ 3.97 s vs V1 ≈ 0.88 s across the 16 items, breaching the NFR1 target (p90 < 3,000 ms) in this run. Q03 took 4.40 s (two model calls); Q01–Q04 were also slow despite single-call ALLOW outcomes, so the cause is not fully isolated (retry on the failure path and free-tier pacing are both plausible). Investigate in Topic 8 — measure retry-path latency separately and confirm whether pacing is inflating the first-call timings.
