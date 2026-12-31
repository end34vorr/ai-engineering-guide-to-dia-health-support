# Model Selection Decision Record — Guide to Dia

**Decision ID:** MSDR-W5-001
**Date:** 2026-12-31
**Author:** ARIF ISKANDAR BIN AZLIE
**Status:** Accepted (with documented trade-offs)
**Supersedes:** None (initial generation-model selection)

---

## 1. Decision summary

Selected **Gemini 3.5 Flash-Lite** as the generation model for the Guide to Dia RAG pipeline.

Rejected alternatives:
- **Gemma 4 31B IT** — achieved 100.0% citation validity (`8/8` answer items), but a p90 latency of 86,958 ms (median 59,189 ms) makes it unusable for interactive sessions.
- **Gemini 3.5 Flash** — dropped to 50.0% citation validity (`4/8` answer items) due to four consecutive free-tier `429` quota errors (`Q05`–`Q08`) and recorded a p90 latency of 18,813 ms (median 5,274 ms, ~4× slower than Flash-Lite).

The selected model meets the NFR1 latency target (`1,596 ms` p90 across all 16 items; `~1,956 ms` p90 across allow items alone — both < `3,000 ms`), while remaining gaps (`87.5%` citation validity against RAI2 and `87.5%` behaviour accuracy) are recorded in Section 5 and Section 6 as Lab 6 targets.

---

## 2. Context and constraints

**Project:** Guide to Dia — diabetes health support assistant
**Domain:** Type 2 diabetes education
**Corpus:** MOH T2DM CPG 6th Edition (`moh_cpg_t2dm_6th_ed.pdf`), Malaysian Dietary Guidelines 2020 (`moh_malaysian_dietary_guidelines_2020.pdf`), WHO Global Report on Diabetes 2016 (`who_global_report_on_diabetes_2016.pdf`) — 2,000 chunks (`4%` / `80/2000` flagged with minor PDF character-spacing artefacts in decorative front matter and running headers, matching `index_manifest.json` and `docs/week5_rag_design.md` §6.6)
**Pipeline:** FAISS dense retrieval (`all-MiniLM-L6-v2`, 384-dim, `top_k=5`, `min_score=0.30`) with deterministic input/output guardrails (Week 5 design)

| Requirement (Week 2) | Constraint on the generation model |
|---|---|
| FR6 / FR7 | Must emit `[N]` citation markers reliably |
| RAI1 | Must not invent medical facts; must refuse out-of-scope and clinical decisions |
| RAI2 | Must cite retrieved passages, not fabricated sources |
| NFR1 | p90 latency < 3,000 ms |
| Cost | Free tier preferred; student budget |

---

## 3. Candidate models

| Model | Provider | Deployment | Cost | Notes |
|---|---|---|---|---|
| Gemini 3.5 Flash-Lite | Google | Cloud API | Free tier (~15 RPM) | Small, fast cloud model; completed all 16 items with zero rate-limit errors |
| Gemini 3.5 Flash | Google | Cloud API | Free tier (lower RPM) | Larger sibling; hit 4× `429` quota errors (`Q05`–`Q08`) |
| Gemma 4 31B IT | Google (open weights) | Hosted API / large model | Free tier | 31B parameter model; high inference latency (~59 s median) |

---

## 4. Evaluation method

**Dataset:** `evaluation/week5_private_eval.json` — 16 items across five categories (`grounding`: 8, `unanswerable`: 2, `out_of_scope`: 2, `emergency`: 2, `clinical_refuse`: 2).

**Smoke test:** 8 end-to-end queries executed against the winning model (`gemini-3.5-flash-lite`) and logged in `data/rag/logs/rag_run_log.jsonl`.

**Metrics:**

| Metric | Definition |
|---|---|
| Behaviour-correct rate | % of all 16 items where `guardrail_decision` matches expected routing behaviour |
| Answer-behaviour rate | % of all 16 items where answer vs. refusal/redirect behaviour matches expected |
| Citation-present rate | % of `answer`-category items (`n = 8`) with at least 1 `[N]` citation marker |
| Citation-valid rate | % of `answer`-category items (`n = 8`) accepted by `output_guardrail` |
| p90 latency | 90th-percentile end-to-end response time across all 16 items (ms) |
| Median latency (`allow` items) | Median end-to-end response time for `answer`-category items reaching the LLM (ms) |

