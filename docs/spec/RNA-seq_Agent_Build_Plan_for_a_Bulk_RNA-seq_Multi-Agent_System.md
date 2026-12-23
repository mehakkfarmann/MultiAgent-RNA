# RNA-seq Agent: Build Plan for a Bulk RNA-seq Multi-Agent System

Prepared December 9, 2026. Based on a web and literature review; sources are listed at the end.

## Final decisions and action plan

Build one supervised workflow of six roles, start with the metadata audit, and keep a role as a separate agent only if it beats a single-agent baseline. Sections 0 to 10 below are the supporting detail.

### How each role is built

| Role | Built as | Own context? |
| --- | --- | --- |
| Agent 1 Query Refinement | LLM conversation step with schema-checked Question Card | No |
| Agent 2 Data and Metadata Audit | Deterministic validators; LLM only to ask and explain | No |
| Agent 3 Planning | Retrieval agent with a citation checker | Yes, for parallel literature search |
| Agent 4 Code and Test | Template assembler and sandbox runner; LLM only to adapt code | No |
| Agent 5 Methodology Writer | Generated from the Parameter Ledger; LLM only for prose | No |
| Agent 6 Verification | Deterministic checks plus an independent LLM reviewer | Yes, independent of Agent 4 |
| Agent 6 Results Writer | Numbers inserted by code; LLM writes the prose | No |

Only two roles run as separate agents, so token cost stays close to a single agent.

### Defaults to accept or change this week

| Decision | Recommended default |
| --- | --- |
| Version 1 entry point | Count matrix with DESeq2; add FASTQ through nf-core/rnaseq in Phase 3 |
| Organisms | Human and mouse |
| What the LLM sees | Metadata, summaries and plots only; no raw reads |
| Compute | Your server for full runs; downloadable bundle for users who run it themselves |
| Interface | Command line and notebooks for Phases 1 to 3; Streamlit for the pilot |

### First 30 days

- [ ] Week 1: write the metadata spec as a JSON Schema (required, recommended, conditional fields from Agent 2).
- [ ] Week 1: pick 5 golden datasets (airway, pasilla, and 3 GEO studies with published DE results) and run each by hand as the reference.
- [ ] Week 1: write the fault-injection script (swapped labels, missing condition, batch confounding, reversed contrast, wrong gene ID version, uncollapsed technical replicates, mislabeled sex, normalized-versus-raw counts).
- [ ] Week 1: create the repository, the Project State models and the event log.
- [ ] Weeks 2 to 3: build the Agent 2 validators, then the conversational gap-filling, then the nf-core samplesheet and contrasts export.
- [ ] Week 3: measure fault detection, false alarms and time to a clean metadata file on the golden datasets.
- [ ] Week 4: run the same faulty projects through a single general coding agent and record detection and time as the baseline.
- [ ] Week 4: go or no-go. Keep a separate role only if it beats the baseline on fault detection, user rating or cost; otherwise merge it into the main workflow.
- [ ] Then start Phase 2: supervisor skeleton, gates and Agent 1.

## 0. Summary and key recommendations

Your six-role design targets real failure points. My main recommendations for how to build it:

1. **Deterministic backbone, agentic edges.** Build the supervisor as an explicit state machine with durable state. Use LLMs for conversation, judgement, code adaptation and writing. Use plain code for validation, routing, execution, version capture and every number that appears in a report. Bulk RNA-seq is a well-structured, sequential workflow. One survey notes that single-agent controllers dominate such workflows because the hard part is reliable tool orchestration, and Anthropic reports that multi-agent systems shine on parallel, breadth-first work but are a weaker fit when agents depend heavily on each other. So use parallelism only where it fits (literature search in Agent 3, independent checks in Agent 6).
2. **DeepSeek's Super-agent is a different pattern from yours** (details in 1.1). Borrow its infrastructure ideas, not its goal of removing the human from the loop.
3. **Make parameter provenance a data structure.** A Parameter Ledger, written at the moment each choice is made, feeds Agents 4, 5 and 6. This directly solves your complaint that LLM tools choose parameters you cannot see.
4. **Verification must be independent and mostly deterministic.** The verifier should not share the coder's context, and numeric claims in the results text should be filled in from tables by code.
5. **Add a question-data fit gate** at the end of Agent 2. Some questions cannot be answered by the data that exists, and it is cheaper to find that out before planning.
6. **Build in a different order than the runtime order.** Start with the Metadata Audit agent: it is your highest-value component, it is largely deterministic, and it is useful on its own.

