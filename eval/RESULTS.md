# Matching eval: results

**Question:** does the production matching pipeline (LLM profile → Voyage embedding → pgvector cosine search) return more relevant jobs than plain keyword search, and does a smaller extraction LLM hurt quality?

Run: December 2026, branch `eval/matching-harness`. Reproduce with the scripts in this folder (see the docstring at the top of each).

## Setup

| | |
|---|---|
| Resumes | 10 synthetic, plain text (`resumes/`): backend, ML/LLM, CS new grad, frontend, security, ICU nurse, CDL driver, chef, lifecycle marketing, nurse → data analyst career switcher |
| Jobs | Frozen snapshot of 3,703 jobs with embeddings, from a 2026-07-19 production dump (`snapshot_meta.json`); 866 jobs without embeddings were dropped so all systems search the same set |
| Systems | `vector/gpt-oss-120b` (production), `vector/qwen3.8-27b` (same pipeline, smaller model), `keyword` (Postgres full-text search: `websearch_to_tsquery` over titles + skills OR'd together, ranked with `ts_rank`, using the gpt-oss profile) |
| Pooling | Union of every system's top 10 per resume → 209 (resume, job) pairs |
| Labels | Graded 0/1/2 by Claude (Opus 5.5) following the rubric in `LABELING.md`, blind to which system returned each job |
| Metric | precision@10, mean over resumes. **Strict** = only grade 2 counts as relevant; **lenient** = grade 1 or 2 |

## Results

| System | Strict P@10 | Lenient P@10 |
|---|---|---|
| vector / gpt-oss-120b (production) | **0.29** | **0.48** |
| vector / qwen3.8-27b | **0.32** | **0.51** |
| keyword (Postgres FTS) | 0.07 | 0.16 |

Per resume (strict), in resume order 01–10:

| System | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| vector / gpt-oss-120b | 0.4 | 0.2 | 0.0 | 0.3 | 0.2 | 0.9 | 0.6 | 0.2 | 0.1 | 0.0 |
| vector / qwen3.8-27b | 0.3 | 0.1 | 0.0 | 0.4 | 0.2 | 0.8 | 0.7 | 0.6 | 0.1 | 0.0 |
| keyword | 0.2 | 0.2 | 0.0 | 0.0 | 0.1 | 0.1 | 0.0 | 0.0 | 0.1 | 0.0 |

Extraction (10 resumes per model, no fallback):

| Model | Valid output | Median latency | Max latency | Tokens / resume |
|---|---|---|---|---|
| gpt-oss-120b | 10/10 | 1.18 s | 1.82 s | 785 |
| qwen3.8-27b | 10/10 | 0.84 s | 1.30 s | 535 |

## Findings

1. **Embedding search beats the keyword baseline.** Production vector search: 0.29 vs 0.07 strict, 0.48 vs 0.16 lenient. Per resume it scored higher on 6 of 10 and tied on 4 (all four ties are resumes where every system scored ≤ 0.2); it never scored lower.
2. **The smaller model showed no quality loss**: 0.32 vs 0.29 strict, with 29% lower median latency and 32% fewer tokens. With 10 resumes this gap is within noise; the claim is "no measurable loss", not "better".
3. **Keyword search and vector search find different jobs.** Their top 10s overlapped by 0–4 jobs per resume, which is why labels were pooled across systems rather than taken from one system's results.
4. **Failure: ranking ignores seniority.** The CS new-grad resume scored 0.0 on every system: top results were Senior/Staff/Principal roles, although entry-level jobs exist in the snapshot (e.g. "Software Engineer, Early Career (AI)"). The profile extracts `years_experience`, but `_profile_to_text` never uses it.
5. **Failure: career changes.** The nurse → data analyst resume scored 0.0–0.1: all systems returned nursing jobs, because past titles and clinical skills outweigh the stated target role.
6. **Strongest where vocabulary is distinctive**: ICU nurse (0.8–0.9) and CDL driver (0.6–0.7).

## Caveats

- **Small sample:** 10 synthetic resumes. Differences of a few hundredths (e.g. between the two models) are not meaningful.
- **LLM labels, not human-validated:** all 209 labels come from one LLM judge applying a written rubric. No human spot check was done, so absolute precision values could shift under a different labeler. The comparison between systems is less affected, since every system was judged by the same labeler and rubric.
- **Judgment calls shape absolute numbers:** e.g. owner-operator trucking jobs = 0, and the career switcher's old field = 0 (see J1–J9 in `LABELING.md`). Stricter or looser calls move all systems up or down together.
- **Pooling depth 10:** relevant jobs that no system ranked in its top 10 were never labeled. This doesn't affect precision@10 for these three systems, but recall can't be measured, and any new system needs its own unlabeled results labeled before it can be compared.
- **Stale job data:** the snapshot is from July 2026, and its job mix (mostly AI-company tech roles, plus healthcare, trades and hospitality from Adzuna) favors some resumes over others.
- **Plain-text resumes:** PDF parsing was skipped, so this measures extraction + retrieval only.
- **Baseline design:** the keyword system uses the same LLM profile as the production pipeline (for a fair comparison of retrieval methods), so it isn't a fully LLM-free baseline.

## Next steps (not done)

- Use seniority in ranking (filter or re-rank by `years_experience` vs. the job's level), then rerun this eval to measure the change.
- Human spot check of a label sample to validate the LLM judge.
