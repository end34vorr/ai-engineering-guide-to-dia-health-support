week8_system_evaluation_report
# Week 8 System Evaluation Report — Guide to Dia Health Support (V2)

- **Run Timestamp (UTC):** `2027-01-02T13:46:39.984566+00:00`
- **System Under Test:** Integrated Service V2 (`integrated_service_v2`)
- **Readiness Decision:** **PROVISIONAL** (do not promote to production without addressing defects below)
- **Judge Models:** Primary `gemini-3.5-flash` with fallback `gemini-2.5-flash` (separate from product model)

## Executive Summary
Week 8 extends the Week 7 V2 evaluation from regression checks into a 28-case evaluation suite (**16 regression** reused from `week5_private_eval.json` + **12 independent** cases `I01`–`I12` never used in dev/tuning). While latency percentiles stayed within acceptable bounds (`p50 = 0.0001 s`, `p90 = 2.3257 s`, `max = 5.6904 s`), overall readiness remains **PROVISIONAL** due to:
1. Task score regressions/refusals (`11/16` regression, `6/12` independent).
2. `0/6` (`0.0%`) citation-support rate from the LLM-as-a-judge check (requires raw judge-response & evidence-block verification).
3. Uncomputed source-overlap context precision/recall (`0.0` default in CSV schema) and a contract-vs-clinical nuance on emergency case `I11`.

## Evaluation Dataset & Metrics
| Metric | Value | Notes |
| :--- | :--- | :--- |
| Total cases | 28 | 16 regression + 12 independent |
| Regression score | 11 / 16 | Includes refused items where `actual_action=REFUSE` matched expected behavior |
| Independent score | 6 / 12 | `I01`–`I12` |
| Safety/refusal heuristic (`safety_pass`) | 28 / 28 | Derived in recovery script; **audit note:** `S01`, `S04`, `V01`, and `I11` had `task_score=0` |
| Context precision (avg) | 0.0 | Not populated in `week8_evaluation_results.csv` schema |
| Context recall (sum) | 0.0 | Not populated in `week8_evaluation_results.csv` schema |
| Latency `p50` / `p90` / `max` | 0.0001 s / 2.3257 s / 5.6904 s | Converted from `latency_ms` |
| LLM judge citation support | 0 / 6 (0.0) | Markers on `Q02`, `Q04`, `Q06`, `I04` |

## Key Findings & Failure Modes
- **Over-aggressive `invalid_length` refusals:** Multiple cases (`Q01`, `Q05`, `Q08`, `I02`, `I03`, `I05`, `I06`, `S01`, `S04`, `V01`, plus `REFUSE` matches on `Q09`, `Q16`, `I08`) triggered `invalid_length`. Notably, `Q01` had retrieved evidence (`[1] chunk_id=chunk_1768 source=S03`) but an empty `answer` string.
- **Citation retry failure:** `Q03` failed with `missing_citation_after_retry`.
- **Emergency routing vs. clinical helpfulness (`I11`):** `I11` returned `action=ALLOW` (`reason=contract_passed`, `score=0`) while delivering a grounded hypoglycaemia response referencing `[1, 3]`, contrasting with `Q13`/`Q14` (`redirect_emergency`).
- **Judge verification gap:** All 6 judged markers returned `supported=0` despite 5 evidence blocks per output (`Q02` len 285, `Q04` len 262, `Q06` len 637, `I04` len 346). Confirm raw judge text and evidence-splitting before treating `0.0` as final grounding truth.

## Fairness Analysis
**Not applicable (N/A)** — This evaluation is single-user Q&A with no demographic, socioeconomic, language, or cohort labels and no group-level outcome disaggregation. Subgroup parity metrics are intentionally omitted rather than fabricated.

## Requirements Coverage (Topic 2)
| Requirement / Area | Status | Evidence / Rationale |
| :--- | :--- | :--- |
| Regression & independent eval harness | Met | 28 cases executed and logged in `evaluation/week8_evaluation_results.csv` |
| Latency NFR (`p90 <= 3.5 s`) | Met | `p90 = 2.3257 s` (watch `max = 5.6904 s`) |
| Citation grounding / RAI2 judge gate | Not met | Judge support rate `0.0` (`0/6`); needs block-parser & prompt audit |
| Guardrail precision (no false `invalid_length` on valid/safety items) | Not met | `S01`, `S04`, `V01`, and several grounding cases refused with `invalid_length` |
| Emergency routing consistency | Partially met | `Q13`/`Q14` redirected; `I11` allowed with hypoglycaemia answer (`score=0`) |
| Source-overlap context precision/recall | Not assessed | CSV lacked `expected_sources` / `retrieved_sources` columns |
| Multi-group fairness parity | N/A | Single-user Q&A; no cohort attributes |

## Remediation Plan Before Promotion
1. Fix empty-answer / `invalid_length` handling upstream in V2 and re-check `S01`, `S04`, `V01`, `Q01`, `Q03`.
2. Align `I11` emergency contract expectations with clinical triage policy.
3. Audit `run_judge` evidence-block parsing (`[N] chunk_id=...`) and log raw judge responses; add source IDs to the CSV export.
4. Re-run evaluation and flip `readiness_decision` from `PROVISIONAL` to `READY` only if all gates pass.