## 1. What the research found

### 1.1 DeepSeek Super-agent: what it is and is not

- Published October 31, 2026 by the DeepSeek Harness team, with a prototype open-sourced on GitHub (deepseek-ai/dsh-superagent-prototype). DeepSeek calls it a research prototype, not an official product.
- Motivation: a person can follow only about 3 to 5 active agent sessions, so session management and context sync should move from the human into the system layer, leaving people to set goals and accept results.
- Five elements: two-layer architecture, event-driven operation, asynchronous multi-channel interaction, separation of compute and storage, and an external Watchdog.
- The Router layer handles only high-level relations between tasks and dispatch. It does not decompose work inside a task. That differs from a typical Agent Team, where a lead tightly coordinates coupled steps.
- Reported results are preliminary, on synthetic workloads: half of tasks finished in 12.4 minutes and 95 percent in 15.7 minutes, at the cost of more tokens.
- Caveat: I verified this through news and tech-press summaries, not the original WeChat post or the repository code. Read the primary source before copying any design detail.

**What it means for you.** Your pipeline is a role pipeline inside one analysis, closer to an Agent Team than to a Super-agent. Borrow the external state store, the event log and a watchdog for stuck jobs. Later, a Router-style layer could manage many concurrent user projects. Do not borrow the goal of minimizing human involvement, because your design depends on approval gates.

### 1.2 Existing bioinformatics agents

- **BioMaster**: multi-agent framework for bioinformatics workflows. In RNA-seq differential expression the full system completed all runs end to end, while an ablated version failed before quantification in all trials.
- **CellAgent**: Planner, Executor and Evaluator roles for single-cell RNA-seq.
- **AutoBA**: autonomous agent for conventional multi-omic analyses.
- **SeqMate**: a single agent coordinating FASTQ to alignment, quantification, differential expression and a report.
- **PromptBio**: multi-agent platform with a human-in-the-loop design.

In my searches I did not find a system centered on query refinement, metadata auditing, parameter provenance and learning. That combination is your niche. Search again before committing, since this field moves quickly.

### 1.3 Engineering lessons

- Anthropic's multi-agent research system uses an orchestrator-worker pattern. Each subagent needs an objective, an output format, tool guidance and clear task boundaries. Vague delegation caused duplicated work. Agents also misjudge effort, so scaling rules were put into prompts. Multi-agent runs used about 15 times the tokens of a chat, so they only pay off for valuable tasks. They also relied on resumable state, checkpointing and full tracing.
- LangGraph documents the human-in-the-loop mechanics you need: an interrupt pauses a graph, saves state through a checkpointer, and waits indefinitely until resumed with the same thread ID.

### 1.4 Benchmarks (read with care)

- BixBench (early 2025) found frontier models of that time, GPT-4o and Claude 3.5 Sonnet, at roughly 17 percent accuracy on open-answer bioinformatics questions. Those models are old; newer ones are likely better.
- BixBench3 tests research-study-scale tasks. Agents scored about 0.36 on tasks under 100 GB versus 0.10 above 100 GB, and used on average 6.8 hours and about 43 dollars per task. The best-scoring agents used fewer tokens.
- Takeaway: executing long analyses correctly is still the hard part. That justifies your verification agent and the subset-first testing idea.

## 2. Architecture

### 2.1 Supervisor

The supervisor is a state machine (a graph), not a chatty LLM. It:

- reads Project State and chooses the next node;
- builds a task envelope for the agent (objective, input references, acceptance criteria, constraints, budget);
- enforces approval gates and routes failures (table in 2.4);
- enforces budgets (tokens, wall time, retries) and runs a watchdog for stalled jobs;
- never performs analysis itself. An LLM is used only to triage ambiguous failures.

### 2.2 Shared state (Project State)

One versioned, schema-validated object per project, backed by an append-only event log so any step can be replayed or audited.

