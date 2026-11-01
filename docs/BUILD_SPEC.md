# BUILD SPEC — `ai-task-exposure`: Task-Level AI Exposure & Net Freed Time Explorer

> **To Claude Code:** Save this entire message as `docs/BUILD_SPEC.md` in a new repo, then begin Phase 0. Work through the phases in order. Follow the Operating Rules at all times.

---

## 1. Purpose

Build a portfolio-grade research repo. It estimates, for every O\*NET task statement, how much of the task's time a worker equipped with a large language model (LLM) could free up. It distinguishes **gross exposure** (time the AI could take on) from **net freed time** (what's left after the human spends time checking the AI's output). Results roll up to occupations. Tasks are clustered into a "topography of work." Everything is presented in an interactive Streamlit explorer with a short methodology write-up.

**Thesis the repo must make legible:** gross exposure overstates the time AI frees, because AI output has to be verified. Verification burden varies systematically by task (how detectable errors are, how costly they are, whether ground truth exists). Measuring net freed time changes which work looks most affected.

**Audience:** hiring managers and research leads evaluating applied AI research capability. The repo should read as rigorous research software, not a toy.

---

## 2. Operating Rules (apply throughout)

1. **Prototype mode.** Do substantial work per cycle.
   - Stop only at phase boundaries or when a Confirm Rule fires.
   - Don't stop for minor, self-invented checks. Make reasonable choices and log them in `docs/DECISIONS.md` (one line each: date, decision, rationale).
2. **Stopping-point summary.** At every stop, output:
   - (a) what was just completed;
   - (b) "Phase N of 7 complete";
   - (c) the phases remaining, with a one-line description each;
   - (d) anything needing my input.
3. **Confirm Rules.** Flag the action, ask "proceed?", and continue on my yes. These are not hard refusals. They apply to:
   - any LLM API run with estimated cost above **$5**. Show the estimate: calls, tokens, dollars, and the pricing assumption;
   - changing repo visibility from private, or publishing or deploying anywhere;
   - deleting files outside `data/interim/` or `.cache/`;
   - adding a dependency with a non-permissive license (anything other than MIT, BSD, Apache, ISC, or PSF).
4. **Git.**
   - I am the sole developer. Commit directly to `main`, with no PRs or branches unless I ask.
   - Commit at least once per phase, using conventional-commit messages.
   - Keep the repo **private**.
5. **Independence and IP hygiene (important).**
   - This is an independent project built only from public data, public literature, and first principles.
   - Do not reference any employer, company, internal tool, or internal terminology in code, comments, docs, or commit messages.
   - If I paste anything that looks like employer-internal material (internal names, file paths, proprietary prompts, internal data), stop and flag it before using it.