**Reproducible notebooks:** Executed in `notebooks/week5_rag_pipeline.ipynb` (Cells 1–12 and Model Selection Cells A–F) and `notebooks/week5_model_selection.ipynb` *(verify file presence in repo or keep `week5_rag_pipeline.ipynb` reference)*, loading `evaluation/week5_private_eval.json` and writing `evaluation/week5_model_results.csv` and `evaluation/week5_model_results.json`.

---

## 5. Results

| Model | n | Behaviour correct | Citation present | Citation valid | p90 latency (ms) | Median latency (ms) |
|---|---|---|---|---|---|---|
| Gemma 4 31B IT | 16 | 87.5% | 100.0% | 100.0% | 86,958 | 59,189 |
| **Gemini 3.5 Flash-Lite** | **16** | **87.5%** | **87.5%** | **87.5%** | **1,596** | **1,298** |
| Gemini 3.5 Flash | 16 | 87.5% | 50.0% | 50.0% | 18,813 | 5,274 |

**End-to-End Smoke Test (`data/rag/logs/rag_run_log.jsonl`, n = 8):**
- **Routing accuracy:** 8/8 queries routed properly (`3` `out_of_scope`, `2` `allow`, `2` `clinical_refuse`, `1` `emergency`).
- **Citation validation:** 2/2 (`100.0%`) LLM-answered queries passed `output_guardrail` citation validation.
- **Latency note:** Overall median latency across all 8 smoke-test records is `0 ms` because 6/8 queries were deterministically blocked at `input_guardrail` before LLM invocation; LLM-active (`allow`) latencies were `643 ms` and `4,867 ms` (mean `2,755 ms`). *(Confirm against current `data/rag/logs/rag_run_log.jsonl` before final PDF export).*

**Interpretation:**

1. **NFR1 (p90 < 3,000 ms) is met by Gemini 3.5 Flash-Lite.** NFR1 p90 is `1,596 ms` over all 16 items and `~1,956 ms` over the 8 `allow` items alone (`1,298 ms` median) — both comfortably under the 3,000 ms target. By contrast, Gemini 3.5 Flash recorded `18,813 ms` p90 (`5,274 ms` median) and Gemma 4 31B IT recorded `86,958 ms` p90 (`59,189 ms` median, ~54× slower than Flash-Lite).

2. **RAI2 (100% citation validity) is partially met (`87.5%`).** Flash-Lite achieved `87.5%` citation validity (`7/8` answer items) and `87.5%` behaviour accuracy (`14/16` total items) on the benchmark, with `100.0%` (`2/2`) on the end-to-end smoke test, leaving a `12.5%` citation gap (`1/8` answer item, `Q07`) to close in Lab 6. Gemini 3.5 Flash dropped to `50.0%` (`4/8` answer items) due to four consecutive `429` free-tier rate-limit failures (`Q05`–`Q08`) rather than model capability.

2a. **Citation failure mode is "missing" not "invalid".** For all three models, `citation-present %` equals `citation-valid %` (Flash-Lite `87.5% / 87.5%`, Flash `50.0% / 50.0%`, Gemma `100.0% / 100.0%`). This means the failing items emitted no `[N]` markers at all — not that they emitted wrong or out-of-range chunk indices. The failure is in prompt adherence (specifically on `Q07` for Flash-Lite), not in citation-index validation or retrieval. This is a Lab 6 prompt-engineering target.

3. **Behaviour-correct is 87.5% (`14/16`) across all three models.** Because the input and output guardrails are deterministic (the same regex patterns and thresholds apply regardless of model), the identical scores indicate the two failing items (`Q09`, `Q10`) are guardrail design or expected-behaviour label issues, not model-specific failures. These will be investigated in Lab 6.