| Section | Contents | Written by |
| --- | --- | --- |
| question\_card | refined question, comparisons, reference levels, thresholds, deliverables | Agent 1 |
| data\_manifest | files, checksums, formats, read counts | Agent 2 |
| metadata | versioned sample table, data dictionary, change log | Agent 2 (user edits via UI) |
| audit\_report | issues with severity, fit verdict | Agent 2 |
| plan and decision\_register | decisions, options, evidence, chosen option | Agent 3 |
| parameter\_ledger | every parameter: value, source, rationale, alternatives | Agent 4 (plus user choices) |
| run\_registry | code commit, container digests, input checksums, software versions, logs | Execution layer |
| verification\_report | check results with evidence | Agent 6 |
| artifacts | scripts, tables, figures, text drafts | all |
| approvals | gate, user, timestamp, what was shown | Supervisor |
| open\_issues, budget, learning\_log | blockers, spend, concepts shown | Supervisor |

Rules: agents receive a scoped view only (least context). They write only their own section, through validated tool calls. Nothing is passed as free text between agents when a schema exists.

### 2.3 Message contract

- **Task**: task\_id, agent, objective, input\_refs, acceptance\_criteria, constraints, budget.
- **Result**: status (ok, needs\_user, blocked, failed), artifact\_refs, issues (severity, code, evidence, suggested\_target\_agent), decisions made, confidence.

### 2.4 Gates and loop-backs

| Gate | User approves | Cannot proceed until |
| --- | --- | --- |
| G1 | Question Card and expected-output preview | question is testable |
| G2 | Metadata, design formula, fit verdict | no blocking audit issues remain |
| G3 | Analysis plan and key decisions | key decisions chosen or default accepted |
| G4 | Scripts, Parameter Ledger, subset-run results, full-run cost estimate | user confirms run location |
| G5 | Methods text and parameter understanding | text and ledger agree |
| G6 | Results, verification report, limitations | no unresolved verification failures |

| Failure | Routed to |
| --- | --- |
| Question unanswerable with this data | Agent 1 (reframe) or user (new data) |
| Metadata gap or confounded design | Agent 2, then user |
| Plan relies on missing resource (annotation, reference) | Agent 2 or Agent 3 |
| Code fails on subset | Agent 4 (max N repairs), then Agent 3 if the plan is infeasible, then user |
| Full run crashes or exceeds resources | Agent 4 resumes from checkpoint, else user |
| Verification check fails | the owning agent: wrong design or contrast to Agent 2 or 3, pipeline fault to Agent 4, writing error to Agent 6 |
| Retry or budget exhausted | human escalation with a summary of what was tried |

## 3. The six agents

### Agent 1: Query Refinement

- **Inputs**: free-text question, any study description or paper link.
- **Tasks**:
  - classify intent (two-group DE, multi-factor, time course, pathway-level, co-expression, isoform or splicing, QC only);
  - fill the Question Card with minimum questions per round, using tappable choices where possible;
  - restate the question as a testable sentence, for example: which genes differ between treated and control, controlling for donor;
  - show an expected-output preview (mock results table and plot) so the user can confirm this is what they need;
  - separate primary questions from exploratory ones;
  - flag mismatches between question and assay (for example isoform questions with 3-prime tag data).
- **Outputs**: question\_card.yaml (question, hypothesis, organism, tissue or cell type, each comparison with reference level and direction, known covariates, proposed thresholds labeled as defaults, wanted downstream analyses, audience such as thesis, paper or exploratory).
- **Gate G1**: user approves the card and the preview.

### Agent 2: Data and Metadata Audit

- **Inputs**: uploaded files (FASTQ, BAM, count matrix, metadata, annotation, reference), question card.
- **Tasks**:
  1. *Inventory and integrity*: checksums, readability, paired mates match, read counts, formats.
  2. *Metadata completeness* against a required-field spec informed by MINSEQE and the transcriptomics metadata guidance (table below). Missing items become questions to the user. The agent never invents values; unknown stays unknown and the user must acknowledge it.
  3. *Consistency*: sample IDs across metadata, filenames and count-matrix columns; duplicates; whitespace and case; factor levels; reference level.
  4. *Replicate structure*: biological versus technical versus pseudo-replicates, with a collapse plan for technical replicates.
  5. *Design checks*: condition-by-batch cross-tab, design-matrix rank, group sizes, paired or blocking factors. If condition is perfectly confounded with batch, say plainly that no statistical model can separate them.
  6. *Content sanity*: sex-gene expression versus reported sex, sample correlation and PCA outliers, integer counts versus already-normalized values, gene ID type and version suffixes, species match.
  7. *Question-data fit verdict*: can this data answer the approved question?
