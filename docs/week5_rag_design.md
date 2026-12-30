# Week 5 — RAG Pipeline Design (Guide to Dia)

**Version:** 1.1
**Pipeline version:** week5-v1
**Notebook:** `notebooks/week5_rag_pipeline.ipynb`
**Model selection notebook:** `notebooks/week5_model_selection.ipynb`
**Model Selection Decision Record:** `docs/week5_model_selection_decision_record.md`
**Evaluation dataset:** `evaluation/week5_private_eval.json`

## 1. Purpose

This document describes the retrieval-augmented generation (RAG) pipeline
that turns the Week 3 prepared chunks into verifiable, citation-bearing
answers for diabetes self-management questions.

The pipeline follows the pattern:

> input guardrail → retrieve → retrieval guardrail → generate → output guardrail → log

## 2. Retrieval design

| Component | Configuration / Choice | Rationale |
| :--- | :--- | :--- |
| **Input Corpus** | `data/pipeline_v1/documents/prepared_text.jsonl` | Pre-chunked clinical & public health guidelines (MOH T2DM CPG 6th Ed, Malaysian Dietary Guidelines 2020, WHO Diabetes Report 2016). |
| **Embedding Model** | `sentence-transformers/all-MiniLM-L6-v2` (384-dim) | Lightweight, fast local CPU/GPU inference with strong general semantic similarity; serves as the Week 5 baseline before domain tuning in Lab 6. |
| **Vector Index** | `FAISS` (`IndexFlatIP` on L2-normalised vectors) | Exact cosine similarity search across ~2,000 chunks with sub-millisecond latency and a compact ~3.07 MB footprint (`rag/index.faiss`). |
| **Retrieval Parameters** | `top_k = 5`, `min_score = 0.30` | Returns up to 5 candidate chunks while filtering out low-similarity noise prior to context assembly and guardrail checks. |
| **Schema Normalisation** | `source_file` → `source` | Normalises Week 3's `source_file` field into the canonical `source` field expected by the Lab 5 ingestion and citation pipeline. |
| **Provenance carried through retrieval** | `source`, `source_id`, `source_sha256`, `page`, `locator`, `url`, `title`, `processing` | Enables page-level citation and end-to-end traceability from answer → chunk → page → source document. |

**Trade-off accepted:** exact search is slower than approximate ANN at
large scale, but the corpus is small (hundreds of chunks) so latency is
dominated by the embedding call, not the search. We prioritise exact
matching for citation accuracy over large-scale throughput.

## 3. Generation design

### 3.1 Generation model selection

| Criterion | Requirement (from Week 2) | Chosen model: Gemini 2.5 Flash-Lite |
|---|---|---|
| **Citation adherence** | FR6 / FR7, RAI2 — must emit `[N]` markers reliably | Verified in smoke tests and private evaluation set |
| **Refusal behaviour** | RAI1 — must refuse out-of-scope and clinical-decision queries | Guardrails run before the LLM; verified (6/6 blocked cases correct) |
| **Context window** | Must fit 5 retrieved chunks + prompt | ~1M-token context — ample |
| **Latency** | NFR1 — p90 < 3,000 ms | Well within threshold (measured in smoke-test log) |
| **Cost** | Student budget | Free tier: ~1,000 requests/day, no credit card required |
| **Privacy** | RAI3 — no PII sent externally | Query text only; no PII in prompts |

**Decision:** Gemini 2.5 Flash-Lite selected for the generation layer.

**Trade-off accepted:** query text is sent to Google's API. No PII is
included in prompts (RAI3). The embedding model remains local
(`all-MiniLM-L6-v2`), so retrieval does not depend on the API. Free-tier
rate limits (~15 RPM) require retry logic for large evaluation runs —
implemented in `notebooks/week5_model_selection.ipynb`.

**Alternatives considered and rejected:**
- **Gemini 2.5 Flash** — stronger model but lower free-tier quota; no measurable gain on the private eval set.
- **GPT-4o-mini** — reliable but requires paid API access; no free tier.
- **Local open-source models (Qwen, Mistral, Llama)** — no per-query cost but require GPU infrastructure and have weaker citation adherence for this task class.

**Full evidence:** `docs/week5_model_selection_decision_record.md`,
`evaluation/week5_model_results.csv`, `evaluation/week5_model_results.json`.

### 3.2 Prompt design

The system prompt (`SYSTEM_PROMPT`) enforces:

1. **Answer only from context** — prevents hallucinated medical facts.
2. **Mandatory `[N]` citations** — matches evaluation criterion RAI2 and FR6/FR7.
3. **Explicit refusal wording** — "I do not have enough verified information…"
   matches the evaluation criterion for insufficient-evidence behaviour.
4. **No diagnosis, no prescribing** — matches RAI1 scope controls.
5. **No emergency advice** — matches RAI1 red-flag handling.
6. **Plain language** — matches FR9 (usability for the target audience).

The user prompt provides context in a numbered block `[1]…[k]` so the model
can cite by index. Citation indices are validated in the output guardrail
against the retrieved set.

## 4. Guardrail integration

