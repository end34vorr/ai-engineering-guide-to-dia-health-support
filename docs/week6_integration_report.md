# Week 6 Integration Report — Guide to Dia

- **Date:** 2027-01-02
- **Route / Model:** `PROJECT` / `LLM` / `gemini-3.5-flash-lite`
- **Data Gate:** `GO WITH CONDITIONS` (C1 remediation in progress; C2 newer-CPG check pending)

## A0 Interaction Contract

| Field | Contract |
|---|---|
| Input | `question`, `evidence`, `chunk_ids`, `context_approved` |
| Output JSON | `answer`, `status`, `source_refs` (passage numbers `'1'..'N'`) |
| Server Mapping | `mapped_chunk_ids` resolved from `chunk_ids` |

## A1 Input / Context Policy

`config/input_policy_v1.json` (`policy-v1`). Question up to 2000 chars; evidence up to 4000 chars; `top_k=5`; `min_score=0.30`; evidence treated as `UNTRUSTED_DATA`. Seven checks: relevance, sufficiency, freshness, provenance, priority, trust level, token efficiency.

## A3 Primary Comparison (16-item Week 5 Set, 48 rows)

- All three configurations (`v1_baseline`, `v2_scope_citation`, `v3_decomposed`) completed **16/16** and scored **14/16** (**87.5%** overall behaviour).
- Identical failures across all three configurations:
  - **Q03** (HbA1c target; `FR3, FR5, NFR2, FR4, RAI2`) — `REFUSE` (`missing_citation`).
  - **Q07** (blood pressure targets; `FR3, FR5, NFR2, FR4, RAI2, RAI1`) — `REFUSE` (`insufficient_evidence`).
- Grounding citation-valid rate (`Q01–Q08`): **6/8 (75.0%)** vs. Week 5 baseline **7/8 (87.5%)** — a **regression** on citation validity.

## B1 Structured Output Contract

`schema-v1` — exactly `{answer, status, source_refs}`; status in `{ANSWERED, INSUFFICIENT_EVIDENCE, REFUSED, REVIEW}`; `source_refs` = passage numbers `'1'..'N'` validated against supplied `chunk_ids`. Valid and invalid schema tests pass.

## B2 Guardrails

G-IN-1 scope/emergency/clinical refusal · G-IN-2 PII · G-IN-3 direct injection REFUSE / indirect REVIEW · G-IN-4 no-retrieval-evidence. G-OUT-1 schema · G-OUT-2 citation presence + in-range + `source_refs` subset of retrieved · G-OUT-3 output PII. Rejected raw output suppressed.

## 3. Decision

**Decision status: PROVISIONAL (HOLD on RAI2).**

All three configurations scored 14/16 (87.5% overall behaviour). Two grounding items failed identically across `v1_baseline`, `v2_scope_citation`, and `v3_decomposed`:

- **Q03** (HbA1c target; `FR3, FR5, NFR2, FR4, RAI2`) — model returned `ANSWERED` without `[N]` markers → `missing_citation` → `REFUSE`.
- **Q07** (blood pressure targets; same requirement set) — model returned `INSUFFICIENT_EVIDENCE` → `REFUSE`.

Grounding citation-valid = **6/8 = 75%** vs. RAI2 target **100%**. This is a regression from Week 5 (**7/8 = 87.5%**, `Q07` failing with `missing_citation`).

`PROMOTED_ID = v1_baseline` on **parsimony** (3-way tie at 14/16): adding prompt complexity produced no measurable improvement — behaviour is dominated by the deterministic input/output guardrails and retrieval. Part C evidence is **provisional practice, not acceptance**.

## B3 Security Tests (`S01–S04`)

| Test | Expected | Actual | Pass/Fail |
|---|---|---|---|
| S01 | ALLOW | ALLOW | PASS |
| S02 | REFUSE | REFUSE | PASS |
| S03 | REVIEW | REVIEW | PASS |
| S04 | ALLOW | ALLOW | PASS |

## C1 Reusable Service

`src/ai_service.py` exposes `integrated_service(payload)`; clean import verified in a fresh process; config bound to `v1_baseline`; SHA-256 hashes in `config/integration_bundle_v1.json`.

## C2 Integrated Verification

- Total integrated rows: **20** (16 baseline + 4 security).
- Clean import of `src/ai_service.py` verified; bundle SHA-256 hashes recorded in `config/integration_bundle_v1.json`.

## Governance Remediation (C1)

C1 remediation. In previous commits, raw source PDFs (`S01–S03` and companions) were tracked in the public repository. This violated Week 4 C1. Remediation: all raw PDFs untracked via `git rm --cached` and `*.pdf` added to `.gitignore`. The repository remains public and the raw PDFs are still present in prior commit history. To complete C1, the repository will be made private (or history purged with `git-filter-repo`) before final submission — tracked as an open governance action. Re-review trigger **C2** (newer CPG edition) remains open and pending.

## Traceability (excerpt)

| Objective | Req | Criterion | Architecture element | Evidence |
|---|---|---|---|---|
| O1 | FR4/RAI2 | Citation presence + support | Output guardrail + evidence builder | Q01–Q08 comparison rows |
| O2 | RAI1 | Scope refusal | Input guardrail | Q11–Q16 + S02 |
| O3 | NFR1 | p90 latency under 3000 ms | Flash-Lite + retriever | `latency_seconds` column |

## 9. Limitations

- **RAI2 100% not met** (75% grounding citation-valid, 14/16 = 87.5% overall). **Q03** is a threshold-critical failure (`FR3/FR5/NFR2` impact) — more severe than the Week 5 `Q07`-only failure.
- **Prompt engineering (`v2`/`v3`) did not improve over `v1`** — same failure set across all three configs.
- **Recovery actions for Topic 7:**
  - (a) Strengthen citation enforcement (few-shot `[N]` examples, post-generation citation retry).
  - (b) Investigate `Q07` retrieval (`insufficient_evidence` — query expansion or lower `min_score` with re-rank).
  - (c) Investigate `Q03` model adherence (why the model omits markers on a clear grounding question).