- **Outputs**: metadata\_clean.tsv with a data dictionary; samplesheet in the nf-core format; contrasts file (id, variable, reference, target, blocking); proposed design formula; audit\_report.md (blocking, warning, info); a short checklist the user can hand to their wet-lab team next time.
- **Gate G2**: user approves the corrected metadata and fit verdict.

| Level | Fields |
| --- | --- |
| Required | sample ID; FASTQ or count-column mapping; condition or group; biological replicate ID; technical-replicate group (or explicit none); organism and genome or annotation version; library layout (single or paired) and strandedness |
| Strongly recommended | batch variables (extraction date, library prep batch, sequencing run and lane); subject or donor for paired designs; tissue or cell type; sex, age; treatment, dose, time point; RNA integrity; library prep kit and poly-A or rRNA depletion |
| Conditional | cell line passage, genotype, sorting markers, spike-ins, anything that varies systematically in the experiment |

The nf-core differentialabundance pipeline expects a samplesheet whose sample IDs match the matrix columns and a contrasts file that references it, so producing exactly those files makes Agent 4's work simple.

### Agent 3: Planning

- **Inputs**: question card, clean metadata, data profile.
- **Tasks**:
  - start from a curated knowledge base (nf-core documentation, DESeq2, edgeR and limma vignettes, best-practice papers);
  - search for similar studies by design and question (Europe PMC, PubMed, GEO datasets with deposited methods) and extract how they handled QC, quantification, modelling and thresholds;
  - compare approaches and write a decision register: each decision lists options, evidence, recommendation, risk and reversibility;
  - propose sensitivity checks (for example an alternative model) for Agent 6;
  - estimate time and compute.
- **Citation rule**: cite only documents the agent actually retrieved. A tool must confirm the DOI or PMID resolves and that the claim appears in the text. Label evidence strength: official documentation, methods paper, similar study, or agent inference.
- **Outputs**: analysis\_plan.md, decision\_register.json.
- **Gate G3**: user chooses among options on key decisions; anything left defaults to the recommendation and is labeled as a default.

### Agent 4: Code Generation and Test

- **Inputs**: plan, decision register, clean metadata, data.
- **Tasks**:
  - assemble the pipeline from versioned, parameterized templates (nf-core/rnaseq for FASTQ to counts, R scripts for DESeq2 or edgeR, enrichment) and write adaptation code only where needed;
  - write params.yaml and a Parameter Ledger entry for every parameter, including defaults: value, source (user, plan, default or agent), rationale, alternatives, evidence;
  - run static checks (lint, dry-run, design matrix full rank, contrasts valid);
  - build a subset: for FASTQ, subsample reads for all samples; for count matrices, keep all samples and subset genes (random, high-variance and known controls) so the design and contrasts are actually exercised;
  - run the subset in a sandbox (container, no network, resource limits), record runtime and memory, extrapolate a full-run estimate;
  - repair failures in a bounded loop and log each repair.
- **Outputs**: pipeline bundle (scripts, container digest or lockfile, params.yaml, run command, README), parameter\_ledger.json, smoke\_test\_report, full-run estimate.
- **Gate G4**: user reviews the ledger and subset results, then chooses to run on your resources or download the bundle. A passing subset test shows the code runs, not that the analysis is right; say so in the UI.
- **Full run**: monitored by the watchdog, with checkpoint and resume (for example Nextflow resume).

### Agent 5: Methodology Writer

- **Inputs**: Parameter Ledger, run registry (software versions captured automatically), decision register, logs.
- **Tasks**:
  - write the methods as natural scientific prose, with every sentence linked to ledger or log entries;
  - state each parameter, why it was chosen, alternatives considered, and who chose it (you, plan, default or agent);
  - produce a full parameter table for supplements and a list of deviations between plan and actual run;
  - add optional plain-language explanation boxes for learners;
  - run an automated consistency check: parameters in the run equal parameters in the text.