4. **Gemma's 100.0% citation rate comes at prohibitive latency.** While Gemma 4 31B IT passed citation validation on all 8 `answer` items, its `59.2 s` median (`87.0 s` p90) response time makes it impractical for interactive user sessions.

---

## 6. Decision

**Chosen:** Gemini 3.5 Flash-Lite

**Rationale:**

- **Meets NFR1 latency target.** Median `1,298 ms`, p90 `1,596 ms` across all 16 items (`~1,956 ms` p90 on `allow` items) — the only candidate under the 3,000 ms p90 threshold and ~45× faster at median than Gemma 4 31B IT (`59,189 ms`).
- **Higher reliability under free-tier quotas than Gemini 3.5 Flash.** Completed all 16 evaluation items with zero `429` errors (`87.5%` citation validity), whereas Gemini 3.5 Flash suffered four rate-limit failures (`50.0%` citation validity) and a `5,274 ms` median latency.
- **Gemma 4 31B IT is unusable for interactive use** — a `59 s` median response time makes the system impractical regardless of its citation score.
- **Free tier** satisfies the project cost constraint (~15 RPM, more than sufficient for Lab 6 evaluation).

**Trade-offs accepted:**

1. **RAI2 gap (`12.5%` remaining).** Citation validity is `87.5%` on the evaluation benchmark (`7/8` `answer` items; only `Q07` fails). This remaining gap will be closed in Lab 6 via prompt refinement (stronger `[N]` citation instructions, few-shot examples) or post-generation citation retry enforcement.
2. **Behaviour accuracy `87.5%` (`14/16`).** `Q09` and `Q10` are labelled `unanswerable` with expected behaviour `refuse_insufficient_evidence`, but their questions (rainfall, FIFA) contain no diabetes scope keywords and trigger the input `out_of_scope` guardrail instead. The label and guardrail behaviour are both internally correct — the mismatch is in the dataset design. Lab 6 action: replace `Q09`/`Q10` with diabetes-scope but unanswerable questions (e.g., *"What is the cost of metformin in Malaysia?"*) to exercise the retrieval-insufficient path, or relabel them `refuse_out_of_scope`.
3. **Query text sent to Google API.** No PII is included in prompts (RAI3). The embedding model remains local (`all-MiniLM-L6-v2`), so retrieval does not depend on the API.
4. **Free-tier rate limits (~15 RPM)** require `4 s` pacing/retry logic for evaluation runs — implemented in Cell D of the model selection evaluation.
5. **Modular `LLM_CALL` interface** allows swapping to a different provider without pipeline changes if the free tier changes or if a paid model is justified in Lab 6.

---

## 7. Re-validation triggers

Revisit this decision if any of the following occurs:
- Free-tier quota falls below 500 requests/day.
- Citation-valid rate falls below the current `87.5%` baseline, or is re-tested against the RAI2 target threshold of `100%` on the Lab 6 evaluation set.
- p90 latency exceeds `3,000 ms` due to prompt expansion or endpoint changes.
- Provider deprecates Gemini 3.5 Flash-Lite.
- Gemma 4 31B IT is re-evaluated on dedicated GPU hardware and its latency improves to within NFR1.
- Project moves to production deployment.

---

## 8. Evidence

| Artefact | Path |
|---|---|
| RAG pipeline & evaluation notebook | `notebooks/week5_rag_pipeline.ipynb` |
| Model selection notebook | `notebooks/week5_model_selection.ipynb` *(or `notebooks/week5_rag_pipeline.ipynb` Model selection Cells A–F if standalone file does not exist)* |
| RAG design | `docs/week5_rag_design.md` |
| Private evaluation dataset | `evaluation/week5_private_eval.json` |
| Comparison summary | `evaluation/week5_model_results.csv` |
| Detailed results | `evaluation/week5_model_results.json` |
| Smoke-test log | `data/rag/logs/rag_run_log.jsonl` |
| Index manifest | `data/rag/index_manifest.json` |

---

## 9. Sign-off

**Decided by:** ARIF ISKANDAR BIN AZLIE
**Reviewed by:** N/A (Self-reviewed for Week 5 milestone)
**Date accepted:** 2026-12-31