6. **Secrets.**
   - Read `ANTHROPIC_API_KEY` from the environment (I'll set it as a Codespaces secret).
   - Never commit keys. Add `.env` to `.gitignore`.
   - Add a pre-commit secret scan (`detect-secrets` or `gitleaks`).
7. **Reproducibility.**
   - Pin the O\*NET version, the model IDs, and the prompt versions.
   - Every output file records the config hash that produced it.

---

## 3. Stack

- Python 3.11+, managed with **uv** (`pyproject.toml`). Use `ruff` and `pytest`.
- Data: **DuckDB** and **Parquet**.
- LLM: the Anthropic API via a thin provider-agnostic client.
  - Default bulk model: `claude-haiku-5-5`, overridable in config.
  - Use structured outputs (tool use or a JSON schema) and prompt caching for the rubric.
  - Use the **Message Batches API** for large runs (it's cheaper).
- Embeddings: `sentence-transformers` (`all-MiniLM-L6-v2`), run locally on CPU.
- Clustering: UMAP + HDBSCAN.
- App: **Streamlit** + Plotly.
- Docs: Markdown. Figures are exported as PNG and SVG.

---

## 4. Repo Structure

```
ai-task-exposure/
├── README.md                  # thesis-first; key figure; how to run
├── LICENSE                    # MIT for code; data attribution in DATA_LICENSES.md
├── DATA_LICENSES.md
├── pyproject.toml
├── Makefile                   # make data | rate-dev | rate-full | analyze | app | test
├── config/settings.yaml       # O*NET version, model IDs, sample sizes, cost caps, seeds
├── prompts/
│   ├── gross_exposure_v1.md
│   ├── verification_burden_v1.md
│   └── cluster_label_v1.md
├── src/taskexposure/
│   ├── data/onet.py           # download, verify checksum, parse, normalize
│   ├── data/oews.py           # optional employment weights (Phase 4)
│   ├── llm/client.py          # provider abstraction, retries, batch submit/poll
│   ├── llm/cache.py           # DuckDB cache keyed by hash(model, prompt_version, task_id)
│   ├── rate/schemas.py        # pydantic output schemas
│   ├── rate/run.py            # sampling, cost estimation, run orchestration
│   ├── analysis/reliability.py
│   ├── analysis/aggregate.py
│   └── analysis/cluster.py
├── app/streamlit_app.py
├── data/{raw,interim,processed}/   # raw + interim gitignored; small processed outputs committed
├── tests/
└── docs/
    ├── BUILD_SPEC.md
    ├── DECISIONS.md
    ├── methodology.md
    └── figures/
```

---

## 5. Methodology (independent formulation)

**Unit of analysis:** O\*NET task statements, keyed by occupation code (O\*NET-SOC) and Task ID.

**Rubric A: gross exposure (G).** The LLM receives the occupation title and the task statement. It assumes a competent worker who has access to a current general-purpose LLM assistant with document and data tools, but no custom integrations. It returns:
- `g_share`: the share of the task's time the assistant could perform or substantially draft. Ordinal: 0, 0.25, 0.5, 0.75, or 1.0.
- `g_mode`: one of `none`, `assist` (the human does it, the AI helps), `draft` (the AI produces it, the human revises), or `automate` (the AI completes it, the human signs off).
- `rationale`: 25 words or fewer.

**Rubric B: verification burden (V).** Rated separately, in a separate call, so it isn't anchored on G. It returns 1–4 ordinal ratings on three drivers:
- `detectability`: how hard errors are to spot;
- `consequence`: the cost of an undetected error;
- `ground_truth`: whether a reference exists to check against.

It also returns `v_share`: the share of the gross freed time that must be reinvested in checking. Ordinal: 0, 0.25, 0.5, or 0.75.

**Net freed time:** `N = G × (1 − V)` at the task level.
- Report G, N, and the gap G − N.
- In `methodology.md`, discuss the model's assumptions: that verification is proportional to freed time; that there is no learning or speed effect; and that tasks are rated independently.
- Ground the framing in public literature on task-based exposure (e.g., Eloundou et al. 2023; Felten, Raj & Seamans; Acemoglu & Autor's task framework) and on verification and automation-complacency research. Paraphrase sources and write the rubric prompts from scratch, without copying any published rubric verbatim.

**Aggregation to occupations:** a weighted mean of task G and N.
- Weights come from O\*NET Task Ratings: importance × relative frequency, normalized within the occupation. Document how missing ratings are handled.
- Optionally, apply OEWS employment weights for economy-wide figures.

**Reliability:**
- On a stratified 10% subsample, rate each task with k=3 repeated calls, randomizing the order of options.
- If configured, add one alternate model.
- Report Krippendorff's alpha (ordinal) per rubric, plus a rating-instability flag per task.
- Export `docs/audit_sample.csv`: 100 tasks with blank human-rating columns that I'll fill in, plus a script that scores human-vs-LLM agreement once the file is filled.

**Topography:**
- Embed the task statements, reduce with UMAP to 2D for display and roughly 10D for clustering, and cluster with HDBSCAN.
- Have the LLM label each cluster from 15 sampled tasks.
- Compute mean G, N, and gap per cluster.

---

## 6. Phases

Agent-time estimates are rough. API runs add wall-clock wait time on top.

**Phase 0 — Scaffold & guardrails (~20 min)**
- Initialize the repo, install uv, and create the structure from Section 4.
- Set up ruff, pytest, and pre-commit (including the secret scan) and `.gitignore`.
- Create `settings.yaml` and stub `DECISIONS.md`.
- Check that `ANTHROPIC_API_KEY` is present without printing it.
- Commit.

**Phase 1 — Data ingestion (~45 min)**
- Download the latest O\*NET database release (text or Excel format), pin its version, and record its checksum.
- Parse Occupation Data, Task Statements, and Task Ratings into `data/processed/onet_tasks.parquet`. Include occupation code, title, task_id, task text, task type (core/supplemental), importance, and frequency.
- Write tests for row counts, key uniqueness, and null handling.
- Write `DATA_LICENSES.md`: verify and state O\*NET's license and its attribution requirement.

**Phase 2 — Rating engine + dev run (~60–75 min)**
- Write the rubric prompts (v1), the pydantic schemas, the client with retries, the cache, and the batch support.
- Build a **cost estimator** and a `--dry-run` flag.
- Draw a dev sample: 300 tasks across 30 occupations, stratified by major SOC group.
- Show the cost estimate, then confirm before running (Confirm Rule) if it exceeds $5.
- Run the sample and inspect the output distributions.
- Write `docs/dev_run_notes.md` with 10 example ratings, including surprising ones.
- Revise the prompts to v2 only if there are clear failures. Log each change in DECISIONS.

**Phase 3 — Reliability + full run (~45 min, plus batch wait)**
- Run the reliability subsample with k=3, compute alpha, and generate the audit CSV and its scoring script.
- Estimate the cost of the full run (one pass over all tasks, both rubrics) and **confirm before running**.
- Submit the full run as batches and poll. Resumable runs are mandatory: re-running must skip cached results.

**Phase 4 — Aggregation & topography (~60 min)**
- Compute occupation-level G, N, and gap.
- Pull optional OEWS weights if they are easy to fetch.
- Run the clustering and cluster labeling.
- Produce 4–6 publication-quality figures in `docs/figures/`:
  - the G-vs-N scatter;
  - the occupations with the largest gaps;
  - the cluster map colored by gap;
  - the distribution of verification drivers.

**Phase 5 — Explorer app (~60–90 min)**
- Build the Streamlit app with these tabs:
  1. **Overview:** headline findings and the key figure.
  2. **Occupations:** search; table of G, N, and gap; drill down to tasks and their rationales.
  3. **Topography:** an interactive UMAP map, filterable by cluster and gap.
  4. **Verification:** how the driver ratings relate to the gap.
  5. **Methodology & limitations.**
- It must run with `make app` from committed processed data alone, with no API key needed.

**Phase 6 — Write-up (~45 min)**
- `docs/methodology.md` (1,500–2,500 words): motivation, rubric design, the formula and its assumptions, reliability results, limitations, and future work (e.g., task-sequencing effects, learning curves, organizational adoption frictions).
- README sections, in this order:
  - a thesis paragraph and the key figure;
  - "What this shows";
  - quickstart;
  - repo map;
  - citation and licensing.

**Phase 7 — Polish & CI (~30 min)**
- Add a GitHub Actions workflow that runs lint and tests on push.
- Check that every figure regenerates from `make analyze`.
- Do a final IP-hygiene sweep: grep the whole repo for any employer or internal terms and report the findings.
- Give a final summary and a list of suggested next steps.
- Stay **private**. Deployment to Streamlit Community Cloud or Hugging Face Spaces happens only on my explicit go-ahead.

---

## 7. Definition of Done

- `make data && make rate-dev && make analyze && make app` works from a fresh Codespace. (`rate-full` is cached and optional for reviewers.)
- The README states the thesis in its first screen and shows the G-vs-N figure.
- Reliability statistics are reported honestly, including weak spots.
- No secrets, employer references, or raw third-party data beyond what the licenses permit.
- `DECISIONS.md` gives an auditable trail of the judgment calls made.