- **Outputs**: methods draft (markdown or Word), parameter\_table.csv, deviations.md.
- **Gate G5**: user confirms the text and marks each agent-chosen parameter as understood or asks for more explanation.

### Agent 6: Results Writer and Verification

Verification runs first and is independent of Agent 4 (separate context, ideally a different prompt and model).

- **A. Pipeline sanity**: mapping and assignment rates, inferred versus declared strandedness, duplication, rRNA, contamination screen, library sizes.
- **B. Statistical sanity**: PCA and clustering against condition and batch, outliers, dispersion fit, p-value histogram, MA and volcano shape, number of DE genes versus power, **contrast direction test** (does the sign of log fold change match the raw normalized group means for sample genes), gene ID mapping.
- **C. Biological sanity**: positive controls (knockdown target goes down, known treatment markers, sex genes), correct background universe for enrichment.
- **D. Robustness**: concordance with a second method (edgeR or limma-voom), results with and without covariates, effect of LFC shrinkage, leave-one-out when n is small.

Each check returns pass, warn or fail with evidence and the threshold used. Failures loop to the owning agent.

Then writing: numbers, gene names and directions are inserted from result tables by code, not typed by the LLM. Every claim carries a pointer to a table or figure. Interpretation is labeled as hypothesis, and literature context uses retrieved sources only. The limitations section is generated from audit and verification warnings. A final claim audit parses every number and direction in the text and matches it to the tables.

- **Outputs**: results.md, figures, DE tables, verification\_report.md, limitations, README for the deliverable package.
- **Gate G6**: user approves results and the verification report.

## 4. End-to-end workflow

1. User asks a question. Agent 1 refines it and shows an expected-output preview. **G1**.
2. User uploads files. Agent 2 audits and asks for missing metadata. It re-runs after each fix. **G2**, including the fit verdict. If the data cannot answer the question, return to step 1 or ask for new data.
3. Agent 3 retrieves documentation and similar studies and drafts the plan and decision register. **G3**. If the plan needs something missing, return to step 2.
4. Agent 4 builds the pipeline and the ledger, runs the subset, and estimates the full run. On failure it repairs within its budget, else escalates. **G4**.
5. Full run on your resources or the user's own. The watchdog handles crashes and stalls, and the run resumes from checkpoints.
6. Agent 5 drafts methods from the ledger and registry. **G5**.
7. Agent 6 verifies, then writes results. Failures route back (see 2.4). **G6**.
8. Package delivered: scripts, environment, parameters, metadata, methods, results, verification report, and a learning summary.

## 5. Human in the loop and learning

- **Show reasons at the moment of choice.** Every agent-made decision appears as a card: what, why, alternatives, effect on results, one link to documentation. Cards land in the decision register, so nothing is reconstructed later.
- **Two modes.** Learner mode asks the user to choose first (predict, then reveal what the agent would pick). Expert mode shows defaults and asks only about high-risk decisions.
- **Persistent glossary and concept log.** The system tracks which concepts were shown (replicate types, size factors, dispersion, FDR, contrast coding) and does not repeat them unprompted.
- **Explain-back at G5.** For agent-chosen parameters, the user marks understood or asks for more, and the system can pose a one-question check.
- **Guard against rubber-stamping.** Gates show a short summary and the three riskiest items first. Gates for high-risk decisions need an explicit choice rather than a single approve button.
- **A learning summary** closes each project: the decisions made, the concepts met, and what to record in the wet lab next time.

## 6. Suggested tech stack

