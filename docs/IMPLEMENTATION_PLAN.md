# Implementation Plan — `ai-task-exposure`

Companion to `docs/BUILD_SPEC.md`. This file covers how the spec gets built, what each phase must deliver, and where the risks are. Assumptions are numbered (A1…) so they can be revisited.

---

## 0. Setup conflicts and the assumptions that resolve them

| # | Conflict / gap | Working assumption |
|---|---|---|
| A1 | The spec says "commit directly to `main`". This session is assigned the branch `claude/ai-task-exposure-plan-ugl5hr`. | Work on the assigned branch and push there. Merge to `main` is the owner's call (or the owner explicitly re-authorizes direct-to-main). |
| A2 | The spec says "new repo `ai-task-exposure/`". The existing repo is `pcolatat/myrepo`. | The repo root is the project root. The distribution is named `ai-task-exposure` and the import package is `taskexposure`. Renaming the GitHub repo is an owner action. |
| A3 | The spec assumes Codespaces. This cloud container blocks `onetcenter.org`, `bls.gov` and `huggingface.co`, and `ANTHROPIC_API_KEY` is not set. `api.anthropic.com`, PyPI and GitHub are reachable. | Phase 0 can run anywhere. Phases 1–4 need either those three hosts allow-listed here plus the key set, or execution in the owner's Codespace. |
| A4 | Haiku 5.5 rejects non-default `temperature`. | For k=3 replicates, variance comes from default sampling plus the presentation-order randomization; there is no temperature sweep. The cache key includes the replicate index, so each replicate is a distinct entry (this extends the spec's key; logged in DECISIONS). |
| A5 | Haiku 5.5 thinks by default, and thinking tokens are billed as output. | Bulk rating runs with thinking disabled (allowed at effort ≤ `high`) and uses structured output via `output_config.format`. A 50-task A/B against adaptive thinking at low effort runs in the dev phase; switch only if rationale quality clearly improves. |
| A6 | The spec's cache key is `hash(model, prompt_version, task_id)`. | Add `rubric`, `prompt_sha256` and `replicate`, so editing a prompt file without bumping its version cannot silently reuse stale results. |
| A7 | "Relative frequency" is not a single O\*NET field. The FT scale is a distribution over 7 frequency categories. | Expected frequency = Σ(category midpoint in occurrences/yr × pct). Weight = IM × E[freq], normalized within occupation. Equal-weight and IM-only weights run as sensitivity checks. |
| A8 | Rubric B is rated "not anchored on G", but `v_share` is defined relative to G's freed time. | V is rated for every task, framed as: "assume an assistant produced this task's output; how much checking would it take?" For G=0, N=0 regardless of V; V is kept for the driver analysis. |

---

## 1. Architecture (pipeline view)

```
O*NET zip ─► onet.py ─► onet_tasks.parquet ─┬─► rate/run.py ─► llm/client ─► cache.duckdb
 (checksum)   (parse,                       │    (sample, estimate,  (sync | batch)   (results,
              normalize, weights)           │     dry-run, resume)                     run log)
                                            │                                   │
                                            │          ratings_task.parquet ◄───┘
                                            ▼                │
                        cluster.py (embed→UMAP→HDBSCAN→label) │
                                            ▼                ▼
                         aggregate.py ─► occ_scores.parquet, cluster_scores.parquet
                                            ▼
                     reliability.py ─► alpha tables, instability flags, audit_sample.csv
                                            ▼
                            figures (matplotlib PNG+SVG) ─► Streamlit app (read-only)
```

**Provenance.** `config_hash = sha256(canonical settings.yaml + prompt-file hashes + O*NET version + model IDs)`. It is written into Parquet schema metadata and into a `*.meta.json` sidecar for every output. Every row also carries `run_id`.

**Cache.** A DuckDB table `ratings(cache_key PK, rubric, task_id, model, prompt_version, replicate, payload_json, usage_json, created_at)` plus `batches(batch_id, status, submitted_at, keys)`. A "resume" computes the keys still missing from the cache, re-attaches any in-flight batch IDs, and submits only what's left.

---

## 2. Phase-by-phase plan

### Phase 0 — Scaffold & guardrails
- `uv init`; Python pinned to `>=3.11`. Dependencies: `anthropic`, `pydantic`, `duckdb`, `pyarrow`, `pandas`, `pyyaml`, `tenacity`, `sentence-transformers`, `umap-learn`, `hdbscan`, `streamlit`, `plotly`, `matplotlib`. Dev dependencies: `ruff`, `pytest`, `pre-commit`, `detect-secrets`.
- Choose `detect-secrets` (Apache-2.0, pure Python) over gitleaks, which would add a Go binary.
- `.gitignore` covers `.env`, `data/raw`, `data/interim`, `.cache`, `*.duckdb`.
- Create `settings.yaml` with: O\*NET version (filled in Phase 1), models (`bulk: claude-haiku-5-5`, `alt: null`), prompt versions, seeds, sample sizes, `cost_cap_usd: 5`, `batch_chunk: 5000`.
- The Makefile defines the target names now, wired to stub CLIs (`python -m taskexposure ...`).
- The key check prints `present` or `absent` only.
- **Exit:** `make test` and `pre-commit run -a` pass. Commit `chore: scaffold`.

### Phase 1 — Data ingestion
- Discover the latest O\*NET release (text format) and pin the version and SHA-256 in settings. Download to `data/raw/`.
- Parse Occupation Data, Task Statements and Task Ratings into the long-to-wide IM/FT/RT columns. Carry O\*NET's `Recommend Suppress`, `N` and `Date` fields.
- Missing ratings: flag them; impute within-occupation medians for weights; report the count.
- **Tests** run on a tiny synthetic fixture, so CI is offline:
  - `(onet_soc, task_id)` is unique;
  - the row count is within ±5% of the published count;
  - no null task text;
  - weights sum to 1 per occupation.
- `DATA_LICENSES.md`: O\*NET is CC BY 4.0 (to verify against the current release page). Use the required attribution string, and note the modifications made. Commit processed derivatives; do not commit the raw zip.
- **Exit:** the `onet_tasks.parquet` row count and column dictionary are printed. Commit `feat(data): ...`.

### Phase 2 — Rating engine + dev run
- **Prompts (v1).** Written from scratch. Each has:
  - a scale with behavioral anchors;
  - 3–4 worked examples written for this project;
  - a rubric prefix of at least 512 tokens, so it caches on Haiku 5.5.
- **Order randomization.** The ordinal scale appears ascending or descending, and the three V drivers are shuffled. A seed is derived from the replicate index.
- **Schemas.** `GrossExposure{g_share∈{0,.25,.5,.75,1}, g_mode, rationale≤25w}` and `VerificationBurden{detectability, consequence, ground_truth ∈1..4, v_share∈{0,.25,.5,.75}, rationale}`. The rationale word cap is checked again after parsing.
- **Client.**
  - Interactive calls use `messages.parse()`. Batch calls use `messages.batches` with the same `output_config.format`, and pydantic validates results on retrieval.
  - Errors are caught in a typed chain: 429/5xx/connection errors retry with backoff; 400 fails fast and is logged.
  - Stop reasons `refusal` and `max_tokens` are recorded as rating failures, never coerced into a value.
  - The provider abstraction is just a `Rater` protocol, so a second provider can be added later.
- **Cost estimator.**
  - Token counts come from `count_tokens` on the real prompts for 5 sample tasks, extrapolated.
  - It prints calls, input/cached/output tokens, and dollars, under two scenarios: expected (cache hits, batch) and worst case (no cache, sync).
  - **The worst case is what triggers the $5 confirm.**
- **Dev sample.**
  - 30 occupations, allocated proportionally across major SOC groups (2-digit, at least one per group where possible), then 10 tasks each.
  - The sample is seeded and saved to `data/processed/dev_sample.csv`.
- **Outputs.** `docs/dev_run_notes.md` covers:
  - the distributions of G, V, N and the drivers;
  - the mode×share crosstab;
  - 10 examples, including surprising ones;
  - the thinking A/B (A5);
  - any v2 prompt changes, each logged.
- **Exit:** stop for review of the dev notes before Phase 3.

### Phase 3 — Reliability + full run
- **Reliability subsample.** 10%, stratified by major SOC group × task type (about 1.9k tasks, to be confirmed after Phase 1). Each is rated k=3 on both rubrics, via batch.
- **Krippendorff's α (ordinal).** Implemented in-house, about 60 lines of NumPy, and tested against published worked examples. This avoids a license check on the `krippendorff` package. α is reported:
  - for `g_share`, `v_share` and each driver;
  - for `g_mode`, as nominal;
  - overall and by SOC group.
- **Instability flag.** A task is flagged when its replicate range is ≥ 2 ordinal steps, or its replicates disagree on `g_mode`.
- **Alternate model** (if configured): one pass over the subsample. Report cross-model α plus a bias check, i.e. the mean difference.
- **`docs/audit_sample.csv`.** 100 tasks stratified over G×V terciles, with blank `human_*` columns. `scripts/score_audit.py` computes human-vs-LLM α, quadratic-weighted κ, and a confusion table, and refuses to run on an unfilled file.
- **Full run.**
  - Estimate, then **confirm (always, per spec)**.
  - Submit as chunked batches of 5k, polling with backoff.
  - The run is idempotent: a re-run skips cached keys.
  - A final reconciliation report lists missing and failed keys.
- **Exit:** α table, coverage = 100% (or failures listed), commit.

### Phase 4 — Aggregation & topography
- **Task level.** N = G×(1−V) and gap = G−N. Also report the "mode-adjusted" view as a descriptive cut, not a new metric.
- **Occupation level.** The weighted mean (A7), with sensitivity columns: equal weights and core-only tasks. Bootstrap CIs over tasks.
- **OEWS (optional).** National May estimates. O\*NET-SOC 8-digit maps to SOC 6-digit; where several O\*NET occupations share a SOC code, employment is split equally (logged).
- **Topography.**
  - Embed with MiniLM (CPU, cached to `.cache/`). UMAP to 10D (n_neighbors≈30, min_dist=0) for HDBSCAN, and to 2D for display. `random_state` is fixed.
  - HDBSCAN uses min_cluster_size≈40 (tuned on DBCV and cluster count, and logged). The noise share is reported, not hidden.
  - Each cluster is labeled by the LLM from 15 tasks sampled with a seed; labels are cached.
- **Figures** (matplotlib, PNG+SVG; Plotly is used only in the app):
  1. G-vs-N scatter, with the 45° line;
  2. the top-25 occupations by gap;
  3. the cluster map colored by gap;
  4. the verification-driver distributions;
  5. the occupation rank shift from G to N (the thesis figure: "which work looks most affected changes");
  6. the reliability α forest plot.
- **Exit:** `make analyze` regenerates all of it from cache.

### Phase 5 — Explorer app
- `app/streamlit_app.py` reads only `data/processed/*.parquet`, so it needs no key. The five tabs follow the spec.
- Every occupation drill-down shows task rationales and the instability flag.
- `@st.cache_data`; the processed data bundle is expected to be under about 20 MB.
- **Smoke test:** the Streamlit `AppTest` runs each tab in pytest.

### Phase 6 — Write-up
- `methodology.md` (1.5–2.5k words), structured as:
  - motivation;
  - rubric design;
  - formula and assumptions (proportional verification, no learning, independence, the V≤0.75 floor);
  - reliability, weak spots included;
  - limitations;
  - future work.
- Literature is paraphrased and cited. Before writing, verify each citation (Eloundou et al. 2023; Felten, Raj & Seamans 2021/2023; Acemoglu & Autor 2011; Parasuraman & Manzey 2010 on complacency).
- README in the spec's order.

### Phase 7 — Polish & CI
- **GitHub Actions:** `uv sync` → `ruff check` → `pytest`, offline fixtures only.
- **Clean-checkout test:** `make analyze` on a clean checkout must reproduce the figure hashes, or a documented tolerance for UMAP.
- **IP sweep:** grep against a term list the owner supplies, plus generic patterns. Report every hit.
- **Final summary:** next steps.
- The repo stays private.

---

## 3. Cost model (Haiku 5.5, list price $0.10 in / $0.50 out per MTok)

Further pricing assumptions:
- Batch is −50%.
- Cache read is 0.1× input; a 5-minute cache write is 1.25×.
- Thinking is off.

Size assumptions (to re-measure with `count_tokens` in Phase 2):
- About 18.8k tasks.
- A rubric prefix of about 1,200 tokens, cached.
- About 100 task tokens and 120 output tokens per call.

| Run | Calls | Expected (batch+cache) | Worst case (sync, no cache) |
|---|---|---|---|
| Dev (300 × 2 rubrics) | 600 | ≈ $0.03 | ≈ $0.12 |
| Reliability (≈1.9k × 3 × 2) | ≈ 11.3k | ≈ $0.45 | ≈ $2.1 |
| Full (≈18.8k × 2) | ≈ 37.6k | ≈ $1.5 | ≈ $7.1 → **confirm** |
| Cluster labels (≈100) | ≈ 100 | < $0.05 | < $0.05 |
| *Option:* thinking on, full run | 37.6k | +≈ $3.8 | +≈ $7.5 |
| *Option:* alt model Sonnet 5.5 on subsample (1 pass × 2) | ≈ 3.8k | ≈ $5–7 → **confirm** | ≈ $14 |

The base path costs roughly **$2–3** in total. The two Confirm Rule triggers are the full run's worst case and any Sonnet-class alternate model.

---

## 4. Risks and methodological watch-points

1. **Construct validity.** An LLM rating what an LLM can do is a form of self-assessment. Mitigations: the alternate model, the human audit, and external validation (see §5).
2. **Weight/units mismatch.** G is a share of *task time*, but the weights are importance×frequency, not time shares. State this as an explicit assumption.
3. **The floor on N.** V ≤ 0.75 means the model can't represent tasks where using AI is net-negative. The field evidence includes measured slowdowns for experienced users.
4. **Reproducibility of UMAP/HDBSCAN.** Fixing the seed forces UMAP to run single-threaded, which is slower but deterministic.
5. **Network/key environment** (A3). This blocks Phases 1–4 in this container until it's resolved.
6. **Batch caching is best-effort.** Batched requests may miss the cache, which is why the worst-case column gates the confirm.

---

## 5. Open questions for the owner

1. **Branch (A1):** keep the assigned branch, or re-authorize direct-to-`main`?
2. **Environment (A3):** allow-list `onetcenter.org`, `bls.gov` and `huggingface.co` and set the key here, or run Phases 1+ in the Codespace?
3. **Palette:** a neutral, colorblind-safe palette (recommended for an independent project), or a personal palette?
4. **Scope add (recommended):** correlate occupation-level G with one public exposure index as external validity. It would need a license check first.
5. **Scope add (optional):** allow V > 1 (net-negative tasks) as a sensitivity variant.
6. **IP-sweep term list:** you supply it. It is kept out of the repo, e.g. in an untracked `.ipterms` file.