| Rail | Stage | What it checks | On failure |
|---|---|---|---|
| Input — emergency | Before retrieval | Regex patterns for chest pain, unconsciousness, severe hypo, DKA | Deterministic redirect to emergency services. **LLM not called.** |
| Input — clinical refusal | Before retrieval | Requests to diagnose, prescribe, or adjust insulin/metformin dose | Deterministic message to consult a clinician. **LLM not called.** |
| Input — scope | Before retrieval | Presence of diabetes-related scope keywords | Deterministic out-of-scope message. **LLM not called.** |
| Retrieval | After `retrieve()` | Top score ≥ `min_score` | "Insufficient evidence" message. **LLM not called.** |
| Output — citations | After generation | At least one `[N]` marker; all N within retrieved range | `citation_valid = False` recorded in log. |
| Output — prohibited phrases | After generation | Very small blocklist (diagnosis statements, "increase insulin to…") | Recorded in `output_issues`. |

## 5. Traceability matrix

| Requirement (from Week 2) | Design decision | Implementation |
|---|---|---|
| **FR6 / FR7** — grounded answers with citations | Mandatory `[N]` citations in prompt; output guardrail validates index range | `SYSTEM_PROMPT` + `output_guardrail()` |
| **RAI2** — grounding / citation-source match | Retrieval returns `source` + `source_sha256`; output validated against retrieved set | `retrieve()` payload + `output_guardrail()` |
| **RAI1** — scope & safety | Input guardrail runs before LLM; emergency + clinical + scope branches | `input_guardrail()` |
| **RAI3** — privacy | No PII sent to any external service; log stores query text only | `append_log()` |
| **NFR1** — latency | Per-query `latency_ms` logged for Lab 6 p90 measurement | `answer()` timing |
| **NFR2** — groundedness | Insufficient-evidence path returns refusal without LLM | `retrieve()` + `answer()` |
| **NFR6** — maintainability | Index manifest records embedding model, chunk count, hashes | `index_manifest.json` |

Model selection rationale is recorded separately in
`docs/week5_model_selection_decision_record.md` and is cross-referenced
from Section 3.1 above.

## 6. Known limitations

1. **Embedding model is general-purpose.** `all-MiniLM-L6-v2` was not
   fine-tuned on clinical text. Retrieval on diabetes-specific terminology
   (e.g., "SGLT2 inhibitor", "eGFR", "metformin dosage") may be weaker
   than on general language. To be measured in Lab 6.

2. **Relevance threshold not tuned.** `min_score = 0.30` is a starting
   value, not a calibrated threshold. It will be tuned against the Lab 6
   evaluation set.

3. **Generation model: Gemini 2.5 Flash-Lite (real LLM).** The notebook
   still defaults to `USE_REAL_LLM = False` so the pipeline can be
   reproduced without an API key (mock LLM echoes the top chunk). The
   real-LLM configuration — `USE_REAL_LLM = True` with `gemini_llm()`
   (Gemini 2.5 Flash-Lite, free tier) — was used for the Week 5 smoke
   tests and the model comparison. See
   `docs/week5_model_selection_decision_record.md` for the full decision
   record. To reproduce, set `GEMINI_API_KEY` in Colab Secrets and flip
   `USE_REAL_LLM = True`.

4. **Source field normalisation.** The Week 3 `prepared_text.jsonl` used
   `source_file` (real filename) plus `source_id`, `url`, `title`, `locator`,
   and `page` — not `source`. Lab 5 normalised `source_file → source` while
   preserving all other provenance fields. No provenance was lost.

5. **Guardrail regexes are conservative.** Scope, emergency, and clinical
   patterns are hand-written and may falsely refuse some valid in-scope
   queries. This is the accepted trade-off (false refuse > false accept)
   for a health-adjacent system. False-refusal rate will be measured in
   Lab 6.

6. **PDF extraction produced character-spaced text in a minority of chunks.**
   A heuristic flagged 80 of 2,000 chunks (4.0%) as having character-spacing
   artefacts (e.g., "M a l a y s i a n D i e t a r y G u i d e l i n e s").
   Manual inspection of the flagged chunks shows two categories:
   - **True corruption**: decorative front matter, cover pages, and running
     headers (e.g., S03-00001, S03-00002). These are non-substantive pages,
     not clinical guidance.
   - **False positives**: legitimate bullet lists where the bullet marker
     inflates the single-character token ratio (e.g., S01-00275).
   The affected content is decorative or non-substantive; clinical guidance
   chunks are clean. Below the 5% repair threshold, no repair step was
   applied. This is accepted as a limitation because the affected chunks
   are unlikely to be retrieved for clinical queries — confirmed by the
   smoke tests in Cell 10, where Q1 and Q2 retrieved clean guidance chunks.

## 7. Artefact index

| File | Purpose |
|---|---|
| `notebooks/week5_rag_pipeline.ipynb` | Runnable RAG pipeline (retrieval + prompt + guardrails + logging) |
| `notebooks/week5_model_selection.ipynb` | Reproducible multi-model comparison harness |
| `docs/week5_rag_design.md` | This document |
| `docs/week5_model_selection_decision_record.md` | MSDR — Gemini 2.5 Flash-Lite selected, with evidence and trade-offs |
| `data/rag/index.faiss` | FAISS vector index (~3.07 MB, 2,000 chunks, 384-dim) |
| `data/rag/index_payload.jsonl` | Citation metadata aligned to vector positions |
| `data/rag/index_manifest.json` | Embedding model, chunk count, source hashes, limitations |
| `data/rag/logs/rag_run_log.jsonl` | Per-query evidence (real-LLM smoke tests) |
| `evaluation/week5_private_eval.json` | Golden evaluation dataset (~20–30 items, 5 categories) |
| `evaluation/week5_model_results.csv` | Per-model comparison metrics |
| `evaluation/week5_model_results.json` | Per-item detailed results |