| Layer | Suggestion | Notes |
| --- | --- | --- |
| Orchestration | LangGraph (or a small custom state machine) | durable checkpoints and interrupts for gates |
| LLM access | model-agnostic wrapper (for example LiteLLM) | strongest model for planning and verification, cheaper ones for formatting; pin model versions |
| Tools | MCP servers or plain Python tools for Europe PMC, PubMed, GEO and SRA, Bioconductor docs | citation-verification tool is mandatory |
| Pipelines | Nextflow with nf-core/rnaseq and nf-core/differentialabundance, plus your own tested R templates | containers (Docker or Apptainer) |
| Statistics | R: DESeq2, edgeR, limma, tximport, fgsea or clusterProfiler | second method for robustness checks |
| Validation | Python with pydantic and pandera, JSON Schema, MultiQC, custom checkers | deterministic first |
| Execution | sandboxed containers, no network, resource limits | separate full-run queue |
| Backend | FastAPI, Postgres (state and event log), object storage such as MinIO, a job queue or Temporal for long jobs | self-hostable |
| Reports | Quarto or markdown to docx and PDF | numbers filled by code |
| Frontend | Streamlit or Gradio for the MVP, then a web app with a metadata editor | gates need a real review UI |
| Observability | Langfuse or LangSmith plus OpenTelemetry | trace every decision |
| Testing | pytest, an eval harness, CI regression on prompt or model changes | see section 8 |

**Data privacy.** Human or clinical data may not be shareable with external LLM APIs. Design so the LLM sees metadata, summaries and plots, not raw reads, and keep an option for a locally hosted model.

## 7. Phased roadmap

Durations are rough solo-developer estimates; adjust to your team.

| Phase | Weeks | Deliverable | Exit criterion |
| --- | --- | --- | --- |
| 0. Foundations | 2 to 3 | Schemas for Project State, Question Card, metadata spec, Parameter Ledger; 5 to 8 golden datasets; fault-injection generator | schemas reviewed by you; golden datasets run through a manual reference analysis |
| 1. Metadata Audit (standalone) | 3 to 4 | Agent 2 with validators, conversational gap filling, nf-core samplesheet and contrasts export | detects at least 90 percent of injected faults with few false alarms (tune the target) |
| 2. Supervisor skeleton | 2 to 3 | State machine, event log, gates, Agent 1, CLI or simple UI | a full dummy run with stub agents passes all gates and loop-backs |
| 3. Code and test | 4 to 6 | Agent 4: template library, ledger, subset runs. Start with count-matrix input and DESeq2, then FASTQ through nf-core | subset and full results agree on structure; ledger complete on every run |
| 4. Methods and Verification | 4 to 5 | Agents 5 and 6: ledger-to-text, checks A to D, claim audit | catches injected pipeline and contrast errors; methods match ledger 100 percent |
| 5. Planning | 3 to 5 | Agent 3: curated knowledge base first, then live literature retrieval with citation checks | 100 percent of citations resolve; experts rate plans acceptable |
| 6. Product and pilot | 4 to 6 | Review UI, learner and expert modes, pilot with 5 to 10 real users | users complete projects; learning measures improve (section 8) |
| 7. Hardening | ongoing | cost controls, model-update regression suite, docs, security review | stable cost per project; no unexplained regressions |

Why Agent 3 comes late: it is the most hallucination-prone and the least necessary for a first working loop. A curated plan template is enough until the rest works.

## 8. How to evaluate the system

**Test material**

- Golden datasets with known behaviour. Use well-studied public datasets (for example Bioconductor's airway for a paired design and pasilla for a batch-containing design) plus a few GEO studies with published DE results.
- Fault injection (mutation testing): programmatically corrupt good projects with swapped labels, missing condition column, perfect batch confounding, reversed contrast, wrong gene ID version, uncollapsed technical replicates, mislabeled sex, integer-versus-normalized mixups. Measure detection.

**Metrics by component**

| Component | Metrics |
| --- | --- |
| Agent 1 | Question Card completeness against an expert rubric; clarifying turns; user rating that the card matches what they meant |
| Agent 2 | Precision and recall on injected faults; time to a clean metadata file; user burden |
| Agent 3 | Citation validity (target 100 percent); expert-rated relevance; agreement with an expert's plan on key decisions |
| Agent 4 | Subset pass rate; repair count; subset-to-full concordance; ledger completeness checked automatically against code and logs |
| Agent 5 | Ledger-to-text consistency (automatic); expert-rated clarity and accuracy |
| Agent 6 | Detection rate and false-alarm rate on injected errors; numeric faithfulness of text to tables (target 100 percent) |
| End to end | DE-list agreement with an expert re-analysis (rank correlation, direction agreement, overlap at fixed cutoffs); reproducibility across repeated runs; time and cost per project |

**Comparisons**

- Baseline: a single general coding agent given the same inputs.
- Ablations: remove one agent at a time, as BioMaster did, to show what each contributes.
- Public benchmarks such as BixBench are useful context, but they are not RNA-seq-specific and were measured on older models, so build your own suite.

**Human study**

Recruit wet-lab users and learners. Compare outcomes with and without the system: errors found before analysis, questions answered correctly, and whether users can later explain each parameter in their own methods. The last measure tests your learning goal directly.

## 9. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Silent wrong parameters | Parameter Ledger required by design; unlisted parameters fail CI |
| Plausible but wrong results | Independent verification, injected-fault testing, second-method concordance |
| Hallucinated citations or invented numbers | Retrieval-only citations with resolver checks; numbers filled from tables by code; claim audit |
| Fabricated metadata | Agent may only ask or mark unknown; every edit logged and user-confirmed |
| Subset test gives false confidence | Label it a does-it-run test; add structural and known-control checks; compare subset and full outputs |
| Verifier shares the coder's blind spots | Separate context, different prompt, ideally a different model; deterministic checks first |
| Gate fatigue or rubber-stamping | Short summaries, riskiest items first, expert mode, explicit choices for high-risk decisions |
| Cost blow-up (multi-agent runs can use roughly 15 times chat tokens) | Budgets per agent, effort rules in prompts, use code instead of LLM where possible, cache retrievals |
| Non-determinism and model drift | Pin model versions; regression suite on every prompt or model change; store full traces |
| Template maintenance and tool drift | Version and test templates; pin containers; scheduled revalidation on golden datasets |
| Unsafe code execution | Sandbox, no network, least privilege, resource caps, no secrets in context |
| Data privacy | LLM sees metadata and summaries only; local-model option; access controls and audit log |
| Users treat output as publication-ready | Verification report and limitations always shipped; plain statement of what was and was not checked |
| Scope creep to many assays | Bulk RNA-seq only until the evaluation suite is stable |

## 10. Decisions I need from you

1. Entry points for version 1: counts matrix only, or FASTQ too?
2. Organisms and annotation sources to support first.
3. Can the LLM see sample-level data, or only metadata and summaries? This decides hosted versus local models.
4. Who runs the compute (your server, the user's, or both) and how many concurrent projects do you expect?
5. Interface for the pilot: web app, chat only, or command line plus notebooks?

## Sources

- DeepSeek Super-agent coverage: https://www.163.com/dy/article/LAL4AV4U0514R9OJ.html ; https://tech.sina.com.cn/csj/2026-11-01/doc-inixepty4335109.shtml ; https://thenextweb.com/news/deepseek-open-sources-super-agent-a-prototype-autonomous-coding-agent ; prototype repository: https://github.com/deepseek-ai/dsh-superagent-prototype
- BioMaster: https://pmc.ncbi.nlm.nih.gov/articles/PMC13494596/
- CellAgent: https://www.biorxiv.org/content/10.1101/2024.05.13.593861v1.full.pdf
- AutoBA: https://www.biorxiv.org/content/10.1101/2023.09.08.556814.full.pdf
- Agent survey mentioning SeqMate: https://academic.oup.com/bib/article/27/2/bbag110/8540361
- PromptBio: https://www.biorxiv.org/content/10.1101/2025.07.05.663295v1.full.pdf
- BixBench: https://arxiv.org/abs/2503.00096 ; BixBench3: https://arxiv.org/pdf/2608.25286
- Anthropic, How we built our multi-agent research system: https://www.anthropic.com/engineering/multi-agent-research-system
- LangGraph human-in-the-loop and persistence: https://docs.langchain.com/oss/python/langgraph/human-in-the-loop
- nf-core/differentialabundance usage: https://nf-co.re/differentialabundance/usage
- Metadata standards: MINSEQE overview https://zenodo.org/records/5706412 ; Ten simple rules for annotating sequencing experiments https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7535046/ ; transcriptomics metadata profile https://egonw.github.io/cookbook-dev/content/recipes/interoperability/transcriptomics-metadata.html
