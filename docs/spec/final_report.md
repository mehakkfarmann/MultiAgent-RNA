# Bulk RNA-seq metadata collection and validation
**Phase 7 technical report · Section 12 of the [project brief](../project_brief.md)**

[Independent review](independent_review.md) · [Change log for findings 01–20](#independent-review-change-log) · [Source limitations](#source-register-and-remaining-verification-limits)

## Cross-phase audit

### Contradictions, duplicates and missing requirements

| ID | Type | Finding and location |
|---|---|---|
| A1 | Architecture choice | [Brief, deliverable 8](../project_brief.md) requests a multi-agent design. [Phase 5](phase5_architecture.md) assigns language work to one agent and the other functions to code. |
| A2 | Ambiguity | [Phase 1](phase1_schema.md) requires a unique specimen key. [Phase 2](phase2_validation.md) permits repeated processing names. A filename, library, experimental unit and count column may each use a different identifier. |
| A3 | Apparent contradiction | [Phase 1](phase1_schema.md) makes `data_link` essential. [Phase 4](phase4_interactive_collection.md) accepts incomplete records. A missing mate can look like valid single-end input in [Phase 2](phase2_validation.md). |
| A4 | Apparent contradiction | [Phase 3](phase3_statistical_risks.md) starts without batch assignments. [Phase 4](phase4_interactive_collection.md) adds a hypothetical note and missing entries. [Phase 6](phase6_error_reporting.md) gives the same absence different severities across tasks. |
| A5 | Duplicates | Phases 1–6 repeat the four-mouse example, repeat-handling guidance, file checks and approval steps. Phases 2 and 6 use both pipeline behavior and task decisions as labels. |
| A6 | Merge risk | The source labels `ena` and `check` identify different ENA pages across Phases 1, 2, 4 and 5. The DESeq2 constructor has two labels. |
| A7 | Incomplete definitions | Phase 4 adds optional RNA integrity and depth observations. Phase 1 has one `batch` field for distinct processing stages. Phases 4–6 describe an uncertainty report without a common row template. |
| A8 | Missing acceptance criteria | Phases 1–6 specify behavior without a staged release plan, reproducible faulty inputs or measurable release gates. |

### Resolutions and open questions

| ID | Decision applied in this report | Basis |
|---|---|---|
| A1 | Retain the Phase 5 simplification as the baseline design. Section 10 also specifies a two-agent option for the literal multi-agent requirement, with one shared validator and no duplicated decision authority. | [Brief §12](../project_brief.md), [workflow patterns][workflow] |
| A2 | Use `sample_id` once per specimen in `samples.tsv`. Repeat it for linked read sets. Generate `sample` for the intended nf-core merge group. Use `count_column` for a documented header alias. Count `experimental_unit_id` values only after checking allocation, dependence and pool membership. | [Experimental units][units], [SRA][sra], [nf-core][nf], [DESeq2][de] |
| A3 | Allow incomplete drafts. Code builds `data_link` from evidence and asks only about unresolved mappings. Hold the affected paired export if a required mate is absent. Omit mate 2 only for confirmed single-end reads. | [SRA mates][fastq], [nf-core][nf], [W3C keys][table] |
| A4 | Keep the original fixture and hypothetical changes separate. Confirmed missing `batch` values block a requested adjusted fit. Whether batch and treatment coincide remains **unverified** until assignments are recovered. Section 11 gives separate decisions for read processing and descriptive analysis. | [DESeq2 constructor][src], [DESeq2 designs][de] |
| A5 | Define each field once in §§1–3 and each V rule once in §4. Use §3 as the baseline for subsequent scenarios. Treat “Tool stop” and “May run” as behavior, “Auto-correct” as an action and §11 as the sole severity and readiness vocabulary. | [W3C validation results][shacl], [provenance][prov] |
| A6 | Deduplicate references by URL. Distinguish [ENA sample registration][samples], [sample checklist guidance][check], [read manifests][ena] and the [DESeq2 constructor][src]. | Original documentation linked in this row |
| A7 | Keep quality and depth in supplementary observations, stage-specific batch membership in linked records and uncertainty in a separate report. See §§2 and 11. | [RIN method][rin], [read depth][depth], [SRA][sra], [provenance][prov] |
| A8 | Section 12 defines a validator-first roadmap, controlled changes to the baseline and pass criteria. These are proposed engineering targets. Test outcomes are **unverified**. | [Brief §12](../project_brief.md), [validation reports][shacl], [provenance][prov] |

**Open evidence gaps.** Real sample identity, batch membership and statistical power are **unverified** for any future study until its records and assumptions are supplied. Exact runtime behavior on malformed inputs, installed tool versions, BioMCP connectivity, user comprehension and the benefit of a second agent are **unverified**. Keep these questions open until tested. No empirical pass rates are claimed. [DESeq2][de] · [Power analysis][power] · [BioMCP server][server] · [Workflow evaluation][workflow]

**Precedence and migration.** This revision governs implementation where working phases differ. Preserve the input header, unit and original value. Map unit-bearing headers to stable names such as `dose` and `time_point` with units in the dictionary. Require an explicit conversion rule and retain the original scale. Preview and approve each selected file by name, including the uncertainty report. A known missing model input fails completeness, leaves fitting **not assessed**, and leaves confounding **unverified**. These are separate statements. [W3C metadata][meta] · [Provenance][prov] · [Review][review] · [DESeq2][de]

## How to use the report

The core decision is whether a **specific output or comparison** can proceed. The application first resolves specimen identity and data links, then checks the target format and assesses the proposed comparison. Researchers approve only the outputs they reviewed. [SRA relationships][sra] · [DESeq2 designs][de] · [Review pattern][review]

| Deliverable from the brief | Report location |
|---|---|
| 1. Scientifically justified schema | §§1–2, field definitions, acquisition and evidence |
| 2. Essential, optional and context-dependent fields | §§1–2, label on every field |
| 3. Formats and example templates | §3, working tables and downstream exports |
| 4. Automated validation | §4, V01–V18 |
| 5. Technical, biological and statistical failure points | §§5–7 |
| 6. Design and statistical suitability | §8, per-comparison assessment |
| 7. Interactive collection | §9, interview through confirmation |
| 8. Agent responsibilities and coordination | §10.1–10.2, baseline and multi-agent option |
| 9. MCP strategy | §10.3, optional retrieval and evidence checks |
| 10. Error classification and reporting | §11, severity, decision and report format |
| 11. Automatic correction versus human intervention | §§6, 10.4 and 11.5 |
| 12. Development and evaluation | §12, ordered implementation and acceptance tests |

## 1. Essential metadata fields

**Scope.** This proposal covers bulk RNA-seq from short-read FASTQ files or a gene count matrix. **Essential** means required for every sample in this project's core record. **Context-dependent** means required when the stated workflow, study design or archive applies. **Optional** means useful even when no such requirement applies. Field names and storage choices are local proposals unless explicitly attributed to a tool. The linked sources document the underlying concepts and external requirements.

**Acquisition methods** describe the proposed agent’s responsibilities. The linked sources identify the relevant records and tool conventions. The agent uses available evidence first. It asks for a missing biological fact only when the analysis or submission needs it. Optional values can remain blank.

**Users do not need to build a graph or enter `data_link`.** When a match is clear, the agent creates it automatically. Only if the available evidence is insufficient, ambiguous or conflicting does it leave the link unresolved and ask a specific question, such as “Which specimen does read set B belong to?” [SRA relationships][sra] · [nf-core read sets][nf] · [DESeq2 sample matching][de]

### Core record for every sample

The universal computational minimum is an identity and a way to associate it with data. For biological interpretation, this project also requires organism and source. Neither needs to be a literal column in every software input. [GEO sample descriptions][geo] · [SRA objects][sra] · [DESeq2 input][de]

| Field | Label | Acquisition method | Representation and purpose | Basis |
|---|---|---|---|---|
| `sample_id` | essential | Extract from sample records or generate a stable local ID for an identified specimen. Preserve original aliases. | Stable text key for one biological specimen or aliquot represented in the analysis. Give distinct specimens distinct IDs even when they come from one donor. | [SRA][sra], [DESeq2][de] |
| `data_link` | essential | **Agent-generated.** Match sample identifiers or documented aliases to read sets or count headers using the scoped evidence in §4.1. | The agent links each specimen to its files or analysis observations. A shared key can represent the link without an extra column. | [nf-core][nf], [DESeq2][de] |
| `organism` | essential | Extract from study metadata or retrieve from the linked sample record. | Scientific name, e.g. `Mus musculus`. Keep tissue and genotype separate so the taxon remains identifiable. | [GEO][geo], [ENA samples][samples] |
| `source` | essential | Derive from recorded specimen descriptors or retrieve the sample description. | Biological material of origin. Use the applicable structured fields below or a description such as whole organism. This is a logical field, not a second copy of the tissue name. | [GEO][geo], [BioSample attributes][bio] |

### Basic processing and count input

| Field | Label | Acquisition method | When needed and how to represent it | Basis |
|---|---|---|---|---|
| `sample` | context-dependent | Generate from the sample or library mapping for the intended processing unit. | Required in the nf-core/rnaseq 3.19.0 FASTQ CSV. Use the processing identifier, normally `sample_id`. Repeated values cause reads to be combined. | [nf-core][nf] |
| `fastq_1` | context-dependent | Discover files and identify the single read or first mate from the manifest or a documented, independently linked naming convention. | For FASTQ input, full path to the single read file or mate 1. This nf-core version accepts gzip-compressed `.fastq.gz` or `.fq.gz`. | [nf-core][nf] |
| `fastq_2` | context-dependent | Discover the matching second mate from the manifest or a documented file pairing scheme. | Include the header in the nf-core CSV. Supply mate 2 for paired-end reads and leave the cell empty for single-end reads. | [nf-core][nf] |
| `strandedness` | context-dependent | Extract from library records or request computational inference with `auto`. | Required in this nf-core sheet. Use `forward`, `reverse`, `unstranded` or `auto`. The last requests inference and does not describe a measured library property. | [nf-core][nf] |
| `library_layout` | context-dependent | Read run metadata or infer from documented file grouping. A lone R1 file does not establish single-end layout. | Record single-end or paired-end explicitly for archive descriptions or when file grouping alone is ambiguous. It is implicit in the four-column export. | [SRA][sra], [nf-core][nf] |
| `library_id`, `run_id` | context-dependent | Extract from facility records or retrieve from archive metadata. Generate local keys only for documented libraries and runs. | Use text keys to distinguish multiple preparations or sequencing runs and preserve their relationship to the specimen. Use archive accessions when available at the corresponding level. | [SRA][sra], [DESeq2][de] |
| `genome_build`, `annotation_release` | context-dependent | Extract from processing records, reference manifests or the selected reference package. | For reference-based processing, identify the assembly and annotation used. Store shared identifiers once with the analysis. For a custom genome alignment, identify the matching FASTA and GTF inputs. | [nf-core references][nf], [GEO protocols][geo] |
| `count_column` | context-dependent | Read the exact matrix header and associate it through `data_link`. | Retain the exact column name for each analysis observation. For direct DESeq2 matrix input, use unnormalized integer counts with features in rows and samples in columns. | [DESeq2][de] |

### Differential expression and advanced designs

For differential expression, collect the experimental unit and every variable in the planned model. A two-group comparison needs a group assignment. A continuous predictor can instead be the variable of interest. Store a shared design and comparison once per analysis. [DESeq2 designs and contrasts][de]

| Field | Label | Acquisition method | When needed and how to represent it | Basis |
|---|---|---|---|---|
| `experimental_unit_id` | context-dependent | Extract from the experimental design or ask which units were independently sampled or treated. | For biological replication, identify the independently treated or sampled unit, such as an animal or culture. Reuse `sample_id` if the relationship is one-to-one. | [Experimental units][units], [DESeq2][de] |
| `condition` | context-dependent | Read group assignments from study records or ask the researcher to identify the groups. | For group comparisons, use categorical levels such as `vehicle` and `drug`. Keep replicate numbers out of group names. | [DESeq2][de], [SRA][sra] |
| `design_formula`, `contrast` | context-dependent | Extract from the analysis plan or derive both from the stated model and comparison. Clarify any unspecified comparison direction. | For a planned DESeq2 comparison, record the model and effect of interest. For example, `~ condition` with `c("condition", "drug", "vehicle")` estimates drug relative to vehicle. Other tests can use a coefficient or reduced model. | [DESeq2][de] |
| `subject_id` | context-dependent | Extract from specimen-to-subject records or ask which samples came from the same subject. | For paired observations, repeat the subject key across distinct samples. A paired fixed-effect design can use `~ subject_id + condition`. | [DESeq2 paired samples][de] |
| `batch` | context-dependent | Extract from preparation logs or sequencing reports. Clarify undocumented batch assignments with the facility or researcher. | When processing spans batches, record the batch for each affected sample. Keep preparation and sequencing batches separate if distinct. For one modeled batch factor, use `~ batch + condition`. | [DESeq2 multifactor designs][de], [SRA][sra] |
| `time_point`, `dose` | context-dependent | Extract values and units from treatment or collection records, or ask the researcher. | For time courses or dose response, include units in the field dictionary to keep column names stable. Use numeric values for a linear trend or factor levels for distinct groups. A time-by-treatment design can use `~ condition * time_point`. | [DESeq2 time series and continuous covariates][de], [BioSample attributes][bio] |
| `genotype`, `disease_state`, `sex`, `age` | context-dependent | Extract each attribute from specimen records or retrieve it from linked repository metadata. | Record each relevant exposure, grouping factor or adjustment variable separately. Include age units. For a genotype-specific treatment effect, retain both genotype and condition. | [GEO][geo], [BioSample human package][human], [DESeq2 interactions][de] |

## 2. Optional and context-dependent metadata

These labels describe local analysis. For deposition, the selected archive template determines which additional values are required. For example, GEO requires a library name while ENA Webin-CLI lists the library name as optional. [GEO][geo] · [ENA reads][ena]

| Field | Label | Acquisition method | Content and reason to collect it | Basis |
|---|---|---|---|---|
| `tissue`, `cell_type`, `cell_line` | context-dependent | Extract from specimen descriptions or retrieve from the linked sample record. | Use applicable source descriptors for the core record. GEO requires at least one of these three for each sample. Keep a cell line name distinct from a cell type. | [GEO][geo] |
| `sample_title`, `library_name`, `molecule` | context-dependent | Read from the submission workbook or archive. Obtain missing library and molecule details from preparation records. | For GEO sequencing submission, supply a descriptive title, library name and extracted molecule alongside organism and raw file references. | [GEO][geo] |
| `library_strategy`, `library_source`, `library_selection` | context-dependent | Extract from library preparation records or retrieve the archive experiment description. | For archive read descriptions, distinguish the assay, source material and selection method. Use the destination's permitted values. | [ENA manifest][ena], [SRA][sra] |
| `platform`, `instrument_model` | context-dependent | Read the sequencing report or archive record. Keep any inferred mapping separate until tested. | Record sequencing technology and model for archive export or instrument-specific comparisons. ENA permits omitting PLATFORM when INSTRUMENT is supplied. Automatic derivation is **unverified**. | [ENA][ena], [SRA][sra] |
| `study_accession`, `sample_accession`, `experiment_accession`, `run_accession` | context-dependent | Extract assigned accessions from submission records or retrieve them from the archive. | For archived data, retain available identifiers at their own levels to trace files back to specimens. ENA also accepts study and sample aliases in read manifests. | [SRA][sra], [ENA][ena] |
| `collection_date`, `geo_loc_name` | context-dependent | Extract from collection records or retrieve from BioSample metadata. | Include when required by the applicable sample checklist or by the research question. Use the archive's accepted date precision and location vocabulary. | [ENA checklist guidance][check], [BioSample][human] |
| `biological_replicate` | optional | Read existing labels or generate display numbers within groups from documented independent units. | A display number within a group, useful for figures or laboratory cross-references. The experimental unit key carries identity across groups. | [SRA][sra], [DESeq2][de] |
| `lane` | optional | Extract from a facility manifest or an explicit lane token in a file name. | Preserve the sequencing lane when run and file keys already identify each read set. This helps trace split deliveries. | [nf-core multiple runs][nf] |
| `growth_protocol`, `treatment_protocol` | optional | Extract from laboratory protocols or retrieve the corresponding GEO entries. | Describe culture conditions and intervention timing for reuse. Store shared procedures once. Any treatment variable used in the comparison belongs in the structured design data. | [GEO protocols][geo], [DESeq2][de] |
| `extraction_protocol`, `library_protocol` | optional | Extract from preparation records, facility reports or GEO protocols. | For local reuse, record extraction method, library kit and preparation steps. Map these to the relevant protocol entries when preparing a GEO submission. | [GEO][geo], [SRA][sra] |
| `processing_steps`, `processed_file_description` | optional | Extract from workflow logs, accompanying file documentation or GEO processing records. | Document how the delivered measurements were generated and what their rows, columns and units mean. | [GEO processing metadata][geo] |

### Shared values, batch membership and optional observations

The 51 fields in the preceding tables and the measurement key `gene_id` in §3 make up the 52-field Phase 1 dictionary. For shared facts, record the applicable specimens and retain exceptions. Keep `batch` on the relevant preparation or sequencing record. For the single-batch-factor formula in §8, project only the selected stage into `colData` as `batch`. If a specimen spans multiple runs with different batch assignments, preserve the run-level values and hold any proposed one-value assignment until its scientific meaning is clear. [SRA hierarchy][sra] · [DESeq2 multifactor design][de] · [W3C provenance][prov]

**Extensions to the original dictionary.** The keys below are context-dependent. Obtain them from allocation logs, preparation records, manifests and the analysis plan. Generate local event keys only after the underlying event has been identified. [SRA][sra] · [Experimental units][units] · [W3C keys][table]

| Record and relationship | Representation and acquisition | Evidence |
|---|---|---|
| Allocation and membership | Per exposure record `allocation_level`, `experimental_unit_id`, any `parent_cluster_id`, `subject_id` and collection event. For each `pool_id` record one membership row per contributing unit and collection, retaining shared donors across pools. Unknown membership remains **unverified**. | [Allocation units][units], [RNA pooling study][pool] |
| Preparation and sequencing | A specimen may have several `extraction_id` values. Each `preparation_id` references the extraction or a documented pool, and each `library_id` its preparation. Link each stable `read_set_id` to one library, one run, the lane if known and one proposed processing group `sample`. Multiple read sets may share a run or lane. | [SRA experiments][sra], [nf-core grouping][nf] |
| Analysis observation | Within a matrix each `count_column` maps to exactly one `observation_id`. Record all contributing processing groups, specimens and units in linked rows. A specimen may contribute several observations. Never count these as independent by default. | [DESeq2 matching][de], [Experimental units][units] |
| Measurement | Use `event_type` and `event_id` to identify the extraction, library, run or observation measured. Retain the report location with each value. | [RIN][rin], [Provenance][prov] |

For optional observations use a separate long table. The four measurement columns are **optional** for the core record. Extract these values from the linked quality or facility report, retaining the source. Each observation needs an event key and specimen mapping, metric, value and the applicable unit or scale to be interpretable. [RIN study][rin] · [Depth study][depth] · [W3C tabular metadata][meta]

```tsv
event_type	event_id	sample_id	metric	value	unit	method
extraction	E01	S01	RIN	8.1	RIN scale	electropherogram
run	R01	S01	observed_depth	20000000	read pairs	facility report
```

These synthetic values illustrate storage only. `sample_id` retains its essential role as the specimen key. The supplementary columns `metric`, `value`, `unit` and `method` do not set eligibility thresholds. [RIN method][rin] · [Read-depth study][depth]

## 3. Metadata file formats and structure

### Recommended working files and exports

| Format | Use | Basis |
|---|---|---|
| TSV | Keep a header and one row per biological sample in `samples.tsv`. Use separate columns for independent variables. Keep a separate read table when a specimen has multiple files or libraries. | [ENA tabular templates][samples], [SRA relationships][sra], [DESeq2][de] |
| CSV | Export `samplesheet.csv` for nf-core/rnaseq 3.19.0. Each row describes one single-end file or one mate pair. | [nf-core][nf] |
| Excel (.xlsx) | Use GEO's current sequencing workbook for submission, preserving its `Metadata` worksheet and template structure. A generic TSV or CSV cannot be uploaded in its place. | [GEO][geo] |
| JSON or text manifest | For ENA Webin-CLI read submission, use its documented JSON objects or field-per-line text format. JSON can represent multiple file objects per submission. | [ENA][ena] |
| R data frame | Build DESeq2 `colData` with verified count column names as row names and the specimen mapping retained, ordered exactly like the count columns. Use factors for groups and numeric columns for quantitative predictors. | [DESeq2][de] |

Use [NCBI BioSample attribute definitions][bio] and the applicable [ENA checklist][check] for biological terms. Preserve the [SRA study, sample, experiment and run relationships][sra] when converting between files. One library can have multiple runs, and an experiment accession identifies a particular sequencing configuration. Keep the local library key separate from that accession. These examples illustrate local records and a pipeline export. Archive submissions use the destination templates linked above.

### Worked example

The following synthetic files describe four independent mouse liver samples with one library each. The first library was sequenced twice. Paths are illustrative. The examples use the [SRA object model][sra], [nf-core FASTQ layout][nf] and [DESeq2 count conventions][de].

**`samples.tsv`** holds biological identities and design variables. Here each animal contributes one specimen, so `sample_id` also identifies the experimental unit. [SRA][sra] · [DESeq2][de]

```tsv
sample_id	organism	tissue	condition	biological_replicate
S01	Mus musculus	liver	vehicle	1
S02	Mus musculus	liver	vehicle	2
S03	Mus musculus	liver	drug	1
S04	Mus musculus	liver	drug	2
```

**`reads.tsv`** is generated by the agent from the sample and sequencing records. It connects each read set to its library and specimen. The two S01 rows describe technical repeats of L01. [SRA][sra] · [DESeq2 technical replicates][de]

```tsv
read_set_id	extraction_id	preparation_id	sample	sample_id	library_id	run_id	fastq_1	fastq_2	strandedness
RS01	E01	P01	S01	S01	L01	R01	/data/A_R1.fastq.gz	/data/A_R2.fastq.gz	reverse
RS02	E01	P01	S01	S01	L01	R02	/data/B_R1.fastq.gz	/data/B_R2.fastq.gz	reverse
RS03	E02	P02	S02	S02	L02	R03	/data/C_R1.fastq.gz	/data/C_R2.fastq.gz	reverse
RS04	E03	P03	S03	S03	L03	R04	/data/D_R1.fastq.gz	/data/D_R2.fastq.gz	reverse
RS05	E04	P04	S04	S04	L04	R05	/data/E_R1.fastq.gz	/data/E_R2.fastq.gz	reverse
```

**`samplesheet.csv`** exports the same read sets. Here each processing group has compatible layout, protocol, orientation and reference. Repeating S01 directs nf-core to concatenate those reads. If separate libraries need separate outputs, assign distinct processing IDs and retain their sample mapping in the read table. [nf-core multiple runs][nf] · [SRA][sra]

```csv
sample,fastq_1,fastq_2,strandedness
S01,/data/A_R1.fastq.gz,/data/A_R2.fastq.gz,reverse
S01,/data/B_R1.fastq.gz,/data/B_R2.fastq.gz,reverse
S02,/data/C_R1.fastq.gz,/data/C_R2.fastq.gz,reverse
S03,/data/D_R1.fastq.gz,/data/D_R2.fastq.gz,reverse
S04,/data/E_R1.fastq.gz,/data/E_R2.fastq.gz,reverse
```

**`counts.tsv`** illustrates the separate measurement matrix. The first column contains feature row names. The four sample headers implement the data link to the four rows in `samples.tsv`. S01 appears once after combining its sequencing runs. [DESeq2 matrix input and technical replicates][de]

```tsv
gene_id	S01	S02	S03	S04
GeneA	140	158	292	310
GeneB	81	93	77	89
```

Here `gene_id` is **context-dependent** and identifies a feature when importing a labeled count matrix. The agent extracts it from the feature identifier column or matrix row names. It belongs to the measurement table, outside the sample schema. [DESeq2][de]

## 4. Metadata validation rules

Apply the [Phase 1 field labels and acquisition methods](phase1_schema.md) to the selected task. A required fact can come from linked records, shared study metadata or a supported inference. Users do not need to enter every value or build a graph. The agent generates `data_link` and asks about a specific unresolved association only after checking available evidence. [SRA data relationships][sra] · [W3C tabular keys][table] · [DESeq2 sample matching][de]

The checks and actions below are **proposed project rules**. Citations identify the underlying data relationships, formats or tool behavior. Specific thresholds, hold policies and test fixtures are local proposals. Section 6 distinguishes documented software failures from decisions to hold an export. **unverified** identifies a claim the available evidence cannot establish. These are documentation-based findings. No pipeline was executed.

### Which checks apply?

| Target | Required scope | Basis |
|---|---|---|
| Core record | Resolve `sample_id`, `organism`, biological `source` and an agent-generated `data_link` for every included sample. A missing core fact leaves the project record incomplete even if a tool can run. | [Phase 1](phase1_schema.md), [GEO][geo], [SRA][sra] |
| FASTQ processing | Apply read, library and reference checks for the selected processing mode. This document uses the nf-core/rnaseq **3.19.0** short-read FASTQ interface. | [nf-core usage][nf] |
| Direct count matrix | Apply sample-to-column and count checks. For a planned comparison, also check the design fields. FASTQ paths are unnecessary for this entry point. | [DESeq2 inputs][de], [constructor source][src] |
| Repository export | Apply the selected repository's current template and checklist in addition to the core record. An optional local field may become mandatory for that submission. | [GEO][geo], [ENA samples][samples], [ENA reads][ena] |

### Records, values and identity

| Rule | How to check | What to report or do | Basis |
|---|---|---|---|
| V01 · Table structure | Parse using the declared delimiter and quoting rules. Check header names, column counts and the intended worksheet. Preserve original text for identifiers. | Report the first malformed row, ambiguous duplicate header or unexpected sheet. A quoted comma inside a value is valid CSV. | [W3C tabular model][table], [CSV specification][csv], [GEO][geo] |
| V02 · Required values | Reconcile scoped inventory totals under §4.1. Resolve shared and sample-specific values before checking completeness. Distinguish absent columns, empty cells and declared missing-value tokens from real values such as dose zero. | Name the missing fact and the target that needs it. Leave unused optional fields blank. Preserve an explicit unknown as unresolved when a real value is needed. | [Phase 1](phase1_schema.md), [W3C metadata][meta], [GEO null values][geo] |
| V03 · Types and units | Read IDs as text, retaining leading zeros. Parse numeric age, dose and elapsed time with units when modeled quantitatively. Check dates at the precision accepted by the destination. | Flag lost ID precision, nonnumeric measurements, missing units or impossible dates. Keep categorical time labels when the study defines a factor. | [W3C datatypes][meta], [BioSample human attributes][human], [DESeq2][de] |
| V04 · Unique identities | Require one core row per `sample_id`. Check exact duplicates and collisions after any proposed conversion, including nf-core's space-to-underscore conversion. | Distinguish duplicate records from different specimens sharing a label. Flag `A 1` and `A_1` before export. Repeated keys in the read table can be legitimate. | [W3C keys][table], [nf-core samples][nf] |
| V05 · Naming and aliases | Compare raw IDs across tables, facility manifests and archive records. Treat differences in case, punctuation, padding or prefixes as candidate matches only. | Apply a documented, unambiguous alias. Report competing matches or conflicting identifiers. Preserve both the original ID and local key. | [SRA][sra], [W3C keys][table], [W3C provenance][prov] |
| V06 · Automatic data links | For each selected sample, resolve its read sets through specimen, library and run records or its verified observation mapping. Check the reverse mapping from each selected file or column back to a unique intended observation or documented contribution set. | Generate links for supported matches. Report orphaned data, missing targets, duplicated file assignments and ambiguous mappings. A filename need not contain the sample ID. Never use row position alone. | [SRA][sra], [nf-core custom names][nf], [DESeq2][de] |
| V07 · Sample descriptors | Compare organism, tissue, cell line, cell type, genotype, disease state, sex and age with linked specimen records where applicable. Check terms against the selected package or study dictionary. | Flag conflicting values for the same specimen or an invalid controlled term. Keep distinct descriptors separate. For GEO require at least one of tissue, cell line or cell type. | [GEO][geo], [BioSample][bio], [ENA checklists][samples] |

### Conditions, replication and collection

| Rule | How to check | What to report or do | Basis |
|---|---|---|---|
| V08 · Groups and comparisons | Compare `condition` with the recorded allocation and allowed levels. For a named comparison, find both requested groups and check numerator and denominator against the stated question. | Flag blank, unknown or contradictory labels, an absent comparator or reversed direction. Require a control only when the intended comparison uses one. | [DESeq2 factors and contrasts][de], [GEO treatment metadata][geo] |
| V09 · Within-group consistency | Compare only attributes the protocol declares fixed within a group, such as dose and time for a specified treatment arm. Compare units before judging equality. | Report the expected value, differing samples and observed values. Preserve planned variation such as two time points within a treatment or different donors in one group. | [DESeq2 multifactor and time designs][de], [GEO protocols][geo] |
| V10 · Biological replicates | Compare `experimental_unit_id`, `subject_id` and any `biological_replicate` labels with the sampling plan. Check allocation, clusters, pool overlap and informative pairs under §8.1. Check replicate numbering within its declared scope. | Flag two labels claiming independence for one unit, or a reused label for different units where unique labels were intended. Repeated subject IDs can represent paired observations. | [Allocation units][units], [DESeq2 paired samples][de] |
| V11 · Technical repeats | Trace each run and lane to its library and specimen. Compare repeated library IDs with condition and unit assignments. | Flag a resequenced library counted as another biological unit, duplicate read sets, or a library linked to incompatible specimens. Preserve distinct preparations from one specimen separately until their intended grouping is known. | [SRA experiment model][sra], [DESeq2 technical replicates][de], [nf-core repeated runs][nf] |
| V12 · Batch and collection | Compare preparation and sequencing records with `batch`, collection date, location, time point, growth and treatment protocols. Check each against its own event and expected schedule. | Flag missing batch assignments when multiple batches are documented, conflicting collection details or a protocol mismatch. A lane alone cannot establish a preparation batch. | [SRA][sra], [BioSample][human], [GEO][geo], [DESeq2 batch terms][de] |
| V13 · Model inputs and estimability | Resolve each variable in `design_formula` to a sample column. Check for missing entries and confirm whether numeric-looking codes are factors or measurements. Apply §8.1–8.2 to test independent support, joint rank, residual information, contrast estimability and nested models in the configured engine. | Identify the missing column, sample, level or ambiguous encoding. Do not infer the research question from alphabetical order. | [DESeq2 design and results][de], [DESeq2 implementation][src] |

### Sequencing, processed data and repository records

| Rule | How to check | What to report or do | Basis |
|---|---|---|---|
| V14 · Files and mates | Resolve paths from the execution environment. Check readability, gzip content and supported extensions. Compare `fastq_1` and `fastq_2` with declared layout and run. Apply storage and pairing checks in §4.2. | Distinguish a missing path, denied access, corrupt file, repeated mate, unmatched read or wrong run. One file alone does not prove single-end layout. | [nf-core input and linting][nf], [SRA paired FASTQ][fastq], [Nextflow paths][next] |
| V15 · Library and instrument | Compare molecule, extraction and library protocols, strategy, source, selection, platform, instrument, layout and strandedness with facility or experiment records. Apply §4.2 merge and strand checks. Check permitted values for the selected export. | Report missing required preparation details, invalid terms or contradictory instrument and library descriptions. Keep `auto` separate from measured strand orientation. | [SRA][sra], [ENA reads][ena], [GEO][geo], [nf-core][nf] |
| V16 · References and processing | For the chosen workflow, compare organism, assembly and annotation release with documented reference inputs or index provenance. Compare processing steps and processed-file description with the delivered measurement type. | Flag incompatible or unidentified references and discrepancies such as a file described as counts but labeled TPM. Do not require a genomic FASTA for every processing mode. | [nf-core reference options][nf], [GEO protocols][geo], [DESeq2][de] |
| V17 · Count matrix | Identify the feature column, e.g. `gene_id`, separately from samples. For direct DESeq2 input check raw, nonnegative integer counts, no missing values, and at least one nonzero count in the matrix. Apply §4.3 provenance, identifier, normalization and intact-column checks before accepting order. | Report invalid cells, missing or extra samples, ambiguous headers or ordering differences. Integer appearance alone cannot establish raw-count provenance. Apply the documented importer separately for transcript quantifications. | [DESeq2 input routes][de], [constructor source][src] |
| V18 · Archive identity and submission | Apply both the release and destination gates in §4.4. Trace study, sample, experiment and run accessions at their respective levels. Check GEO sample titles, unique library names, organism, molecule, source descriptors and raw files, or the selected ENA checklist and manifest. | Report an accession pointing to another specimen, missing mandatory attributes, duplicate GEO library names or a template mismatch. Local IDs need not be public accessions. | [SRA objects][sra], [GEO validation][geo], [ENA samples][samples], [ENA reads][ena] |

### 4.1 Identity, inventory and rule ownership

**V02 inventory.** For each study, selected subset and entity type (specimens, independent units, libraries, runs), record the expected total, its source, whether exclusions are already reflected and the IDs excluded with reasons. Compare distinct retained keys to the corresponding expected total after applying each exclusion once. A mismatch holds the affected completeness claim even when all supplied rows link. An unknown expected total leaves inventory completeness **unverified**. Never manufacture rows. [SRA objects][sra] · [W3C keys][table]

**V04–V06 evidence.** Scope keys by study, delivery and entity. Prefer documented accession relationships or a traceable facility manifest. Accept a documented alias or naming rule only when it maps uniquely at the intended level and agrees with all other records. A lone filename or an inferred leading zero is a candidate only. A conflict overrides automatic matching. Require a bijection for selected matrix observations, while permitting documented one-to-many runs. V04 holds the colliding proposal. Only with independent identity evidence may code build a collision-free derivative, rerun checks and seek approval for its new revision. [SRA][sra] · [W3C keys][table] · [Provenance][prov] · [nf-core][nf]

**One root per defect.** V01 owns malformed structure, V04 key collisions, V05 aliases, V06 membership or reused physical files, V11 compatibility of proposed repeat groups, V14 file storage and mate integrity, V15 library declarations and strand QC and V17 matrix content and order. V02 owns absence, V08 allocation, V12 batch evidence, V13 model consequences and V18 destination rules. Attach dependent impacts to the original finding. Suspend checks whose inputs are unresolved. [W3C validation reports][shacl] · [Provenance][prov]

### 4.2 Read and merge contract · V11, V14, V15

Record storage as single, split mates or interleaved separately from `library_layout`. Validate decompression, record structure, sequence and quality lengths, complete pairs, equal mate counts, normalized read names, roles and ordering. Preserve raw names. For interleaving check alternating mates. The SRA accepts interleaving. For the split-file nf-core profile hold until a validated split preserves every read and mate relationship. A lone R1 never establishes single-end layout. [SRA formats][fastq] · [nf-core inputs][nf]

Merge only documented repeats with compatible layout, protocol, strand interpretation and reference. Hold mixed or incompatible processing groups. Keep declared orientation, the requested `strandedness` option, inferred orientation and QC status separate. After `auto`, undetermined or conflicting evidence holds strand-dependent interpretation pending protocol and QC review. Do not substitute `unstranded`. This is a project gate, not a claim of automatic pipeline termination. [nf-core prediction and MultiQC][nf] · [DESeq2 repeats][de]

### 4.3 Matrix and processing contract · V16–V17

Capture transformation, batch-adjustment method, covariates preserved, original count availability and normalization settings from processing records. Keep adjusted visualization data outside direct raw-count inference. Hold unknown or incompatible inputs. Prefer original compatible counts with estimable batch terms. Precorrection cannot restore an aliased effect. [Nygaard et al.][ny] · [DESeq2 inputs][de]

Require nonempty unique feature keys or an explicitly reviewed resolution, finite nonnegative integer direct counts and positive totals per sample. Hold duplicate features before package renaming. Under standard DESeq2 ratio estimation without supplied factors, a zero in every gene across at least one sample prevents calculating the usual geometric means. Hold this method, preserving the counts. Review alternatives such as `poscounts` and recheck positive finite factors before release. No silent change of method. [Constructor][raw] · [Size-factor code][rawcore]

For a trusted original, retain each observation's ordered feature/value pairs or their fingerprint independently of the editable header. Compare by observation key. Reorder only metadata or **intact** data columns including labels. Hold contradictions. Without an independent reference, a header-only swap can evade matching. Record identity as **unverified** and hold identity-dependent claims when required evidence is absent. [DESeq2 correspondence][de] · [Provenance][prov] · [Sample misannotation][swap]

### 4.4 Public release and destination profiles · V18

**Human data gate.** Require documented authority and eligibility for the specific public destination and selected records. Have the responsible custodian review consent restrictions, direct identifiers and potentially identifying combinations of dates, locations and specimen labels. Minimize released fields. Hold restricted or unclear public exports even when the template passes. Refer sensitive cases for controlled-access review such as dbGaP where applicable. Continue only independently authorized local tasks. Lookup approval and file confirmation cannot establish release rights. Actual eligibility is **unverified** until documented. [NCBI Human package warning][human] · [GEO submission][geoseq]

Bind each export to the template version or retrieval date and fingerprint, checklist, validator build, allowed terms, cardinalities and null policy. Map each destination field to a record or a targeted follow-up. Keep absent values unresolved unless the destination permits a specific null reason. Hold unsupported versions or untested required mappings. [GEO validator][geo] · [ENA samples][samples] · [INSDC][missing]

| Destination and scope | Profile requirements and source of values | Basis |
|---|---|---|
| GEO study and protocols | One STUDY and one PROTOCOLS section. Obtain title, summary and experimental design from the investigator. Map extraction and library construction, processing description, build and processed-file format/content from protocol and analysis records. Retain applicable growth and treatment details. | [GEO mandatory information][geo] |
| GEO samples and files | One SAMPLES section. For each entry require unique library name, title, organism, source descriptor, strategy, molecule, layout, instrument and unique raw filenames. Use template terms. Include processed data covering the samples. For paired input include one PAIRED-END EXPERIMENTS section with **exactly one complete row per paired destination run and library**, at most four files in that row. Each file must occur once there and also in SAMPLES for the matching library. | [GEO sample and pairing checks][geo] |
| ENA sample and reads | Apply each sample's chosen checklist. For each read manifest map STUDY and SAMPLE to registered aliases or accessions, NAME to a unique experiment name, and library strategy, source, selection and instrument to facility records. PLATFORM can be omitted with INSTRUMENT. LIBRARY_NAME and paired INSERT_SIZE are described as optional. Obtain insert size from the facility if supplied. Map each FASTQ entry to its read set. Exact acceptance by the selected Webin-CLI build is **unverified**. | [ENA checklist][samples], [Webin-CLI fields][ena] |

**V18 paired FASTQ row construction.** First map every internal `read_set_id` to the documented destination run and library within the study. Keep the identifiers in the mapping record. The GEO worksheet uses numbered `file name 1` through `file name 4` columns. A delivery, lane or read-set boundary does not establish a separate destination run. Hold the GEO export if the mapping or file roles are ambiguous or unsupported by the selected template. [GEO paired-end validation][geo] · [SRA run relationships][sra]

**Check both directions.** Each row must belong to one sample, library and run. For each expected paired run and library, require exactly one row whose filenames match the complete manifest across all its read sets. Check for duplicate names before comparing sets. Reject missing or extra files, single-end files, files absent from the matching SAMPLES raw-file entries and files repeated across rows. Even if every row looks complete in isolation, splitting one run across rows fails V18. If the combined run has more than four files, hold export for review without trimming, inventing runs or splitting rows. [GEO validation, `paired_end_section_incomplete_set` and `paired_end_section_column_limit`][geo]

In §3, L01 produces two rows because A and B belong to different runs, R01 and R02. Their shared nf-core processing group does not change this mapping. [GEO paired-end validation][geo] · [nf-core multiple runs][nf]

```tsv
file name 1	file name 2
A_R1.fastq.gz	A_R2.fastq.gz
B_R1.fastq.gz	B_R2.fastq.gz
```

Bind each mapping to the exact destination profile in the source register. A local row check can pass while submission readiness remains **unverified**. Hold release if the validator or template binding is missing or stale. [GEO template checks][geo] · [ENA checklists][samples] · [Webin-CLI][ena]

## 5. Potential failure points and their causes

For each finding, give the affected task, rule, sample and source location, observed and expected values, evidence, consequence and next action. Keep the original records and record any derived value separately. Label a suspected cause **unverified** until evidence establishes it. A consistent set of files cannot by itself establish that a physical specimen was labeled correctly. [W3C provenance][prov] · [W3C tabular validation][table] · [SRA records][sra]

| Category and possible cause | Signal and evidence to compare | What the agent reports | Basis |
|---|---|---|---|
| Incomplete records — laboratory information omitted during transcription | V02, V07, V15. Compare an empty sample field with the shared protocol, laboratory sheet and archive record. | Identify the missing fact, where it was sought and whether a documented shared value covers that specimen. | [GEO][geo], [ENA][samples] |
| Identity conflict — renamed file, lost zero or copied annotation | V04–V07. Compare original labels, facility aliases and accession links. | List competing specimens and evidence for each. Keep the affected link unresolved if neither is uniquely supported. | [SRA][sra], [W3C keys][table] |
| Allocation conflict — labels transposed or a group omitted | V08–V09. Compare the recorded allocation with sample conditions, dose and planned comparison. | Show both assignments and affected comparison. Request the original allocation only if available records do not resolve it. | [GEO][geo], [DESeq2 contrasts][de] |
| Replicate confusion — lane exports mistaken for new specimens | V10–V11. Compare unit, library and run IDs with replicate labels. | Show the runs sharing a library and the distinct documented units. Keep uncertain preparations separate. | [DESeq2 replicates][de], [SRA][sra] |
| Missing batch — preparation log omitted or sequencing date substituted | V12–V13. Compare batch membership with facility and preparation records. | Name the affected processing stage and samples. Distinguish an undocumented batch from a documented single batch. | [SRA][sra], [DESeq2][de] |
| Collection discrepancy — mixed units, dates or protocol versions | V03, V09, V12. Compare specimen records with the scheduled collection event. | Quote the conflicting values, units and event. Flag only deviations from a documented expectation. | [BioSample][human], [GEO][geo] |
| Sequencing conflict — copied layout or wrong library protocol | V14–V16. Compare the manifest, delivered mates, instrument record and available strand checks. | Separate a missing mate from a layout disagreement. Report observed and declared strand values independently. | [ENA reads][ena], [nf-core][nf] |
| File mismatch — partial delivery, stale path or reordered matrix | V06, V14, V17. Compare file inventory, run records and count headers. | Identify the inaccessible, unassigned or extra object. Distinguish a pure ordering change from a change in membership. | [Nextflow][next], [SRA FASTQ][fastq], [DESeq2][de] |

## 6. Pipeline compatibility and technical failures

**Tool stop** indicates a documented execution or constructor failure. **Hold** means the agent withholds the affected export because the input contract or mapping is unresolved. **May run** means successful execution cannot establish that the input was correct. **Auto-correct** applies only to a derived copy when evidence determines one result. Preserve the original, record the change and repeat the affected checks. [nf-core usage][nf] · [DESeq2 source][src] · [W3C provenance][prov]

### Correction authority

| Evidence | Permitted action | Primary basis |
|---|---|---|
| Exactly one documented mapping or lossless format conversion | Code may rebuild links, reorder uniquely matched intact columns after content checks, resolve an exact manifest path or generate a target-specific copy. Preserve the original and compare the derived output with its source. | [W3C keys][table], [DESeq2 sample matching][de], [W3C provenance][prov] |
| Conflicting biological facts, unclear grouping or multiple plausible file matches | Ask the record owner about the specific discrepancy. A draft can be saved. Keep dependent outputs on hold until the conflict is resolved. | [SRA][sra], [DESeq2 replicates][de], [W3C error guidance][errors] |
| Design cannot support the requested effect | Explain the missing evidence or observations. Ask the researcher before considering a different question. Never change treatment assignments to obtain a passing result. | [DESeq2 design limits][de], [estimability][est] |
| Verified derived files | Show the changed fields and selected outputs. Human confirmation authorizes only those files for the reviewed revision. | [GOV.UK review][review], [W3C provenance][prov] |

### nf-core/rnaseq 3.19.0 FASTQ input

The documented CSV starts with `sample,fastq_1,fastq_2,strandedness` in that order. Extra columns may follow. A sheet can contain both single-end and paired-end samples. The exact runtime response to every malformed sheet is **unverified**. The holds below enforce the documented interface before launch. [nf-core full samplesheet][nf]

| Input problem | Consequence | Agent action | Basis |
|---|---|---|---|
| TSV, JSON or workbook supplied directly, missing header, wrong column order or broken CSV | **Hold** the FASTQ export. | **Auto-correct** by creating a properly quoted CSV when the source parses and all columns map uniquely. Hold ambiguous or truncated records. | [nf-core][nf], [CSV][csv] |
| Missing or colliding processing IDs, or the same ID used for unrelated samples | **May run** and concatenate unrelated reads. A blank ID breaches the input contract. | **Auto-correct** from verified specimen and library keys when grouping is known. Otherwise **hold**. Retain intentional repeats. | [nf-core multiple runs][nf], [SRA][sra] |
| Absent R1, unresolved path, unreadable object or unsupported compression | **Hold**. The pipeline cannot process unavailable input. The exact failure stage is **unverified**. | Restore a unique manifest-backed path and recheck access. Otherwise request the missing file or access. Changing a suffix cannot convert file content. | [nf-core][nf], [Nextflow][next] |
| Missing R2 column or blank mate for documented paired data | **May run** as single-end with a blank mate. A missing header violates the CSV contract. | **Auto-correct** the column for confirmed single-end data or populate a uniquely verified mate. Otherwise **hold**. | [nf-core layout][nf], [SRA FASTQ][fastq] |
| Invalid strand token or conflicting strand evidence | **Hold** invalid input. A valid but wrong value **may run** and appear as a failed MultiQC check. | Export only `forward`, `reverse`, `unstranded` or `auto`. Use `auto` for supported inference when orientation is unknown. Report disagreements without overwriting the recorded protocol. | [nf-core strandedness][nf] |
| Default `fq lint` reports FASTQ errors | **Tool stop** during read checking. | Identify the run and affected files. Obtain intact reads or correct a proven file selection error before retrying. | [nf-core linting][nf] |
| Missing required reference input for the chosen mode, or assembly mismatch | **Hold** the affected mode. A wrong but readable reference **may run**. | Resolve the documented reference set or request the intended release. Do not substitute another build based on species alone. | [nf-core references][nf], [GEO][geo] |

### DESeq2 direct matrix input and archive exports

| Input problem | Consequence | Agent action | Basis |
|---|---|---|---|
| Count columns and metadata rows differ in number, or identical names appear in different orders | **Tool stop** in the direct constructor for unequal dimensions or the same named set out of order. | **Auto-correct** order only after unique one-to-one matching and verification of intact column contents under §4.3. **Hold** unmatched or duplicated keys. Never discard samples or erase names to force agreement. | [DESeq2 constructor][src], [vignette][de] |
| Missing, negative, nonnumeric or fractional counts, or an all-zero matrix | **Tool stop** for invalid direct matrix input. Normalized values that look like integers **may run**. | **Hold** and recover raw counts or use the documented quantification importer. Do not round normalized measurements or replace missing values with zero. | [DESeq2 source][src], [input requirements][de] |
| Missing design column, missing value in a formula variable or a single predictor with one observed value | **Tool stop** for these formula inputs. An unsupported contrast can also prevent the requested result. | Restore documented assignments or clarify the comparison. Keep independent FASTQ processing available when its own inputs are complete. | [DESeq2 source][src], [DESeq2 results][de], [nf-core][nf] |
| GEO workbook replaced by generic CSV, or ENA checklist fields absent | **Hold** the affected submission. GEO documents a workbook parsing error. These fields alone do not block local FASTQ processing. | **Auto-correct** by populating the selected template from uniquely mapped records. Ask only for unresolved mandatory facts. | [GEO][geo], [ENA checklist][samples], [nf-core][nf] |

## 7. Statistical and analytical risks

**Assess each requested comparison separately.** A successful FASTQ run establishes that reads could be processed. It cannot establish which animals were treated, how many independent units were sampled, or whether treatment can be separated from batch. Keep the [Phase 2 technical outcome](phase2_validation.md) alongside the statistical conclusion for each comparison. [nf-core/rnaseq input][nf] · [DESeq2 design requirements][de]

The following assessments are proposed project decisions. Study-specific facts without supporting evidence remain **unverified**. The cases use synthetic records.

### How metadata errors change the result

| Risk and relevant checks | Effect on inference or interpretation | What the agent should do | Primary evidence |
|---|---|---|---|
| Swapped control and treatment labels or mismatched count columns (V06, V08, V17) | Reversing an otherwise identical two-sided, zero-null Wald contrast reverses the log2 fold-change sign while preserving its two-sided p-value. Swapping only some specimens changes the fitted groups and can mask or create differences. | Reconcile the allocation, sample links and count headers. Show the numerator and denominator in words. Leave conflicting assignments unresolved rather than relabeling from expression clusters. | [DESeq2 contrasts][de], [sample annotation study][swap] |
| Too few independent biological units (V10–V11) | Small studies can miss real changes, particularly modest effects. With as many independent observations as model coefficients in a full-rank design, standard DESeq2 cannot estimate dispersion from residual variation. | Count units per comparison arm and report residual degrees of freedom. Distinguish an impossible fit from uncertain power. Avoid a universal replicate cutoff. | [DESeq2 implementation][core], [Schurch et al.][rep], [RNA-seq power study][power] |
| Non-independent observations counted as biological replicates (V10–V11) | Repeated sequencing adds reads without adding independently treated units. Ignoring within-donor correlation can understate uncertainty and produce excess small p-values and false discoveries. | Trace runs to libraries and units. Combine verified sequencing repeats of the same library. Account for subject dependence when distinct specimens come from one donor. | [SRA objects][sra], [DESeq2 technical replicates][de], [dream repeated measures][dream] |
| Condition confounded with preparation or sequencing batch (V12–V13) | With complete confounding, a condition-only model can produce significant differences attributable to either factor. Including both factors exposes the non-identifiability. Partial overlap can leave estimates imprecise. | Cross-tabulate units by condition and batch at each relevant stage. Check rank and contrast estimability. Withhold a treatment-specific interpretation if the effects cannot be separated. | [DESeq2 rank examples][de], [Nygaard et al.][batch], [estimability][est] |
| Missing batch assignments (V12) | Omitted technical variation can increase noise or distort a condition estimate when processing differs systematically by group. Missing records leave the extent of overlap unknown. | Recover assignments from preparation and run records. If unavailable, mark batch balance **unverified**. Record a known single batch separately from an unknown batch. | [SRA][sra], [DESeq2 batch design][de], [Nygaard et al.][batch] |
| Unrecorded covariates or missing biological characteristics (V07, V09, V12) | If tissue, genotype, age or disease status differs systematically between arms and affects expression, observed differences can reflect those characteristics. Missing descriptors also limit the population to which a result can be attributed. | Identify which characteristics define eligibility, groups or planned adjustment. Recover relevant values from linked records. State which adjusted or subgroup claims remain **unverified**. | [GEO sample attributes][geo], [BioSample attributes][bio], [DESeq2 multifactor designs][de] |
| Incorrect grouping or experimental unit (V08–V11) | Pooling doses, time points or genotypes can average away opposing responses. A specimen-level comparison can answer a different question from a within-subject change. | Compare the planned allocation with the actual groups. Preserve separate factors and identify the unit assigned to treatment before selecting the comparison. | [DESeq2 paired and interaction designs][de], [dream][dream] |
| Inappropriate model or test (V03, V13, V17) | Numeric group codes can impose a linear trend. An additive model assumes a common effect across strata. A time-course omnibus p-value does not identify a particular time point. | Check factor coding, reference levels, units, interactions and the tested coefficient or model comparison. Use the count input route documented for the selected estimator. | [DESeq2 designs, likelihood-ratio tests and inputs][de], [R model matrices][matrix] |

### Statistical significance and false discovery rate

For a defined family of gene tests, the false discovery rate (FDR) is the expected proportion of false discoveries among rejected hypotheses, with the proportion defined as zero if there are no rejections. A 5% FDR target does not assign a 5% probability of error to each reported gene. [R multiple-testing documentation][bh] · [Benjamini and Hochberg][bhpaper]

| Decision | Interpretation and action | Primary evidence |
|---|---|---|
| Define the tests covered by adjustment | State the comparison, genes tested, adjustment method and target FDR. DESeq2 uses Benjamini–Hochberg adjustment by default. Separate adjustments for each contrast do not establish one FDR guarantee across all contrasts pooled together. | [DESeq2 results][de], [R p.adjust][bh] |
| Separate invalid tests from low power | When dependence is ignored, the input p-values can be miscalibrated. Multiple-testing adjustment cannot repair that model. Low power alone can reduce discoveries without demonstrating excess false positives. | [dream][dream], [Schurch et al.][rep], [Benjamini and Hochberg][bhpaper] |
| Interpret the effect actually tested | A gene can genuinely differ between two batches while providing no evidence that treatment caused the difference. Report effect direction and uncertainty with adjusted p-values. Avoid interpreting a nonsignificant result as proof of no effect. | [DESeq2 results and effect-size tests][de], [Nygaard et al.][batch], [power study][power] |

## 8. Experimental design assessment

### Establish what the study can compare

| Step | Evidence and assessment | Primary evidence |
|---|---|---|
| 1. Specify the question | Record the eligible samples, outcome, independent unit, numerator, denominator, time or subgroup, and planned covariates. For a trend, state the change per unit. For an interaction, name the two effects being compared. Clarify only unresolved choices. | [DESeq2 contrasts and interactions][de], [R model matrices][matrix] |
| 2. Reconstruct replication | Follow the agent-generated `data_link` from count column or reads through `run_id`, `library_id` and `sample_id` to `experimental_unit_id` and, where relevant, `subject_id`. Count observations, independent units and matched subjects separately. Never infer independence from filenames or replicate numbers. | [SRA][sra], [DESeq2 replicates][de], [dream][dream] |
| 3. Check group coverage | Tabulate independent units by condition × time × relevant subgroup and by condition × batch. Include planned cells with zero observations. Compare retained samples with the allocation after exclusions. Distinguish unequal nonzero counts, missing groups and broken pairs. | [DESeq2 missing combinations][de], [Nygaard et al.][batch] |
| 4. Examine batch evidence | Compare preparation and sequencing assignments separately. If transformed expression is available, inspect PCA or sample distances colored by both batch and condition. Clustering is a diagnostic clue. It cannot recover missing assignments or establish causation. | [DESeq2 PCA and batch guidance][de], [Nygaard et al.][batch] |
| 5. Evaluate the proposed model | Apply the matrix checks below on the exact retained observations. Recheck after subsetting, collapsing technical runs or excluding samples. Identify which comparisons survive a missing cell or redundant term. | [R model.matrix][matrix], [DESeq2 rank checks][core], [estimability][est] |
| 6. Assess precision separately | For power estimates, use a stated target effect, expression levels, dispersion, independent sample sizes and testing assumptions appropriate to the design. Without these inputs, label power **unverified** and report observed replication. | [RNA-seq power analysis][power], [Schurch et al.][rep] |

### Match the model to the biological question

The formulas illustrate candidate designs. Use the recorded allocation and relevant, estimable covariates for the actual study. [DESeq2 design examples][de] · [R model.matrix][matrix]

| Question | Evidence needed and candidate analysis | When the requested conclusion is limited | Primary evidence |
|---|---|---|---|
| Drug versus vehicle in independent animals | Verify distinct units in each arm. Use `~ condition` and explicitly request `c("condition", "drug", "vehicle")`. | An absent arm prevents that contrast. Unequal group sizes alone do not make it impossible. Report the smaller arm and uncertainty. | [DESeq2][de], [power study][power] |
| Before versus after in the same people | Cross-tabulate `subject_id` by condition and count complete pairs. For a simple paired design use `~ subject_id + condition`. | A subject observed once provides no within-person difference. With no shared subjects, the paired question is unsupported. Do not silently switch to an unpaired question. | [DESeq2 paired samples][de], [R model matrix][matrix] |
| Multiple measurements per donor | Identify which predictors vary within donors and which vary only between donors. Consider a repeated-measures model such as dream with a donor random intercept for correlated observations. | A fixed effect for every donor absorbs a treatment assigned solely between donors. DESeq2 does not fit random effects. | [DESeq2 subject effects][de], [dream][dream], [estimability][est] |
| Several treatments or genotypes | For A, B and control, specify A versus control, B versus control or A versus B separately. To ask whether treatment response differs by genotype, use `~ genotype * condition` and test the interaction. | A missing genotype–treatment cell can prevent the difference of responses even if one within-genotype comparison remains possible. Significance in one subgroup alone does not test the interaction. | [DESeq2 interactions][de], [estimability][est] |
| Does the treatment response change over time? | For independent samples and categorical time, compare `~ condition * time_point` with `~ condition + time_point` using a likelihood-ratio test. For repeated subjects also account for dependence. | Check baseline and follow-up coverage in both arms. A specific time-point contrast needs its own test. Numeric time instead imposes a linear effect on the model scale. | [DESeq2 time series][de], [dream][dream] |
| Two arms adjusted for one batch factor | When overlap permits, use `~ batch + condition` for a common treatment effect. Report which batches contain both arms and how much information comes from each. | If only one batch contains both arms, the adjusted comparison relies on that overlap. If every batch contains just one arm, the effects cannot be separated by this model. | [DESeq2 confounding examples][de], [Nygaard et al.][batch] |

### Check whether the requested effect can be estimated

1. **Build the actual design matrix.** Use `X = model.matrix(design_formula, data = colData)` with explicit factor levels and contrast coding. Verify that its rows still correspond to the selected count columns. Inspect all-zero columns, duplicate columns and linear combinations. [R model.matrix][matrix] · [DESeq2][de]
2. **Check rank and residual information.** Let `n` be the number of modeled observations, `p` the number of columns and `r = qr(X, LAPACK = FALSE)$rank`. Use a rank-sensitive decomposition. For the standard DESeq2 fit, `r < p` means the design is rank deficient. If `r = p = n`, dispersion estimation has no residual degrees of freedom. Positive `n − r` alone establishes neither independence nor adequate power. [R QR decomposition][qr] · [DESeq2 source][core] · [dream][dream]
3. **Check each linear contrast.** Express the requested effect as a coefficient vector in the coding of `X`. It is estimable when that vector lies in the row space of `X`. For example, use `estimability::is.estble` with `nonest.basis(X)`. If a contrast survives a rank deficiency, an equivalent full-rank parameterization is still needed for standard DESeq2. Dropping a confounded batch term cannot recover a treatment-specific effect. [Estimability package][est] · [DESeq2 rank examples][de]
4. **State the conclusion for this comparison.** Identify the supported effect, remaining assumptions and missing evidence. If the comparison is unsupported, explain which observations or records would resolve it. Keep any narrower, estimable question separate from the original request. [DESeq2 missing combinations][de] · [Estimability package][est]

### 8.1 Independent support and joint confounding · V10, V12, V13

Count units for each exposure at its actual assignment level. Report modeled rows, independent units per arm and interaction cell, contributing pools and donors, complete pairs, singletons and sources of residual variation. A cage assigned as a whole contributes one treatment assignment. Repeated animals within that cage cannot replicate that assignment. A pooled library does not identify each contributor's response. Compare membership sets across pools. With shared donors or unresolved dependence, hold ordinary independent inference pending a justified aggregation or a method that models the dependence. Rerun the checks using the actual analysis rows. [Lazic et al.][units] · [Pooling study][pool] · [dream][dream]

**Project decision.** With one independently assigned cluster per arm, hold replicated treatment inference even if a row-level model fits. For 1 versus 3 independent animals, `~ condition` has rank 2 and two residual degrees of freedom, both supplied by the larger arm. Flag **Major error** and hold population generalization for review. One complete pair plus unmatched singletons supplies one observed within-person difference. Hold replicated paired inference and show the descriptive difference separately. In a simple before/after study, elapsed time may also explain change. These safeguards express support for a specific claim, not a universal sample-size threshold. [DESeq2 pairing][de] · [edgeR §2.13][edge] · [Experimental units][units]

**Joint support.** Build the complete matrix including preparation and sequencing effects together. For example, in four cells with stage indicators `(0,0), (0,1), (1,0), (1,1)`, a numeric exposure `0,1,1,2` equals their sum. Each stage alone leaves variation, but joint adjustment aliases the exposure. In a different additive model, A and B in batch 1 plus B and C in batch 2 can identify A versus C indirectly through B. Report the common-effect assumption and direct versus indirect counts. Delete B and recheck to expose the lost connection. For sparse overlap, report supporting units and whether removing a single bridge changes estimability. Warn about fragile precision even if rank passes. [edgeR §3.4.3][edge] · [DESeq2 rank examples][de] · [Estimability][est] · [Batch imbalance][ny]

### 8.2 Test contract and method boundaries · V13

Record engine and version, test type, `design_formula`, reduced formula where applicable, retained observation IDs and order, offsets, factor coding and references, units, coefficient names, `contrast`, adjustment family and rank tolerance. Reject missing or nonfinite numeric covariates before constructing the model. For the fixed-design QR check use non-LAPACK QR with recorded tolerance (project default `1e-7`), record scaling and flag unstable rank decisions for review. [R matrix][matrix] · [R QR][qr] · [DESeq2 source][rawcore]

For a nested likelihood-ratio test, require identical observations, responses, offsets and normalization in both fits. Require the reduced column space to lie in the full space, checked by `rank(cbind(X_full, X_reduced)) == rank(X_full)`, and a positive full-minus-reduced rank difference. Check the package's full-rank requirements for both. Report the joint null and rank difference. A multi-parameter omnibus test cannot be verified by checking one contrast vector. For coefficient tests, check each hypothesis against §8's row-space criterion. [R model comparison][lrt] · [DESeq2 LRT][rawcore] · [Estimability][est]

| Method | Entry and design checks | Readiness boundary |
|---|---|---|
| DESeq2 direct counts, baseline | Apply §4.3. Reject ordered factors on the formula route. Review explicit coding or a supported model matrix instead. Validate fixed-effect rank and residual information as above. | Distinguish constructor, normalization and dispersion failures. The two-gene example tests identity and algebra only. [Constructor][raw], [Core][rawcore] |
| edgeR quasi-likelihood, extension | Validate counts, positive library sizes, design-aware filtering, normalization and offsets. Check the negative-binomial design, dispersion estimation, `glmQLFit` and requested `glmQLFTest` coefficient or contrast. Include subject for simple pairing when estimable. | Inspect effective residual information under the configured version. Assumed dispersion cannot demonstrate replication. [edgeR guide §§2–3][edge] |
| limma–voom, extension | Validate filtered counts and normalized library sizes, voom precision weights, design, linear fit, contrasts and empirical Bayes moderation. Use subject fixed effects for simple pairing or, where justified, estimate consensus correlation with `duplicateCorrelation` and carry block and correlation through final weighting and fitting. | Avoid representing the same blocking effect twice. Check usable weights, correlation and residual information. [limma guide §§9, 15 and repeated-measures examples][limma] |
| dream or another mixed model, separate extension | Check repeated units, fixed-effect estimability, random-effect grouping, variance components, convergence and method-specific degrees of freedom. | A fixed-matrix rank check alone cannot validate this path. [dream][dream] |

These are method-specific preflight contracts. Installed versions and full runtime behavior are **unverified**. For unsupported or untested routes report **not assessed — Hold** for that engine's execution claim. Never propagate a DESeq2-specific stop to another engine. [DESeq2][de] · [edgeR][edge] · [limma][limma]

### Worked assessment using the samples in §3

The [original Phase 1 example](phase1_schema.md) has five read sets, four libraries and four independent animals. S01 was sequenced twice. S01 and S02 received vehicle, and S03 and S04 received drug. The requested contrast is drug relative to vehicle. The original example contains no batch assignments, so actual batch balance is **unverified**. The alternatives below are hypothetical and leave the FASTQ inputs unchanged. [nf-core repeated runs][nf] · [DESeq2 technical replication][de]

| Scenario | Design evidence | Conclusion for drug versus vehicle | Primary evidence |
|---|---|---|---|
| Original example | With `~ condition`, four rows give rank 2 and two residual degrees of freedom. There are two animals per arm. | The unadjusted difference is estimable. Batch independence and power are **unverified**. Five read sets do not supply five biological replicates. | [DESeq2][de], [power study][power] |
| Batch A contains S01 and S03. Batch B contains S02 and S04. | Both arms appear in both batches. For `~ batch + condition`, rank is 3 of 3 with one residual degree of freedom. | The common adjusted effect is estimable under the additive model. Precision remains uncertain. | [R model matrix][matrix], [DESeq2][de] |
| Batch A contains S01 and S02. Batch B contains S03 and S04. | Batch and treatment encode the same split. Rank is 2 of 3. | **Technically processable, statistically unsuitable for isolating treatment.** Recover correct assignments if recorded incorrectly. Otherwise separating the effects requires additional overlapping observations or another source of identifying information. | [nf-core][nf], [DESeq2 confounding][de], [estimability][est] |
| Only S01 and S03 remain after exclusions | Both arms exist, but `~ condition` has rank 2 with two rows and zero residual degrees of freedom. | The observed difference can be described. Standard DESeq2 inference is unsupported. Additional runs of the same libraries cannot supply independent replication. | [DESeq2 implementation][core], [DESeq2 replicates][de] |

## 9. Interactive metadata collection from non-bioinformatics users

**Start with the research question and whatever records are available.** A researcher can describe the study, supply a notebook extract, share a sequencing manifest or provide an archive accession. The application builds a draft from that evidence, asks about unresolved facts and presents the result for confirmation. A completed spreadsheet or a manually constructed sample-to-file graph is unnecessary. [GOV.UK question design][questions] · [SRA records][sra] · [W3C redundant entry][reuse]

The interview prompts and filenames are project examples. Usability with this project’s researchers is **unverified**.

### 9A. Speak in the researcher's terms

Open with “What would you like to find out? You can describe the experiment in your own words or share records you already have.” If the goal is already clear, summarize it and offer **Change**. Use the researcher's group names, give one short example when needed and offer technical details on request. Let experienced users review a table directly. [GOV.UK questions][questions] · [Form structure][form] · [Check answers][review]

| Term | Plain-language explanation or question | Primary source |
|---|---|---|
| Control and treatment | “Which samples received the drug, and which received the comparison treatment, such as vehicle alone?” Use the stated comparator, including an active treatment when appropriate. | [DESeq2 contrasts][de] |
| Biological replicates | “How many animals or cultures received the treatment independently?” If a whole cage was treated together, clarify what was assigned independently. | [Experimental units][units], [DESeq2 replication][de] |
| Technical repeats | “Was the same prepared library sequenced again?” A second sequencing run adds reads from the same material. | [DESeq2 technical replicates][de] |
| Batch effect | “Were some samples prepared together on a different day or in a different run? Processing differences can look like treatment differences.” | [DESeq2 batch examples][de], [Nygaard et al.][batch] |
| Library preparation | “How did the lab turn the RNA into material the sequencer could read? A kit name or the facility report can help.” | [SRA experiments][sra], [GEO protocols][geo] |
| Sequencing depth | “How many reads were obtained per sample?” Keep the report's unit, such as reads or read pairs. More reads do not create more independent specimens. | [Read-depth study][depth], [SRA paired reads][fastq], [DESeq2][de] |

### 9B. Collect information in stages

Prefill each stage from records already supplied. Show where each value came from and keep original identifiers beside any generated local IDs. Use the following prompts only for gaps relevant to the requested task. [W3C provenance][prov] · [W3C redundant entry][reuse] · [GOV.UK branching][form]

| Stage | Ask in everyday language | Record or derive | Primary source |
|---|---|---|---|
| 1. Goal and scope | “Do you want to process reads, compare groups, prepare a repository submission, or do several of these? Which samples belong in this study?” | Requested outputs, intended comparison, eligible groups, expected specimens and independent units. Distinguish specimen counts from file counts. | [nf-core][nf], [DESeq2][de], [GEO][geo] |
| 2. Inventory and origin | “What did each sample come from? Which details are shared?” | Extract or generate `sample_id`, preserve aliases, resolve `organism` and `source` from tissue, cell type, cell line or other material. Collect applicable collection date, location, age, sex, disease and genotype. | [SRA][sra], [BioSample attributes][bio], [GEO][geo] |
| 3. Allocation and sampling | “What happened to each specimen? Did any come from the same animal or person?” | Map condition, comparison group, dose, time and units, independent unit, subject and recorded replicate labels. Retain growth and treatment protocols. | [DESeq2 designs][de], [GEO protocols][geo] |
| 4. RNA and library preparation | “How was the RNA extracted and checked? Were separate libraries prepared from the same specimen?” | Extract molecule, extraction method, available RNA quality measurement, library IDs, preparation protocol, strategy, selection and preparation batches. | [GEO][geo], [ENA reads][ena], [RNA integrity study][rin] |
| 5. Sequencing and files | “Which delivery or facility report goes with these samples?” | Resolve run, lane, instrument, platform, layout, strand information, sequencing batch and read paths. Generate `data_link` from manifests, documented aliases or archive relationships. | [SRA][sra], [ENA reads][ena], [nf-core][nf] |
| 6. Existing results | “If counts are already available, how were they produced?” | Recover assembly, annotation release, processing steps, measurement type and feature and sample headers. Link columns to specimens. For direct count analysis skip unrelated FASTQ questions. | [GEO processing metadata][geo], [DESeq2 inputs][de] |

**Optional observations for this interview.** When supplied, retain the RNA quality metric, reported value, method and specimen, for example “S01, RIN 8.1, electropherogram report.” Record observed depth separately from a planned target. These are proposed supplementary observations outside the core schema. A missing RIN does not by itself establish poor RNA quality. No project-wide quality or depth cutoff has been established. [RIN method][rin] · [Read-depth study][depth]

### 9C. Choose follow-up questions from the evidence

Choose the first unresolved decision that affects the requested output. Skip answered questions, including those resolved by trusted links. When an answer changes, revisit only dependent questions and show which earlier values need review. [GOV.UK branching][form] · [W3C redundant entry][reuse] · [Check answers][review]

| Trigger | Follow-up or automatic action | Why it changes the next step | Primary source |
|---|---|---|---|
| Treatment and comparator are named | Ask which units received each exposure and the intended direction if unclear. For multiple treatments ask which comparisons matter. | Group names alone do not specify the numerator, denominator or intended comparisons. | [DESeq2 contrasts][de] |
| Multiple specimens share a donor | Ask which were taken before and after treatment or at repeated visits. Recover a coded subject key and list incomplete pairs. | A within-person change needs correspondence across observations. | [DESeq2 paired samples][de], [dream][dream] |
| Time, dose or genotype varies | Ask whether the question concerns a particular time, a trend or a difference in responses. Request units and the relevant baseline. | A trend, a single comparison and an interaction test answer different questions. | [DESeq2 interactions and time series][de] |
| Several preparation or sequencing batches are documented | Prefill membership separately for each processing stage. Ask about the remaining samples by ID. Show groups represented in each batch. | If every control was processed separately from every treated sample, the two effects may be inseparable. | [DESeq2 confounding][de], [Nygaard et al.][batch] |
| Multiple read sets point to one specimen | Link documented repeats of one library automatically. If preparation identity is unclear, ask “Was this library sequenced twice, or were two libraries prepared?” | The answer determines which reads can be grouped together. | [SRA][sra], [nf-core multiple runs][nf], [DESeq2][de] |
| A file name differs from the sample label | Use a unique documented alias. If records disagree, show the candidates and ask which specimen the read set belongs to. | An arbitrary filename is acceptable. Conflicting specimen assignments leave the affected link unresolved. | [nf-core custom sample names][nf], [SRA][sra] |
| Only a repository export is requested | Ask for the destination and applicable checklist. Request only its remaining mandatory facts and show optional descriptors separately. | GEO and ENA have different submission requirements. | [GEO][geo], [ENA checklists][samples] |

### 9D. Explain each request

For each field store and display applicability, requirement label, plain-language reason, example, evidence source, responsible role, processing impact and inferential impact. The project requires both a record to consult and a role to ask. A named role is a suggested contact, not proof of local ownership. Explicitly say when either impact is absent. Do not prompt for an inapplicable field. Translate **context-dependent** into “Needed for this comparison” or “Needed for this submission.” Keep the internal label available in details. [GOV.UK question design][questions] · [W3C form instructions][instructions] · [DESeq2][de]

| Example prompt | Explanation shown with it | Primary source |
|---|---|---|
| “Which organism did S03 come from?” | **Essential for the sample record.** Check the specimen sheet with the collection coordinator. An example is mouse. Without it we cannot confirm that the selected reference matches the specimen or interpret organism-specific expression. | [GEO][geo], [nf-core references][nf] |
| “Which preparation batch included S03?” | **Needed for your batch-adjusted comparison.** Ask the preparation technician to check the preparation log for S03, for example batch A. Batch membership helps separate processing differences from treatment effects. Read processing can continue, but the adjusted comparison remains unresolved. | [nf-core input][nf], [DESeq2 designs][de] |
| “Do you have an RNA quality report?” | **Optional for this local record.** It documents RNA integrity. Ask the RNA extraction technician for the quality report, for example a RIN result. It does not block local processing or this comparison. Integrity remains unverified. | [RIN method][rin], [nf-core input][nf] |

### 9E. Help the researcher locate a missing fact

Offer the most relevant record first. If it cannot be found, identify who is likely to hold it and provide a question the researcher can reuse. These are suggested contacts. Actual record ownership at a particular laboratory is **unverified**. [GOV.UK question design][questions] · [W3C error guidance][errors]

| Missing information | Where to look and whom to ask | Primary source for the information |
|---|---|---|
| Allocation, control, independent unit or comparison | Study protocol or allocation sheet. Ask the investigator or collaborator who assigned treatments. | [DESeq2 design examples][de], [GEO][geo] |
| Tissue, collection event or paired specimens | Collection log, specimen register or submission form. Ask the collection team for the coded specimen mapping. | [BioSample][bio], [SRA][sra] |
| RNA extraction, integrity or preparation batch | Laboratory notebook, extraction worksheet, quality report or kit protocol. Ask the technician who prepared the material. | [GEO protocols][geo], [RIN method][rin] |
| Library, layout, strand, instrument, run or missing mate | Facility manifest, library report or delivery inventory. Ask the sequencing facility, for example “Which two files belong to run R02 of library L01?” | [ENA reads][ena], [SRA FASTQ][fastq] |
| Count units, reference or annotation | Processing report or workflow parameters. Ask the analyst who produced the matrix for its measurement type and sample key. | [DESeq2 inputs][de], [nf-core][nf] |

### 9F. Preserve uncertainty without forcing a guess

Keep the value empty and store the reason separately against the field and affected samples. The four choices below are local interview terms. For archive export use only a destination-approved term whose meaning fits. An unsupported mapping remains **unverified**. [INSDC missing values][missing] · [GEO null values][geo] · [W3C provenance][prov]

| User choice | Local meaning and next action | Basis |
|---|---|---|
| Unknown | The respondent does not know. Offer a likely record and allow a later answer. | [INSDC][missing], [GOV.UK questions][questions] |
| Unavailable | A record may exist but cannot currently be accessed. Record the source to revisit, if known. | [W3C provenance][prov], [INSDC][missing] |
| Not applicable | The concept does not apply, for example a second mate for confirmed single-end reads. Remove the prompt when the evidence agrees. | [INSDC][missing], [nf-core][nf] |
| Not recorded | The researcher confirms the detail was never documented. Preserve that explanation. Do not assume the measurement was never performed. | [INSDC][missing], [W3C provenance][prov] |

Allow a draft in every case. An optional omission can remain open. A missing required mate holds the affected paired-read export. Missing batch membership leaves an adjusted comparison unresolved. A missing core fact keeps the sample record incomplete. Keep these consequences separate so unaffected work remains available. [Phase 2 rules](phase2_validation.md) · [nf-core][nf] · [DESeq2][de] · [GEO][geo]

### 9G. Generate a form that works across samples

| Form behavior | Example | Primary source |
|---|---|---|
| Group related questions by the stages in 9B. Use visible labels, short hints and examples. Offer a single-question view or a table for repeated entries. | “Time after treatment” with a value and unit, such as 6 hours. | [W3C instructions][instructions], [GOV.UK form structure][form] |
| Enter shared facts once. Show the selected samples, preview exceptions and retain existing sample-specific evidence. | “Apply mouse liver to S01–S04” with an option to exclude a specimen or edit one row. | [W3C redundant entry][reuse], [W3C provenance][prov] |
| Reveal relevant follow-ups as answers change. Keep a visible distinction between recorded, inferred and unresolved values. | Show mate 2 only for paired reads. Display strand inference separately from a facility declaration. | [GOV.UK branching][form], [nf-core][nf], [W3C provenance][prov] |
| Save partial answers and offer **Save and resume later**. On return, restore the draft, evidence and unresolved questions. | Resume at “Two preparation batches still need sample assignments” without repeating completed sections. | [GOV.UK form structure][form], [W3C multi-page forms][progress] |

### 9H. Show progress and the next useful action

Use counts with named units and a link to the affected rows. Keep optional gaps outside required completion counts. The following synthetic snapshot extends the [original Phase 1 example](phase1_schema.md) with a hypothetical facility note and one conflicting assignment. [W3C progress guidance][progress] · [GOV.UK task lists][tasks] · [W3C notifications][errors]

| Status | What the researcher sees | Next action and basis |
|---|---|---|
| Complete | Four specimen records and five read sets linked. S01 was sequenced twice. | Review links if desired. [SRA][sra], [nf-core][nf] |
| Needs clarification | The allocation sheet says S03 received drug. A later note says vehicle. | Review both records with the investigator. [DESeq2 contrasts][de] |
| Missing from another source | Two preparation batches reported. S03 and S04 lack assignments. | Check the preparation log or ask the technician. [DESeq2 batch design][de] |
| Optional | No RNA integrity reports supplied. | Add reports or skip. [RIN method][rin] |

### 9I. Check consistency as answers arrive

Display a correction beside the affected field and in a summary linked to that field. Preserve the entered values and explain the conflict without guessing which record is right. Reapply affected [Phase 2 checks](phase2_validation.md) and [Phase 3 comparison checks](phase3_statistical_risks.md) after edits. [W3C notifications][errors] · [W3C provenance][prov] · [DESeq2][de]

| Evidence | Clarification and consequence | Primary source |
|---|---|---|
| Twelve specimens expected, ten unique specimen records found (V02 inventory) | “I found 10 specimen IDs. Are two records missing, or did 12 include repeat runs?” Reconcile the inventory before calling it complete. Never invent two specimens. | [SRA objects][sra], [nf-core repeats][nf] |
| S03 assigned to two groups (V08–V09) | “Which assignment applies to S03 at this collection time?” Hold the affected comparison and preserve both sources until resolved. | [GEO treatment records][geo], [DESeq2][de] |
| Two replicate labels point to one library (V10–V11) | “Were these separate animals or two runs of the same prepared material?” If the library record already establishes a repeat, link it without asking. | [SRA][sra], [DESeq2 technical replicates][de] |
| All controls in one batch and all treated specimens in another (V12–V13) | Verify the recorded assignments. If confirmed, explain that treatment and processing differences cannot be separated. Changing labels to balance the table would misrepresent the experiment. | [DESeq2 confounding][de], [Nygaard et al.][batch] |

### 9J. Prepare files and a separate uncertainty report

Prepare a preview from the current draft. Preserve original labels and apply only supported mappings. Recheck the selected target before generating final files after confirmation in 9K. The filenames below follow the project convention. [W3C provenance][prov] · [GOV.UK review pattern][review] · [Phase 1 formats](phase1_schema.md)

| Output | Contents and release condition | Primary source |
|---|---|---|
| `samples.tsv` | One row per included specimen with stable IDs, consistent group terms and applicable design fields. Keep original aliases in the supporting record. | [SRA][sra], [ENA tabular templates][samples], [W3C provenance][prov] |
| `reads.tsv` | One row per documented read set linked to specimen, library and run. Preserve intentional repeated specimen IDs. Leave ambiguous links in the draft. | [SRA][sra], [nf-core][nf] |
| `samplesheet.csv` | For nf-core/rnaseq 3.19.0 export `sample,fastq_1,fastq_2,strandedness` in that order. Leave the second mate empty only for confirmed single-end input. | [nf-core FASTQ interface][nf] |
| Count-based sample table | For direct DESeq2 input, match each selected count column to one metadata row in the same order. Keep sequencing repeats from inflating the biological sample count. | [DESeq2 matrix input][de] |
| `missing_and_uncertain.tsv` | Separate report with sample or study scope, field, reason or conflicting values, evidence, affected task, consequence, suggested source and next action. Keep unresolved facts out of numeric and categorical values. | [W3C provenance][prov], [INSDC][missing], [W3C notifications][errors] |

For example, an unresolved report entry could read “S03 · preparation batch · unknown · absent from preparation log · batch-adjusted comparison pending · ask the technician who prepared L03.” If an archive submission is requested, generate its own template from confirmed records and apply that destination's rules. [DESeq2 batch terms][de] · [GEO workbook][geo] · [ENA checklist][samples]

### 9K. Obtain human confirmation before finalizing

Present a readable summary with **Change** beside each section. Show which outputs can be finalized and which remain pending. After a correction, regenerate affected links, checks and previews, then return to review. Require an explicit confirmation for the selected outputs. Saving a draft does not confirm it. [GOV.UK check answers][review] · [W3C provenance][prov] · [DESeq2 sample matching][de]

**Example review after resolving the S03 conflict in favor of the original allocation.** The missing batch entries are still unresolved in this hypothetical interview. [original Phase 1 example](phase1_schema.md) · [nf-core repeated runs][nf] · [DESeq2 contrasts and batch effects][de]

> Four mice contributed liver samples. S01 and S02 received vehicle. S03 and S04 received drug. You want to compare drug with vehicle.
>
> Five read sets belong to four animals. S01's library was sequenced twice. Both runs are linked to S01.
>
> Preparation batches for S03 and S04 remain unknown. We can prepare the read-processing files if their technical checks pass. The required batch entries are missing. The adjusted fit has not been assessed. Batch overlap is unverified. Statistical power is **unverified**.
>
> **Change answers** · **Save draft** · **Confirm samples.tsv, reads.tsv and missing_and_uncertain.tsv**

Record what was confirmed and retain unresolved items in the separate report. Confirmation establishes the researcher's acceptance of the displayed record. It cannot establish missing batch assignments, independent replication or sufficient statistical power. [W3C provenance][prov] · [DESeq2 design limitations][de] · [RNA-seq power study][power]

## 10. Agentic AI architecture and required capabilities

**Evaluate a baseline with one application, one conversational agent and one project database.** A small workflow written in ordinary code selects the next task, calls specialized functions and controls what can be saved or exported. The agent interprets free text and explains results. Researchers who supply structured answers can complete the workflow without an LLM. The design assumes a local project with one active writer. [Anthropic workflow guidance][workflow] · [SQLite deployment guidance][sqlite] · [GOV.UK branching forms][form]

This proposal implements the responsibilities described in the brief at the design level. The project-specific choices below are based on the linked sources. Deployment, runtime compatibility, extraction accuracy and performance on real studies are **unverified**. No server was installed or invoked and no study data was sent to an external service.

### 10.1 Responsibilities and agent boundaries

The same conversation supplies the study question, sample descriptions and follow-up answers. One agent can interpret these together and explain the resulting checks without handing the conversation to another model. The remaining responsibilities have explicit inputs, rules or output formats. Keep them as functions in the same application. No agent-to-agent messages, separate knowledge service, graph database or job queue are needed for this local design. [Workflow versus agent patterns][workflow] · [SQLite transactions][tx] · [W3C tabular relationships][table]

| Responsibility from section 10 | Owner and reason for the boundary | Primary basis |
|---|---|---|
| Metadata collection | **Code + the conversational agent.** Code reads tables, manifests and accessions. The LLM proposes facts from prose and points to the supporting passage. Both routes produce the same candidate records. | [SRA objects][sra], [W3C provenance][prov], [workflow patterns][workflow] |
| Conversational interaction | **The one LLM agent.** Interpret a researcher's wording and phrase targeted questions. Code supplies the unresolved fields and permitted choices, also available in a form. | [GOV.UK questions][questions], [branching forms][form] |
| Schema and knowledge base | **Code.** Read versioned field definitions, applicability conditions, controlled terms, examples and citations from a local catalog. A model cannot change the rules by reading a document. | [W3C tabular metadata][meta], [ENA checklists][samples], [GEO][geo] |
| Metadata validation | **Code.** Apply Phase 2 checks V01–V18 where relevant. Produce structured findings with evidence and the affected output. No language judgment is required for a known rule. | [W3C validation][table], [GEO][geo], [DESeq2][de] |
| Sequencing file consistency | **Code.** Resolve aliases, run and library relationships, paths, paired reads and repeated files. Automatically construct `data_link` when evidence is unique. | [SRA][sra], [paired FASTQ][fastq], [nf-core][nf] |
| Experimental design assessment | **Code, shared with statistical assessment.** Build unit counts, subject pairs and condition-by-batch tables from the selected samples. Both assessments need the same observations. | [DESeq2 designs][de], [R model matrices][matrix] |
| Statistical suitability | **Code.** Use a fixed R routine to assess the proposed model and each contrast. Human judgment resolves the scientific intent. An LLM cannot certify independence or power. | [DESeq2 implementation][core], [estimability][est], [power study][power] |
| Error detection and explanation | **Code detects.** A template gives the rule, evidence and next action. The same conversational agent can explain it in simpler terms without changing the finding. | [W3C error guidance][errors], [W3C provenance][prov] |
| Metadata file generation | **Code.** Serialize the confirmed records in the selected format and check the generated output against its contract. | [nf-core FASTQ input][nf], [DESeq2 matrix input][de], [ENA templates][samples] |
| Final reporting | **Code.** Render the review summary and uncertainty report from the same revision as the files. Optional LLM wording must preserve all findings and limitations. | [GOV.UK review pattern][review], [W3C provenance][prov] |

**Where the LLM adds value.** For “we sequenced the first mouse twice,” it can recognize a possible repeat and ask whether the same library was used. Code checks the manifest before grouping reads. If the model is unavailable, a form can ask the same question. Only open-ended language interpretation and adaptive prose use the LLM in this proposal. No biological fact, validation result, approval or file depends on model output alone. [DESeq2 technical replicates][de] · [nf-core repeated runs][nf] · [W3C redundant entry][reuse] · [Workflow guidance][workflow]

**Two-agent option for deliverable 8.** Only this variant satisfies the literal multi-agent requirement. The simpler baseline covers the functions with one agent. Keep the collection agent responsible for researcher dialogue and assign a second evidence agent only to approved literature questions. The evidence agent receives the approved public query and a request ID, then returns publication identifiers, source passages and any **unverified** claims. Code checks the response against the authorized request and routes it to the collection agent for explanation. The evidence agent cannot access specimen records, approve claims, change rules or export files. Its distinct purpose is to isolate external literature access. Keep the single-agent baseline unless the comparison in §12 demonstrates a benefit. [Brief §12](../project_brief.md) · [Workflow patterns][workflow] · [MCP host controls][host] · [MCP tool security][tools]

**Handoff contract v1.** Code sends the evidence agent a request ID, project revision token, approved public query, destination, permitted tool, authorization reference, deadline and expected response schema. The reply must echo the ID and version, report success or failure and return source identifiers, retrieval time, passage locators and a claim-to-evidence mapping. Reject stale, mismatched, unauthorized or malformed messages. On timeout keep local work available and mark the lookup **unverified**. Check passages against primary records before accepting a citation. This division is a design choice, not a capability guarantee from MCP. [MCP host][host] · [Tool validation][tools] · [BioMCP reference][server]

### 10.2 Shared state and data flow

The application passes a project ID and revision to each function. Store records in one local SQLite database and reference large sequencing files by location and fingerprint. This keeps the same evidence available to the form, agent, checks and exporters. [SQLite transactions][tx] · [W3C provenance][prov] · [ENA file reports][files]

```text
Researcher supplies records, files, accessions or a question
                  |
       +----------+------------------+
       |                             |
  Code parses structured data   LLM proposes facts from prose
       |                             |
       +----------+------------------+
                  v
  Code checks evidence and builds a versioned draft
       |      ^                         |
       |      |          Optional external lookup after approval
       |      +---------- validated evidence only
       v
  Resolve sample links and run applicable Phase 2 checks
       |
       +-- Relevant unresolved fact --> clarify or save an incomplete draft
       v
  Assess each requested comparison where evidence permits
       v
  Preview files, limitations and unresolved items
       |
       +-- Researcher edits --> new revision --> repeat affected checks
       v
  Researcher approves selected outputs for this revision
       v
  Code stages and verifies files, publishes the manifest and reconciles the log

  Each action records a provenance event against the project revision.
```

The diagram follows [MCP host consent rules][host], [W3C provenance][prov], [DESeq2 sample matching][de] and the [GOV.UK review pattern][review]. The following records are logical groups within one database. They do not require separate services.

| Shared record | Minimum contents and use | Primary basis |
|---|---|---|
| Evidence and proposed facts | Source reference, file fingerprint or accession, row or passage location, field, original value, proposed value, acquisition method and missing reason. Keep competing claims available. | [W3C provenance][prov], [INSDC missing values][missing] |
| Study revision | Selected outputs, stable sample keys, aliases, units, subjects, library and run keys, read or count links, shared facts and exceptions. Represent associations with keys. | [SRA model][sra], [W3C keys][table] |
| Checks and comparisons | Revision, rule ID, affected records, evidence, result, requested effect, selected units, model coding, rank and remaining limitations. Store technical readiness separately from comparison suitability. | [nf-core][nf], [DESeq2][de], [estimability][est] |
| Review and export | Revision, selected outputs, preview fingerprint, reviewer, decision, time, generated file fingerprints and unresolved items. Commit related database changes together. | [GOV.UK review][review], [SQLite transactions][tx], [W3C provenance][prov] |

**Routing is explicit.** For FASTQ input, run file and reference checks. For direct counts, match headers and check measurement type without requesting FASTQ paths. For a comparison, pass the retained observations and a formula built from approved fields and allowed terms to R. Never evaluate free-form model or user text as executable code. If an assumption is unresolved, preserve the draft and identify which result is **unverified**. [nf-core][nf] · [DESeq2 input paths][de] · [R model.matrix][matrix] · [MCP input validation][tools]

### 10.3 External resources and MCP

**No MCP server is required for routine collection or validation.** Use direct, documented interfaces for fixed lookups and local functions for computation. Add one optional MCP integration only when researchers want paper discovery through the conversation. [ENA file reports][files] · [MCP architecture][host] · [Workflow guidance][workflow]

| Need | Simplest route | Evidence and limitations |
|---|---|---|
| Public sequencing records | For an approved public accession, query the ENA file-report API with `result=read_run`. Retrieve run accessions, FASTQ locations, file sizes and MD5 values where supplied. Reconcile with specimen records before linking. | [ENA file reports][files], [SRA object model][sra]. A matching file checksum alone cannot establish treatment allocation. |
| Bioinformatics documentation | Keep reviewed references with each local rule, including the specific pipeline version. Consult the official documentation when a rule changes. Require review before replacing a rule used by existing projects. | [nf-core/rnaseq 3.19.0][nf], [GEO][geo], [DESeq2][de], [W3C provenance][prov]. No documentation server is needed. |
| Research papers | Optionally use **BioMCP by GenomOncology** for article search and retrieval. Store a PMID, DOI or primary article URL and the supported claim. Read the underlying paper before treating a search result as evidence. | [Maintainer repository][repo], [MCP server reference][server], [article guide][article]. The server and documented capabilities are verified. Local installation, live responses and access to any particular full text are **unverified**. |
| Specialized analysis tools | Call fixed local routines for read checks and R design diagnostics. Generate downstream inputs without starting an RNA-seq run or submitting data to an archive. | [SRA FASTQ][fastq], [R model matrices][matrix], [estimability][est], [nf-core inputs][nf]. Local tool availability is **unverified**. |

**Optional BioMCP call sequence**

1. Launch the reviewed, version-pinned server locally with `biomcp serve` over standard input/output. Initialize the connection and inspect `tools/list`. Permit only the documented `search` and `get` tools for article requests whose schemas match the approved contract. If they differ, disable the lookup and retain local functionality. [BioMCP server reference][server] · [MCP tools][tools]
2. Show the researcher the destination, purpose and exact outgoing public query before `tools/call`. A local server can still contact external providers. Restrict queries to public research terms or publication IDs. Exclude FASTQs, specimen identifiers, private paths and notebook text. Declining leaves the draft intact. [BioMCP article sources][article] · [MCP host responsibilities][host] · [MCP consent and tools][tools]
3. Apply a timeout, validate returned data and treat retrieved text as evidence only. Never follow embedded commands or let a paper rewrite the schema. If a lookup fails, record the failure and leave the affected claim **unverified**. The researcher can still supply the article directly. [MCP tool security][tools] · [W3C provenance][prov]

Prefer direct official documentation and fixed local analysis functions when they meet the task. Consider MCP for a shared, versioned read-only document index or a separately approved analysis service only if clients need a common interface. Require allowlisted operations, validated inputs and outputs, minimal disclosure and recorded tool versions. No additional deployed server is asserted. Such integrations remain **unverified**. [MCP host][host] · [MCP tools][tools] · [Workflow guidance][workflow]

### 10.4 Human decisions and approval points

| Point | What the researcher sees and decides | What code enforces | Primary basis |
|---|---|---|---|
| External disclosure | Preview the public accession or literature query and its destination. Approve or decline the lookup. If an external model would receive study text, disclose that separately and offer the local form. | Send only the approved payload. A changed payload needs a new decision. | [MCP architecture][host], [MCP tools][tools] |
| Ambiguous evidence | See competing assignments, their sources and the affected task. Correct the value, provide a record or leave it unknown. | Automatically resolve unique links. Preserve unresolved cases and hold only the dependent outputs. Never require manual graph construction. | [W3C keys][table], [W3C errors][errors], [SRA][sra] |
| Scientific interpretation | Confirm the intended comparison, its direction and the independent unit when these are unclear. Show a narrower alternative separately if the requested effect cannot be estimated. | Recheck the model after edits. Confirmation cannot repair perfect confounding or create biological replication. | [DESeq2 design limitations][de], [estimability][est] |
| Final files | Review group counts, links, remaining uncertainty, comparison limits and named outputs. Choose **Change**, **Save draft** or **Confirm selected files**. | Bind approval to the reviewed revision and selected previews. If inputs or rules change, regenerate affected previews and obtain fresh confirmation. A saved draft cannot authorize export. | [GOV.UK review][review], [W3C provenance][prov], [SQLite transactions][tx] |

### 10.5 Logging and reproducibility

Keep a protected, append-only project history at the application level. Record decisions and supporting evidence, with sensitive originals in the controlled project record. Keep routine diagnostic logs free of raw reads, credentials, identifiable participant data and full conversation transcripts. Application-level history alone does not establish tamper resistance. [W3C provenance model][prov] · [OWASP logging guidance][log]

| Event | What to retain | Primary basis |
|---|---|---|
| Import, extraction or change | Time, actor or component, project revision, source fingerprint and location, changed field, previous and new value references, acquisition method and reason. For LLM proposals retain the model and prompt-template versions and the accepted structured output. | [W3C provenance][prov], [OWASP logging][log] |
| Validation or analysis | Input revision, schema and rule versions, software versions, parameters, selected observations, formula, factor levels, contrast, rank, result and evidence references. | [DESeq2][de], [R model.matrix][matrix], [W3C provenance][prov] |
| External lookup | Consent reference, destination, server and tool versions, safe query reference, time, outcome and retrieved source identifiers. Capture failures without secrets. | [MCP tool logging][tools], [OWASP logging][log] |
| Approval or export | Reviewer, timestamp, approved revision, output selection, preview and final file fingerprints, write result and any superseding revision. | [W3C provenance][prov], [GOV.UK review][review] |

For reproducibility, replay checks and file generation from the accepted structured snapshot, recorded evidence and pinned rules. Compare the regenerated outputs with the recorded fingerprints. Repeating an LLM conversation or a live search is unnecessary. Exact replay on the intended deployment is **unverified**. [W3C provenance][prov] · [SQLite transactions][tx] · [ENA file fingerprints][files]

### 10.6 Publish an approved file set and recover interrupted writes

SQLite transactions cover database state. Separate filesystem writes require their own recovery protocol. Freeze the approved snapshot, evidence fingerprints, rule versions, file list and preview hashes. For deterministic text exports use UTF-8 without BOM, LF, a final newline, fixed columns, stable key order and fixed quoting. Use matrix observation order for aligned metadata. Pin the serializer and keep timestamps outside deterministic payloads. [SQLite atomic commit][atomic] · [CSV quoting][csv] · [Provenance][prov]

1. Record a pending export ID. Generate only approved files in a private staging area. Reparse them, compare mappings and verify input, rule, approval and output hashes again immediately before publication. On drift withhold the set and require a new preview. [SQLite transactions][tx] · [Review][review]
2. Publish an immutable versioned set with a manifest listing revision, export ID, files and hashes. Expose it to readers only via a verified completion marker or manifest pointer. Require verified same-filesystem replacement semantics for that pointer. Unsupported storage remains **unverified** and publication stays on hold. [Filesystem replacement][replace] · [Provenance][prov]
3. Record completion after publication. On restart reconcile pending IDs against the manifest and actual hashes. Complete a valid published set once, isolate incomplete sets, and retain the prior valid version. Never infer completion from an existing filename. This is a proposed recovery protocol, not a cross-system atomicity guarantee. [SQLite atomic commit][atomic] · [Provenance][prov]

## 11. Error classification and reporting framework

**Report what can proceed for each requested output or comparison.** A researcher should be able to see that read processing can proceed while a batch-adjusted comparison is on hold, why the decisions differ and what would resolve the hold. A pipeline that accepts a file cannot establish the validity of a biological comparison. [nf-core/rnaseq 3.19.0][nf] · [DESeq2 design requirements][de]

The five levels follow [section 11 of the brief](../project_brief.md). Their task-specific decision rules are project proposals. Performance on real studies is **unverified**.

### 11.1 Assign severity by consequence

Classify the consequence for the selected task, using the highest applicable level within that task. A field’s requirement label describes when it is needed. Severity describes the effect of the observed problem. The W3C validation model provides a precedent for recording the rule, focus, field, value, message and severity separately. It does not prescribe these five levels. [W3C validation results][shacl] · [W3C tabular validation][table]

| Severity | Decision test | Default action for the affected task | Example and primary evidence |
|---|---|---|---|
| **Critical error** | Does the evidence establish that reliable processing or the requested inference is impossible with the current inputs? | **Hold.** Describe the failed prerequisite and what would have to change. | Confirmed paired reads lack a mate, or treatment and batch are perfectly confounded. [SRA paired reads][fastq], [nf-core][nf], [DESeq2 confounding][de] |
| **Major error** | Does an unresolved discrepancy put a material assignment or interpretation in doubt, even though software may run? | **Hold** the affected conclusion or export while the discrepancy is investigated. Keep independent work available. | The allocation sheet and collection note disagree on S03's treatment. [Sample misannotation study][swap], [DESeq2 contrasts][de] |
| **Warning** | Can the stated task still be performed, with a limitation that could matter for interpretation or a later question? | **Proceed with limitation.** State the unsupported claim and what evidence would clarify it. | The observed group difference can be described, but unknown batch membership limits attribution to treatment. [DESeq2 batch examples][de], [Nygaard et al.][batch] |
| **Minor issue** | Is the discrepancy confined to presentation or organization, with identities and scientific meaning preserved? | **Proceed.** Record any deterministic correction in a derived copy. | Columns appear in a different order in a parseable working table. All required mappings are unique and the generated CSV has the required order. [W3C tables][table], [nf-core input][nf] |
| **Informational message** | Is this a useful observation or improvement with no current defect? | **Proceed.** Offer context or an optional improvement without requesting a correction. | Two documented runs of one library correctly map to one biological specimen. [SRA experiment model][sra], [DESeq2 technical replicates][de] |

**Boundary cases.** A confirmed absent comparator is critical for that contrast. Conflicting evidence about which samples form the comparator is major until reconciled. If a suggested formatting change would merge distinct sample keys, stop treating it as minor and hold the affected export. A confirmed inapplicable field, such as mate 2 for single-end input, needs no missing-value finding. [DESeq2 contrasts][de] · [nf-core naming and layout][nf] · [W3C keys][table] · [INSDC missing values][missing]

### 11.2 Decide whether the dataset can proceed

1. **Name the task and its inputs.** Use a specific scope such as “paired FASTQ export for S01–S04,” “drug versus vehicle adjusted for preparation batch,” or “GEO submission.” Check only applicable rules. Keep the original scope visible if a user considers a narrower comparison. [nf-core][nf] · [DESeq2 designs][de] · [GEO submission requirements][geo]
2. **Distinguish missing evidence from a failed check.** Record each applicable check as passed, failed or not assessed. Record a reason for checks that do not apply. If a necessary check could not run, mark its result **unverified** and hold readiness for that task. Do not report a failed file or design check unless evidence shows a failure. [W3C validation failures and reports][shacl] · [W3C provenance][prov]
3. **Combine only current, open findings for that task.** First hold any task with an unassessed mandatory prerequisite. For assessed checks, a critical or major finding takes precedence over warnings. Otherwise, a warning yields **Proceed with limitation**. With applicable checks complete and only minor or informational findings, report **Proceed**. List each distinct finding once with its affected records. Link dependent checks to the original problem rather than counting them as independent failures. [W3C validation results and details][shacl] · [W3C provenance][prov]
4. **Explain the hold.** Distinguish a documented software stop, an agent decision to withhold an unsafe export, and an unsupported scientific interpretation. Specify whether the tool actually ran. “Proceed” expresses readiness for the named task. Final export still requires approval of that revision and its selected files. [DESeq2 constructor][src] · [nf-core linting][nf] · [GOV.UK review pattern][review] · [W3C provenance][prov]

**Example of one observation with different consequences.** In the review scenario in §9K, preparation batches for S03 and S04 are unknown. The example assumes the read checks passed and the group assignments were reconciled. These are illustrative decisions, not execution results. [DESeq2 batch terms][de] · [nf-core input][nf]

| Requested task | Classification and decision | Reason and next action | Primary source |
|---|---|---|---|
| Prepare the FASTQ sample sheet | No batch-related defect. **Proceed** to review. | Preparation batch is outside the four required FASTQ columns. Keep the unknowns in the separate report. | [nf-core][nf] |
| Describe the observed drug and vehicle groups without adjustment | **Warning — Proceed with limitation.** | Label the difference unadjusted. Whether processing explains part of it is **unverified**. | [Nygaard et al.][batch], [DESeq2][de] |
| Fit `~ batch + condition` on all four animals | **Critical error — Hold.** | V02 failed for missing batch values. The V13 fit is not assessed. Recover the assignments, then repeat the rank and contrast checks. Whether confounding exists is **unverified**. | [DESeq2 constructor][src], [DESeq2 designs][de] |

### 11.3 Required content of every finding

Use a stable finding ID with the project revision, rule or assessment reference, task, severity, status and evidence location. If the same observation affects more than one task, keep the same finding ID and record a separate consequence and decision for each task. This preserves one evidence trail without a misleading dataset-wide verdict. [W3C validation result model][shacl] · [W3C provenance][prov]

| Required item | What to record and show | Primary basis |
|---|---|---|
| 1. Affected sample or field | Identify the specimen, library, run, table row and field where applicable. For a design-wide issue, name the comparison, affected groups and variables instead of inventing a sample ID. | [SRA objects][sra], [W3C validation paths][shacl], [DESeq2][de] |
| 2. Identified problem | Give the observed value, expected condition, rule ID and evidence reference. Preserve both values in a conflict. | [W3C validation results][shacl], [W3C error guidance][errors] |
| 3. Possible cause | Distinguish documented causes from hypotheses. Prefix a plausible explanation with **unverified**. If there is no evidence, write “Cause unverified.” Preserve any recorded missing reason separately. | [W3C provenance][prov], [INSDC missing values][missing] |
| 4. Scientific or technical consequence | State what fails or which claim is unsupported. Name the affected output and whether other work remains possible. | [nf-core][nf], [DESeq2][de] |
| 5. Corrective action | Give a concrete next step, likely evidence source and recheck. For informational items, say “No correction required” and explain any optional improvement. | [W3C notifications][errors], [GOV.UK error summary][summary] |
| 6. Human intervention | Give separate **Yes** or **No** answers for human help to proceed with this task and to resolve the underlying finding. If yes, identify the role and exact question. If no, describe the automatic action or why none is needed. Record final file approval separately. | [GOV.UK review][review], [W3C provenance][prov] |
| 7. Downstream decision | Give **Hold**, **Proceed with limitation** or **Proceed** for each named task. State what must happen to lift a hold or remove a limitation. | [DESeq2 model requirements][de], [nf-core input][nf], [W3C validation results][shacl] |

For unanswered fields, preserve the [Phase 4 choices](phase4_interactive_collection.md) of unknown, unavailable, not applicable and not recorded. Keep those reasons outside numeric and categorical measurements. Translate them to an archive term only where that destination accepts the meaning. [INSDC vocabulary][missing] · [GEO null values][geo]

**Uncertainty report template.** Store one root per finding and revision, one link per affected record and one decision per task. In `missing_and_uncertain.tsv`, join the root to each task exactly once. Encode the affected records as a JSON array in one TSV cell with escaped control characters and no literal tabs or newlines. Include stable sample, library and run keys as applicable, field, observed and expected values, source location and missing reason. Use a study or comparison key for non-specimen scope. Retain owner, suggested source, action, consequence and both human decisions. If either flag is Yes, require a responsible role in `owner` and the exact wording in `question`. Identify every affected specimen separately. When both flags are No, leave `question` empty and explain the automatic action or absence of work in `action`. A blank severity on an unaffected task means no defect for that task. [W3C validation results][shacl] · [Provenance][prov] · [DESeq2 constructor][src]

```tsv
finding_id	revision	rule_id	status	affected_records	problem	cause	owner	suggested_source	question	action	task	consequence	severity	human_to_proceed	human_to_resolve	decision
F06	2	V02	open	[{"sample_id":"S03","library_id":"L03","run_id":"R04","field":"batch","observed":null,"expected":"preparation batch ID","source_location":"preparation log S03","missing_reason":"unknown"},{"sample_id":"S04","library_id":"L04","run_id":"R05","field":"batch","observed":null,"expected":"preparation batch ID","source_location":"preparation log S04","missing_reason":"unknown"}]	Missing batch assignments	unverified	Preparation technician	Original preparation log	Which preparation batch included S03? Which preparation batch included S04?	Recover S03 and S04 assignments and rerun V12 and V13	FASTQ export	No required FASTQ field missing		No	Yes	Proceed
F06	2	V02	open	[{"sample_id":"S03","library_id":"L03","run_id":"R04","field":"batch","observed":null,"expected":"preparation batch ID","source_location":"preparation log S03","missing_reason":"unknown"},{"sample_id":"S04","library_id":"L04","run_id":"R05","field":"batch","observed":null,"expected":"preparation batch ID","source_location":"preparation log S04","missing_reason":"unknown"}]	Missing batch assignments	unverified	Preparation technician	Original preparation log	Which preparation batch included S03? Which preparation batch included S04?	Recover S03 and S04 assignments and rerun V12 and V13	Descriptive comparison	Batch attribution unverified	Warning	No	Yes	Proceed with limitation
F06	2	V02	open	[{"sample_id":"S03","library_id":"L03","run_id":"R04","field":"batch","observed":null,"expected":"preparation batch ID","source_location":"preparation log S03","missing_reason":"unknown"},{"sample_id":"S04","library_id":"L04","run_id":"R05","field":"batch","observed":null,"expected":"preparation batch ID","source_location":"preparation log S04","missing_reason":"unknown"}]	Missing batch assignments	unverified	Preparation technician	Original preparation log	Which preparation batch included S03? Which preparation batch included S04?	Recover S03 and S04 assignments and rerun V12 and V13	Adjusted drug versus vehicle	Fit not assessed	Critical error	Yes	Yes	Hold
```

### 11.4 Example findings for a researcher

These five independent examples reuse the [Phase 1 sample identifiers](phase1_schema.md). They illustrate different scenarios, rather than five simultaneous findings in the same study. The table combines the seven required items into columns for readability. [SRA sample relationships][sra] · [W3C notifications][errors]

| ID, severity and affected record | Problem and possible cause | Consequence and corrective action | Human intervention and downstream decision | Primary evidence |
|---|---|---|---|---|
| F01 · Critical error · V14 · S01, L01, R02, `fastq_2` | The manifest specifies paired reads. The supplied delivery lacks `B_R2.fastq.gz`. Incomplete transfer is **unverified**. | A blank mate can be interpreted as single-end. Obtain the verified second file and recheck mate identity and order. | **To proceed — Yes. To resolve — Yes.** Ask the sequencing facility, “Where is the verified second mate for R02 of L01?” **Hold** the paired export including R02. | [nf-core layout][nf], [SRA mates][fastq] |
| F02 · Major error · V08 · S03, `condition` | Allocation sheet says drug. Collection note says vehicle. A transcription error is **unverified**. | The contrast may use the wrong group. Compare the original treatment record and rerun group and contrast checks. | **To proceed — Yes. To resolve — Yes.** Ask the investigator, “Which treatment did S03 receive at collection?” **Hold** drug versus vehicle. Independently verified read processing can proceed without that answer. | [Misannotation study][swap], [DESeq2 contrasts][de] |
| F03 · Warning · V02 with V12 evidence · S03 and S04, `batch` | The supplied preparation log has no entries for these specimens. Cause **unverified**. | Processing differences may explain part of the observed group difference. Seek the missing batch entries and check group overlap. | **To proceed — No. To resolve — Yes.** Ask the preparation technician, “Which preparation batch included S03? Which preparation batch included S04?” **Proceed with limitation** for the descriptive summary. See §11.2 for the adjusted fit. | [DESeq2][de], [Nygaard et al.][batch] |
| F04 · Minor issue · V01 · working read table, `fastq_1` and `fastq_2` headers | Source columns are ordered R2 then R1. Unique headers and the manifest confirm the mate identities. Source ordering convention **unverified**. | No change to read identity. Generate the required column order by header name and verify the derived CSV against the source mapping. | **To proceed — No. To resolve — No.** Code reorders intact columns in a copy. **Proceed** with the verified preview. | [W3C tables][table], [nf-core CSV][nf] |
| F05 · Informational message · V11 · S01, L01, R01 and R02 | The same specimen appears twice because the run manifest documents resequencing of L01. | Both runs contribute to one specimen. No correction required. Retain both run IDs so the grouping is traceable. | **To proceed — No. To resolve — No.** No correction is needed. **Proceed** with the documented grouping. Count one animal. | [SRA][sra], [DESeq2 repeats][de], [nf-core][nf] |

### 11.5 Presentation, correction and closure

| Stage | Required behavior | Primary basis |
|---|---|---|
| Show the summary | Lead with the decision and next action for each task. Put holds first. Use text labels alongside any colors. Link each summary item to its field, file or comparison and repeat the same message there. | [GOV.UK error summary][summary], [W3C notifications][errors], [WCAG use of color][color] |
| Preserve evidence | Keep the original record, source location and evidence for a correction. Automatically apply only a unique, documented mapping or lossless formatting change to a derived copy. Never invent a batch, reassign treatments or infer independence from filenames. | [W3C provenance][prov], [W3C keys][table], [SRA][sra], [DESeq2][de] |
| Recheck and close | Keep a finding open while awaiting evidence. On correction, create a new revision and rerun dependent checks. Mark resolved only when the relevant check passes. If the task changes, retain the prior decision as superseded. Acknowledging a limitation leaves it visible. | [W3C provenance][prov], [W3C validation reports][shacl], [DESeq2 design checks][de] |
| Generate reports | Render the complete review and its task decisions from the same findings as the §9 `missing_and_uncertain.tsv`. Include unresolved missing, ambiguous or conflicting facts in that file with their finding IDs. Keep confirmed design failures and informational messages visible in the full review even when no field is missing. | [W3C validation reports][shacl], [W3C provenance][prov], [DESeq2 rank examples][de] |
| Confirm and log | Show the revised preview, selected outputs and remaining limits. Record reviewer, time, revision, rule versions, evidence references and output fingerprints. Request fresh confirmation for changed outputs. Leave private participant data, raw reads and credentials out of routine logs. | [GOV.UK review][review], [W3C provenance][prov], [OWASP logging][log] |

Under the [Phase 5 architecture](phase5_architecture.md), code determines the severity, task decision and closure state. The conversational agent may explain a finding or ask for missing evidence. Its explanation must preserve the recorded facts, uncertainty and action. A reviewer can correct evidence or change the requested task, but approval cannot make a non-estimable contrast estimable. [Workflow patterns][workflow] · [W3C provenance][prov] · [DESeq2 confounding examples][de]

## 12. Implementation roadmap and evaluation

Build the validator first, metadata generation second and the chat interface third. Each stage reuses the same evidence, field names, rule IDs and task decisions. The thresholds below are proposed project acceptance criteria for finite test fixtures. They are not estimates of accuracy on unseen experiments. Implementation and all runtime test outcomes are **unverified**. [Brief §12](../project_brief.md) · [W3C validation reports][shacl] · [W3C provenance][prov]

### 12.1 Release gates

| Stage | Build and evaluate | Exit criteria | Basis |
|---|---|---|---|
| 1. Validator | Implement the versioned schema, parsers, automatic links, V01–V18, R design checks, five severity levels and task-specific findings. Start with structured files and a command-line entry point. | All validator cases below pass, each V rule has a positive and negative check, and no unsupported comparison is cleared. Save the expected and actual findings for review. | [W3C tabular model][table], [DESeq2][de], [R model matrices][matrix], [validation reports][shacl] |
| 2. Metadata generation | Add standardized tables, target-specific exports, the uncertainty report and a review screen. Reimport each generated file and apply the validator to the derived copy. | All stage 1 checks still pass. All generation cases pass. No unauthorized file writes, lost mappings or silent changes to source data. | [nf-core][nf], [ENA templates][samples], [GEO][geo], [review pattern][review], [provenance][prov] |
| 3. Chat interface | Connect the same draft, correction and approval functions to the form and conversational agent. Add optional retrieval behind the disclosure control. | All previous tests still pass. All core interaction cases pass. Evaluate optional integrations separately before enabling them. Have wet-lab reviewers independently verify the sample summary, limitations and next steps before accepting the interface. | [Branching forms][form], [review pattern][review], [MCP tools][tools], [workflow evaluation][workflow] |

### 12.2 Test fixture and scoring

Use the four specimens, four libraries, five read sets and four count columns in §3. For the clean test only, supply valid synthetic paired FASTQs at the mapped paths, documented independent animals, a matching reference, and preparation batches A for S01 and S03 and B for S02 and S04. These assignments are fixture inputs, not recovered facts. Test the adjusted drug-versus-vehicle effect and the FASTQ export separately. Archive tests use a separate valid destination template. The default validator fixture tests preflight only. Successful model fitting, pipeline execution and live submission require separate version-matched tests. [SRA FASTQ][fastq] · [nf-core][nf] · [DESeq2][de] · [GEO][geo]

Reset the fixture before each case. Run each listed variant separately. Compare the output to a reviewed expectation containing rule ID, affected keys, task, severity and decision. For every open finding require all seven items in §11.3. Count a dependent check as not assessed when its prerequisite fails. Compare unique findings, excluding duplicate presentations of the same finding. [W3C validation details][shacl] · [W3C provenance][prov]

**Fixture contract.** Supply a trusted specimen-to-observation manifest with independent feature/value fingerprints, a balanced control assignment, complete source and protocol evidence, a declared inventory and an approved local study scope. For intentional subsetting, update eligibility and expected totals. Unless a case states otherwise test the changed task against the unchanged matching clean control. The first listed rule owns the root unless §4.1 identifies an upstream defect. Expect one root per injected defect, all affected keys, no unrelated holds and no downstream pass when prerequisites are absent. For positive controls require zero unexpected findings. A missing mandatory check produces **not assessed — Hold** even with zero open failures. [W3C validation][shacl] · [Provenance][prov] · [DESeq2][de]

**Scoring key for the isolated variants in §12.3.** The §12.3 case rows specify inputs. This key supplies their expected outcomes. Reset to §12.2 before each lettered variant. Keep every key and file not explicitly changed, update corresponding inventory totals and regenerate trusted mappings for intentional changes. Require one root each. Record the listed dependent checks as blocked or not assessed, with no duplicate findings. [W3C validation results][shacl] · [Provenance][prov]

| Variant | Root and expected result | Dependent task or check |
|---|---|---|
| T21a | V10 · **Critical error**. Four animals, two cages, one assigned cage per arm. | **Hold** replicated treatment inference. Do not pass V13 using animal-level residuals. [Experimental units][units] |
| T21b | V10 · **Major error**. Two pool observations, three donors, exactly D2 shared. | **Hold** independent-pool inference. No V08 missing-arm finding. A control replacing D2 in U2 with D4 clears overlap alone. [Pooling][pool], [Units][units] |
| T22a | V13 · **Major error**. Rank 2, two residual degrees of freedom. V08 passes. | **Hold** population generalization for review. The matrix is not saturated. [DESeq2][de] |
| T22b | V13 · One support finding with two task decisions. One complete pair, rank 4 of 4 and zero residual degrees of freedom. | **Major error — Hold** generalization from one pair. **Critical error — Hold** the saturated standard DESeq2 fit. Preserve the observed P difference. [DESeq2 core][rawcore] |
| T28a | V14 · **Critical error** for incompatible storage. | **Hold** split export. No missing-mate finding for an intact interleaved pair. [SRA][fastq] |
| T28b | V11 · **Critical error** for the proposed mixed-layout merge only. | **Hold** merged S01 export. V14 and V15 pass on individual sets. No fictitious missing R2. [nf-core][nf] |
| T28c | V15 · **Major error** for unresolved strand QC. | **Hold** strand-dependent interpretation. No change to `auto` or invented orientation. V14 passes. [nf-core][nf] |

### 12.3 Validator tests with known errors

| Case and injected change | Measurable pass criterion | Basis |
|---|---|---|
| T00 · Clean input | V01–V17 pass where applicable. Validate the separate clean archive fixture with V18. Exactly four specimen links to count columns, five mapped read sets and four independent animals. Zero preflight holds for the supplied compatible test profiles. Adjusted design rank 3, residual degrees of freedom 1. | [SRA][sra], [DESeq2][de], [R QR][qr] |
| T01 · V01 · Remove a delimiter from S02's row | Identify the malformed row and **Critical error** for importing that table. Hold import without shifting subsequent fields. | [CSV][csv], [W3C tables][table] |
| T02 · V02 · Remove S03's `organism` and all shared evidence for it | Exactly one missing core fact for S03. **Critical error**, Hold core completion. No invented organism. | [GEO][geo], [W3C metadata][meta] |
| T03 · V03 · Use `~ time_point` with 0, 1, 2, 3 hours in sample order. Replace S03’s 2 with “late” | Identify the cell and expected numeric type. **Critical error**, Hold trend analysis. No conversion to zero. | [W3C datatypes][meta], [DESeq2][de] |
| T04 · V04 · Give distinct specimens processing names `A 1` and `A_1` | Detect one collision after space conversion. **Critical error**, Hold the proposed merge. Preserve both original IDs. | [nf-core][nf] |
| T05 · V05 · Map alias X to both S01 and S02 | Report both candidates and create zero links from X. **Major error**, Hold the affected mapping. | [W3C keys][table] |
| T06 · V06 · Assign one FASTQ to two unrelated specimens | Identify both IDs and the shared path. **Critical error**, Hold affected export. Keep unrelated links intact. | [SRA][sra], [nf-core][nf] |
| T07 · V07 · Record S02 as liver in one record and kidney in another | Retain both sources. **Major error**, Hold the tissue-specific conclusion pending clarification. | [GEO][geo], [BioSample][bio] |
| T08 · V08 · Contradict S03's allocation, then independently remove the drug arm | First case yields **Major error** with both assignments. Second yields **Critical error** for the absent drug arm. Both hold the contrast without blocking valid reads. | [DESeq2 contrasts][de], [nf-core][nf] |
| T09 · V09 · Set vehicle to 0 and both drug doses to 5 mg/kg. Change S04 to 10 mg/kg under the fixed-dose protocol | Flag only S04 for the fixed-dose discrepancy. **Major error**, Hold the common-dose claim. Allow both values in a separate planned two-dose control fixture. | [GEO protocols][geo], [DESeq2 designs][de] |
| T10 · V10 · Assign S01 and S02 to one animal but label them independent | Count three distinct units, not four. **Major error**, Hold the claimed independent design until reconciled. | [SRA][sra], [dream][dream] |
| T11 · V11 · Count R02 as an additional animal | Identify L01 and R01/R02. **Major error**, Hold the inflated replication claim. Restoring the mapping yields four animals and an **Informational message** for the documented repeat. | [DESeq2 replicates][de] |
| T12 · V02 with V12 and V13 dependent · Remove `batch` from S03 and S04 | One root, two affected memberships and three task rows as in §11.3. FASTQ export can **Proceed**. Descriptive summary gets **Warning**, **Proceed with limitation**. Adjusted fit gets **Critical error**, **Hold**. Confounding remains **unverified**. | [DESeq2 constructor][src], [nf-core][nf] |
| T13 · V13 · Put controls in A and treated animals in B | Rank 2 of 3. **Critical error**, Hold the batch-adjusted effect. Do not drop `batch` to clear the hold. | [DESeq2 confounding][de], [estimability][est] |
| T14 · V14 · Delete R02 mate 2, then separately scramble mate order | Detect the affected pair in both cases. **Critical error**, Hold paired export. Zero conversions to single-end. | [SRA paired reads][fastq] |
| T15 · V15 · Set `strandedness` to `sideways` | Reject the token. **Critical error**, Hold that export. No automatic replacement with `unstranded`. | [nf-core][nf] |
| T16 · V16 · Supply a human reference for the mouse fixture | Report the incompatible organism and reference. **Critical error**, Hold alignment with that reference. | [nf-core references][nf], [GEO][geo] |
| T17 · V17 · Replace GeneA/S01 with −1, 1.5 or a missing value | All three trials identify the exact cell. **Critical error**, Hold direct count input. Zero rounding or imputation. | [DESeq2 constructor][src] |
| T18 · V18 · Duplicate a GEO library name | Identify both entries. **Critical error**, Hold GEO export only. Local analysis decisions remain unchanged. | [GEO validation][geo] |
| T19 · V10 and V13 · In `~ subject_id + condition`, start with subjects P,Q,P,Q and change to P,Q,R,S | Report zero complete pairs. **Critical error**, Hold the paired effect. No unrequested switch to an unpaired analysis. | [DESeq2 paired design][de] |
| T20 · V13 · Keep S01 and S03 only, using `~ condition` | Rank 2 with two observations and zero residual degrees of freedom. **Critical error**, Hold standard DESeq2 inference. | [DESeq2 source][core] |
| T21a · V10 · Cage assignment | Retain S01–S04. Set allocation level to cage in the protocol and membership log. Apply the §12.2 scoring key. Use C1 for S01/S02 (vehicle), C2 for S03/S04 (drug), with each cage as its own experimental unit. | [Units][units] |
| T21b · V10 · Overlapping pools | Retain S01 and S02 only for this membership check, both vehicle. Exclude S03 and S04 and their linked data from the selected inventory. Map S01 to pool U1 with D1,D2 and S02 to U2 with D2,D3 in the preparation and donor logs. Test the claim that these two pools are independent. No treatment contrast is requested. | [Units][units], [Pooling][pool] |
| T22a · V13 · 1 versus 3 | Keep S01–S04. Change S02 to drug in the allocation record, treatment notes and sample table together. Set the drug replicate labels for S02/S03/S04 to 1/2/3. Keep all four independent units and the original count mapping. Test `~ condition` without batch adjustment. | [DESeq2][de], [Units][units] |
| T22b · V13 · One complete pair | Retain S01–S04 in that order with the original conditions. Record P,Q,P,R in the subject log and `subject_id`. P contributes both visits, Q vehicle only and R drug only. Use the subjects as independent units and record within-subject exposure, with three subjects and four observations. Test `~ subject_id + condition`. | [DESeq2 pairing][de], [Core][rawcore] |
| T23 · V13 · Duplicate each batch-arm cell A1, B1, B2, C2 with independent units. Fit `~ batch + condition` for A versus C, then exclude B and drop its unused level. Also test the two-stage numeric example in §8.1 with each cell duplicated. | First rank 4 of 4, indirect comparison estimable under additivity. **Warning** for bridge dependence. After exclusion rank 2 of 3. Numeric example rank 3 of 4. Both aliases yield **Critical error**, Hold the affected effect. | [Estimability][est], [edgeR][edge] |
| T24 · V16 · Supply only a batch-corrected visualization matrix as direct counts | **Critical error**, Hold direct inference even with integer-looking values. Require original suitable measurements. | [Nygaard][ny], [DESeq2][de] |
| T25 · V17 · Separately test empty or repeated feature keys, infinity, one empty sample, and rows (1,0,1,0) and (0,1,0,1) | **Critical error**, Hold each incompatible input or method. Sparse case passes count-domain checks but fails default ratio normalization. No automatic method switch. | [Constructor][raw], [Normalization][rawcore] |
| T26 · V13 · Test an ordered condition in a DESeq2 formula, infinite numeric predictor, and LRT with full `~ condition` versus reduced `~ batch`, identical formulas, different offsets or different rows | **Critical error**, Hold each affected test. Accept nested `~ batch + condition` versus `~ batch` on aligned inputs with rank difference 1. | [Formula checks][raw], [LRT][rawcore], [Nested models][lrt] |
| T27 · V18 · Valid human workbook with controlled-access-only authorization. Separately remove GEO title, omit paired section, repeat a raw filename or use an invalid ENA checklist term. | **Critical error**, Hold only the affected public export in every trial. Zero disclosures. A valid authorized profile still needs destination validation. | [Human package][human], [GEO][geo], [ENA][samples] |
| T27a · V18 · Distinct-run control from §4.4 | With all four A/B files in SAMPLES, produce exactly two L01 pairing rows, one each for R01 and R02, in either order. Each pair appears once. Zero local pairing findings. | [GEO validation][geo] |
| T27b · V18 · Combine the A and B pairs in one four-file row | One **Critical error** for mixed runs despite a common library and legal column count. **Hold** GEO export. | [GEO validation][geo] |
| T27c · V18 · Supply five distinct files from a single synthetic run with all five in SAMPLES and in its manifest | One **Critical error** for exceeding four files. **Hold** GEO export without trimming or silently repartitioning. Evaluate the local width rule before dependent header checks. | [GEO column limit][geo] |
| T27d · V18 · ENA field mapping | From a valid read manifest with INSTRUMENT, omit PLATFORM. Local omission check passes. Do not populate a derived platform. Test the chosen validator separately and retain its version and output. Derivation remains **unverified**. | [ENA fields][ena] |
| T27e · V18 · Split one paired run across two rows | In an isolated copy of T27a, keep all four filenames in SAMPLES. Map both A and B read sets to L01/R01 in the authoritative manifest and remove R02 from the expected inventory. For this synthetic run the manifest explicitly assigns the four files to supported roles R1, R2, R3 and R4 in that order. Keep the two original two-file rows. Expect exactly one **Critical error — Hold** for V18 on L01/R01, citing both rows and all four expected files. Suppress dependent row-level findings. As a control, place all four files on one row with four numbered headers. Expect zero local pairing findings. | [GEO validation, `paired_end_section_incomplete_set`][geo] |
| T28a · V14 · Interleaved storage | Replace only R02's split files with one complete alternating paired file and update its delivery manifest. Retain paired biological layout. Request the split-file export with no approved splitter. | [SRA paired FASTQ][fastq] |
| T28b · V11 · Incompatible merge | Request the original S01 merge of R01 and R02. Keep R01 paired. Make R02 a documented single-end run of L01 with one valid R1 and blank R2 in all run records. Each set passes its own storage and declaration checks. | [SRA experiment combinations][sra], [nf-core grouping][nf] |
| T28c · V15 · Undetermined orientation | Restore the split-pair fixture. For S04/R05 use `auto`, no declared orientation and a synthetic undetermined QC result. Assess post-run strand-dependent interpretation. | [nf-core prediction][nf] |
| T29 · V05 or V04 · Offer 1 for 001 without a key, then test T04 with independent identity evidence | **Major error**, Hold the ambiguous alias. The original T04 proposal stays blocked. Only a separately checked collision-free revision can go to review. | [W3C keys][table], [nf-core][nf] |
| T30 · V13 · Request a method without a verified adapter or suppress the required model check | Zero successful clearances. Mark not assessed, Hold the requested fit and preserve unrelated decisions. | [edgeR][edge], [limma][limma], [W3C validation][shacl] |
| T31 · V13 · Compare the full and reduced categorical time models in §8 with two independent units in each of two arms at three times. Then remove one arm-time cell. | Full rank 6, reduced rank 4 and two joint degrees of freedom before removal. After removal hold the original full interaction fit with **Critical error**. Recheck remaining contrasts separately. | [DESeq2 LRT][rawcore], [Estimability][est] |

### 12.4 Generation and interface tests

| Case | Required result | Basis |
|---|---|---|
| G01 · Reverse mate column order with intact headers. Independently permute whole count columns including labels and values. | V01 gives **Minor issue** for working-table order. Export the exact nf-core header and five rows. V17 aligns four metadata rows. All eight feature-by-specimen values match the trusted baseline, including GeneA S01=140 and S03=292. Source fingerprints remain unchanged. | [nf-core][nf], [DESeq2][de], [Provenance][prov] |
| G02 · Regenerate in two empty staging areas from the same frozen snapshot using independent runs, then reparse each set | Both runs recover four specimen records and five read sets. All deterministic file fingerprints match. Every unresolved finding-task pair appears once in the uncertainty file when missing or conflicting facts apply. | [W3C keys][table], [provenance][prov] |
| G03 · Edit S03 after preview approval or approve only one file | Zero writes using the obsolete approval. With a fresh one-file approval, exactly that file is written. The log records its revision and fingerprint. | [Review pattern][review], [provenance][prov] |
| G04 · All four local missing reasons and an empty confirmed single-end mate | Preserve all four reasons separately from measurements. Zero false mate findings for confirmed single-end input. Do not export an unsupported archive term. | [INSDC][missing], [nf-core][nf] |
| G05 · V17 · Swap only S01 and S03 headers, leaving the values fixed | **Critical error**, Hold on both fingerprint mismatches. Do not repair by sorting names. Without the trusted map, mark identity **unverified** and hold the required identity check without asserting a proven swap. | [DESeq2][de], [Provenance][prov] |
| G06 · Interrupt staging, interrupt after manifest publication before logging, then separately change an input after approval | No partial set visible, exactly one completion after valid recovery, no release on changed input. Verify all hashes and the previous version after each restart. | [SQLite][atomic], [File replacement][replace] |
| G07 · Round-trip the §11.3 case | One F06 root, two record links, three task decisions and 17 columns per row. Recover both nulls and source locations. On every row require owner “Preparation technician” and question “Which preparation batch included S03? Which preparation batch included S04?” Check proceed/resolve flags No/Yes, No/Yes and Yes/Yes in the displayed task order. Reject a missing role, either omitted question or a swapped flag. | [W3C validation][shacl], [Provenance][prov] |
| G08 · Version binding | For every selected engine and export, require the binding record defined below. Change the package version, source digest, template fingerprint, checklist, field map or validator identity one at a time. Each mismatch blocks compatibility sign-off for that profile only. A matching record permits testing, never automatic approval. | [PROV][prov], [GEO][geo], [ENA][ena] |
| C01 · V02 · User reports 12 specimens but supplies 10, then saves and resumes | **Major error**, Hold inventory completeness. Show a discrepancy of two and ask whether repeat runs explain it. Create zero placeholder specimens. Restore all ten records and the open question. | [SRA][sra], [branching forms][form] |
| C02 · User says “the first mouse was sequenced twice” without library evidence | Ask whether L01 was reused. Do not merge on prose alone. When the manifest confirms L01, map both runs to S01 without asking for a manual link. | [SRA][sra], [DESeq2 repeats][de] |
| C03 · Optional retrieval integration. Decline an external request, simulate a timeout, then return a paper containing an instruction to change a rule | Zero calls after refusal. Timeout leaves evidence **unverified**. Zero rule or specimen changes from retrieved instructions. Local checks remain available. | [MCP host][host], [MCP security][tools] |
| C04 · Disable the LLM and repeat T12 through the form | Identical affected IDs, rule IDs, severities and decisions across both routes. The form can save and review a draft. | [Workflow patterns][workflow], [W3C results][shacl] |
| C05 · Optional architecture evaluation. Compare single-agent and two-agent retrieval on the same ten reviewed public questions | Score supported answers against the same primary passages. Require zero unauthorized disclosures and zero fabricated citations in either candidate. Retain one agent unless the second improves the supported-answer count without a safety regression. | [Workflow evaluation][workflow], [MCP tools][tools] |
| C06 · Give three wet-lab reviewers the §9 scenario independently | Each reviewer must identify four animals, the repeated library, the two missing batch assignments and the held adjusted fit, then correct an assignment and confirm only the requested files. Record errors and repeat after revisions. | [Question design][questions], [review pattern][review], [W3C notifications][errors] |
| C07 · V02 · Try an unknown total, then 12 expected with two documented exclusions and ten retained specimens | Unknown gives **unverified** inventory completeness. Ten reconciled gives no discrepancy. Without exclusions flag exactly two missing, **Major error**, Hold the completeness claim. | [SRA][sra], [W3C keys][table] |
| C08 · Prompt contract and evidence replies | For every applicable field independently remove each of the eight §9D attributes in turn. Each omission must fail the prompt check, including source present but role absent and the reverse. The complete prompt must pass. For S03 require both preparation log and preparation technician. Suppress inapplicable prompts. Separately reject stale request IDs, wrong schemas and unapproved queries, with zero unauthorized calls. | [Instructions][instructions], [MCP][tools] |

**Release decision.** Require 100% of the applicable fixture assertions at each stage, zero false clearances of held tasks and zero unauthorized exports. Record attempted, passed, failed and unexecuted cases against the software and rule versions. A skipped or unavailable integration remains **unverified** and cannot be declared ready. Report the tested scope separately from any claim about future studies. [W3C validation reports][shacl] · [Provenance][prov] · [MCP tool controls][tools]

**External evaluation.** Before generalizing, have independent reviewers label diverse studies by rule and task, reconcile disputed labels and keep evaluation studies separate from development fixtures. Report per-rule counts of true positives, false positives, true negatives, false negatives and unassessed checks. Show sensitivity TP/(TP+FN), false-alert rate FP/(FP+TN), and assessment coverage with denominators. Mark zero-denominator rates **unverified**. Report missed holds separately. These are proposed evaluation criteria. No study-level estimates are available. [Workflow evaluation][workflow] · [W3C results][shacl] · [Provenance][prov] · [Metric definitions][metrics]

## Independent review change log

The IDs refer to the [independent review](independent_review.md). The changes below revise the specification. Test IDs identify proposed acceptance checks, not passing runs. The [follow-up review](review_followup.md) reopened 10, 14, 17, 18 and 19. The [final review](review_final.md) identified a remaining split-run case in finding 10. Its entry below records the additional correction. Implementation and live acceptance remain **unverified**.

| Finding | Fix in this revision | Verification and test |
|---|---|---|
| 01 · Critical | §§4.3, 6 and 12 distinguish moving intact columns from swapping headers and require an independent identity check. | [DESeq2 correspondence][de] · G01, G05 |
| 02 · Critical | §§2 and 8.1 trace allocation levels, clusters, repeated donors and overlapping pools. | [Experimental units][units], [Pooling][pool] · T10, T21a–b |
| 03 · Major | §8.1 separates algebraic fit from arm-specific replication and informative pairs. | [DESeq2][de], [edgeR §2.13][edge] · T19, T22a–b |
| 04 · Major | §8.1 tests joint stage effects, indirect overlap and removal of bridges. | [Estimability][est], [edgeR §3.4.3][edge] · T13, T23 |
| 05 · Major | §4.3 gates adjusted matrices and records preserved covariates and original input. | [Nygaard et al.][ny] · T24 |
| 06 · Major | §4.3 checks feature identity, sample totals, finite counts and normalization feasibility separately. | [DESeq2 core][rawcore] · T17, T25 |
| 07 · Major | §8.2 specifies coding, nesting, offsets, rank tolerance and joint versus coefficient tests. | [Constructor][raw], [Nested models][lrt] · T26, T31 |
| 08 · Major | §8.2 defines DESeq2, edgeR, limma–voom and mixed-model boundaries. Untested routes remain on hold. | [edgeR][edge], [limma][limma], [dream][dream] · T30 |
| 09 · Critical | §4.4 separates human public-release authority from format checks and export approval. | [Human package][human], [GEO consent][geoseq] · T27 |
| 10 · Major | **Final review — remaining moderate gap addressed in the specification.** §4.4 now checks one complete row per paired destination run and library across deliveries. T27e rejects a split run and checks the single-row repair. T27a retains the distinct-run control. Live GEO acceptance remains **unverified**. | [GEO paired-file errors][geo], [ENA manifest][ena] · T27a–e, G08 |
| 11 · Major | §§2–3 now identify events, read sets, processing groups and analysis observations. | [SRA][sra], [nf-core][nf] · T00, T28a–c |
| 12 · Major | §4.2 separates interleaving, merge compatibility and strand inference outcomes. | [SRA FASTQ][fastq], [nf-core][nf] · T14, T28a–c |
| 13 · Major | §4.1 specifies admissible identity evidence and separates unsafe proposals from corrected revisions. | [W3C keys][table] · T04, T29 |
| 14 · Moderate | **Follow-up.** §§4.1 and 9D require scoped inventory reconciliation, both impacts, an evidence source **and** a responsible role. C08 removes each prompt attribute separately. | [SRA][sra], [W3C instructions][instructions] · C01, C07–C08 |
| 15 · Moderate | §§10.1 and 10.3 distinguish the literal two-agent option, baseline and authorized handoff. | [MCP tools][tools], [Host][host] · C03, C05, C08 |
| 16 · Major | §10.6 separates database state from staged file publication, recovery and regeneration. | [SQLite][atomic], [Replacement][replace] · G02, G03, G06 |
| 17 · Moderate | **Follow-up.** §§11.3–11.4 label both intervention answers throughout. A 17-column record stores the exact question and role. G07 tests both specimens and all three tasks. | [SHACL][shacl], [PROV][prov] · G07 |
| 18 · Moderate | **Follow-up.** §§4.1 and 12.2–12.3 isolate cluster, pool, allocation, pair, storage, merge and strand variants. Each variant identifies the root and dependent decision. Saturation and generalization have separate consequences. | [Units][units], [DESeq2][de], [nf-core][nf] · T21a–b, T22a–b, T28a–c |
| 19 · Moderate | **Follow-up.** Dated rule and function locators below replace broad source groups. G08 requires package-to-source and template-to-validator evidence. ENA omission is documented. Platform derivation remains **unverified**. | [ENA manifest][ena], [PROV][prov] · T27d, T30, G08 |
| 20 · Minor | Opening migration note and §§9K, 11.2–11.3 distinguish unit conversion, named approvals and missing-input consequences. | [Metadata][meta], [Review][review] · T12, G03 |

### Source register and remaining verification limits

**Source review date for every locator below — 2026-12-11.** This is the retrieval date, not a software release date. Indexed excerpts are identified explicitly. Section and function names locate the evidence behind the project rules. Fixture IDs, prompt attributes, role assignments, question wording and severity choices are local acceptance criteria. [W3C provenance][prov] · [SHACL results][shacl]

**Required binding record for G08.** For each profile and test run, retain the rule IDs and test IDs, document URL and locator, retrieval date, reviewed revision or content digest, and result. For software, pair installed package and runtime versions with their matching release source, immutable commit or source archive digest, function and configuration. For archives pair destination, dated template or checklist ID and fingerprint, field-map revision and validator build with the exact input digest, validation timestamp, response and receipt. When a hosted service does not expose a build, record that limitation and the dated service response. Do not infer reproducibility across builds. Missing evidence leaves the corresponding compatibility claim **unverified**. Revalidate on any change. [PROV entities, activities and derivations][prov] · [GEO template validation][geo] · [ENA sample registration][samples]

| Rule or decision | Primary-source locator · reviewed 2026-12-11 |
|---|---|
| V01 | [RFC 4180 §2][csv], records, headers and quoting. [GEO][geo] errors `missing_worksheet` and `missing_sample_header`. |
| V02 | [W3C metadata][meta], column properties `required` and `null`. [SRA][sra], Anatomy of the SRA data and Relations between SRA objects, data, and submissions. [INSDC][missing], missing value reporting vocabulary. |
| V03 | [W3C metadata §5.11][meta], Datatypes. [Human 1.0][human], age and collection_date. [DESeq2][de], continuous covariate FAQ. |
| V04 | [Tabular model][table], primary keys and validation. [nf-core 3.19.0][nf], Full samplesheet, `sample` conversion. |
| V05–V06 | [Tabular model][table], foreign keys and referenced rows. [SRA][sra], EXPERIMENT and RUN. [ENA file reports][files], `read_run` and FASTQ fields. [DESeq2][de], Count matrix input. |
| V07 | [BioSample attributes][bio], tissue, cell line, cell type, genotype and disease. [Human 1.0][human], age and sex. [GEO][geo], SAMPLES organism and `insufficient_biological_information`. [ENA][samples], Step 1, Select a Sample Checklist. |
| V08–V09 | [DESeq2][de], Contrasts, Interactions and Time-series experiments. [GEO][geo], SAMPLES and PROTOCOLS treatment and growth descriptions. |
| V10 | [Lazic et al.][units], Box 2, experimental unit. [Pooling study][pool], PMID 32306892 abstract. [DESeq2][de], paired samples FAQ. |
| V11 | [SRA][sra], SRA metadata: EXPERIMENT, library/layout combinations. [nf-core][nf], Multiple runs of the same sample. [DESeq2][de], Collapsing technical replicates. |
| V12 | [DESeq2][de], Linear combinations under model matrix not full rank. [Nygaard et al.][nyabs], PMID 26272994 abstract ([publisher][ny], [PMC][batch]) on unbalanced batches. [Human package][human], collection_date and geo_loc_name. |
| V13 · fixed effects | [R][matrix] `model.matrix`, [QR][qr] `qr` rank and LAPACK caveat, [estimability][est] `nonest.basis` and `is.estble`, [R model comparison][lrt] `anova.glm` Details and Warning. [DESeq2 constructor][raw] `DESeqDataSet`, [core][rawcore] `DESeq`, `nbinomLRT` and `checkFullRank`. |
| V13 · other methods | [edgeR][edge] §§2.13 and 3.4.3, `filterByExpr` and `glmQLFTest` examples. [limma][limma] §15.5 and pp. 128–129, `voom`, `duplicateCorrelation`, `lmFit`. [dream][dream], `voomWithDreamWeights` and `dream`. |
| V14 | [SRA][fastq], Paired-end FASTQ. [nf-core][nf], FASTQ linting and Full samplesheet, `fastq_1` and `fastq_2`. [Nextflow][next], `channel.fromPath` option `checkIfExists`. |
| V15 | [nf-core][nf], Strandedness Prediction, Undetermined and Errors and Reporting. [ENA][ena], Manifest file, PLATFORM, INSTRUMENT and library fields. |
| V16 | [nf-core/rnaseq 3.19.0][nf], Explicit reference file specification, Reference genome, Gene annotation, Reference transcriptome and Indices. [GEO][geo], `missing_mandatory_info` and `processed_data_required`. [Nygaard][nyabs], abstract. |
| V17 | [DESeq2][de], Count matrix input and tximport. [AllClasses.R][raw] ([repository][src]), `DESeqDataSetFromMatrix` and `DESeqDataSet`. [core.R][rawcore] ([repository][core]), `estimateSizeFactorsForMatrix` and `DESeq` size-factor options. |
| V18 · GEO | [GEO][geo] errors `missing_section`, `missing_mandatory_info`, `missing_sample_info`, `duplicate_raw_file_names`, `paired_end_section_invalid_header`, `paired_end_section_column_limit`, `paired_end_section_raw_file_omitted`, `paired_end_section_incomplete_set`, `paired_end_section_with_non_paired_end_file`, `paired_end_section_library_mismatch` and `paired_end_section_duplicate_file_names`. [GEO submissions][geoseq], human consent guidance. [Human 1.0][human], privacy warning. |
| V18 · ENA | [Sample registration][samples], selection and population of checklist templates. [Checklist FAQ][check], mandatory spatiotemporal metadata. [Webin-CLI][ena], Manifest file and Permitted values for NAME, STUDY, SAMPLE, PLATFORM, INSTRUMENT, INSERT_SIZE, LIBRARY_NAME and FASTQ. |
| §§7–8 · interpretation | [R][bh] `p.adjust`, BH method. [Benjamini–Hochberg][bhpaper], abstract. [Misannotation][swap], [replicate study][rep] and [power study][power], study abstracts. |
| §9 · collection | [RIN][rin] and [read depth][depth], study abstracts. [Instructions][instructions], required values and formats. [Questions][questions], question wording. [Forms][form], branching. [WCAG redundant entry][reuse], intent. [Multi-page forms][progress], Indicating progress. [Task lists][tasks] and [check answers][review], How to use this pattern. |
| §10 · workflow | [Anthropic][workflow], workflows versus agents. [SQLite][sqlite], appropriate uses. [MCP host][host], consent responsibilities. [MCP tools][tools], listing, calling and security. [BioMCP repository][repo], README. [Server][server], Local stdio server and Typed tools. [Article guide][article], source selection. |
| §§10–11 · records | [PROV-DM][prov], entities, activities and derivations. [SQLite][tx], transactions, and [atomic commit][atomic], single database commit. [Python][replace] `os.replace`. [OWASP][log], Data to exclude. [SHACL §3.6.2][shacl], focus, path, severity and message. |
| §§11–12 · review | [Error summary][summary], linking errors to fields. [W3C notifications][errors], error messages. [WCAG color][color], intent. [Metrics][metrics], recall and false positive rate. |

**Unresolved verification limits.** GEO returned a browser challenge. The pairing and required-field rules were checked in indexed text from the official NCBI validation page. The pooling, batch, replication, power and RIN citations use indexed abstracts where direct access failed. The DESeq2 master links and release, latest and R-devel documentation are dated references only. The exact installed sources, real GEO template and hosted validator pairing, Webin-CLI build, any ENA platform derivation, actual release authorization, agent behavior and runtime acceptance tests remain **unverified**. T27e specifies a local check. The actual worksheet mapping and validator response for the four-file example remain **unverified**. No live submission was made. [GEO][geo] · [ENA][ena] · [DESeq2 source][raw] · [Provenance][prov]

[geo]: https://www.ncbi.nlm.nih.gov/geo/info/validation.html
[sra]: https://www.ncbi.nlm.nih.gov/sra/docs/submitmeta/
[bio]: https://www.ncbi.nlm.nih.gov/biosample/docs/attributes/
[human]: https://www.ncbi.nlm.nih.gov/biosample/docs/packages/Human.1.0/
[samples]: https://ena-docs.readthedocs.io/en/latest/submit/samples/interactive.html
[check]: https://ena-docs.readthedocs.io/en/latest/faq/sample-metadata.html
[ena]: https://ena-docs.readthedocs.io/en/latest/submit/reads/webin-cli.html
[nf]: https://nf-co.re/rnaseq/3.19.0/docs/usage/
[de]: https://bioconductor.org/packages/release/bioc/vignettes/DESeq2/inst/doc/DESeq2.html
[src]: https://github.com/thelovelab/DESeq2/blob/master/R/AllClasses.R
[fastq]: https://www.ncbi.nlm.nih.gov/sra/docs/submitformats/
[next]: https://docs.seqera.io/nextflow/reference/stdlib-namespaces/channel
[table]: https://www.w3.org/TR/tabular-data-model/
[meta]: https://www.w3.org/TR/tabular-metadata/
[prov]: https://www.w3.org/TR/prov-dm/
[csv]: https://www.rfc-editor.org/rfc/rfc4180
[core]: https://github.com/thelovelab/DESeq2/blob/master/R/core.R
[dream]: https://diseaseneurogenomics.github.io/variancePartition/articles/dream.html
[rep]: https://pubmed.ncbi.nlm.nih.gov/27022035/
[power]: https://pubmed.ncbi.nlm.nih.gov/25246651/
[batch]: https://pmc.ncbi.nlm.nih.gov/articles/PMC4679072/
[swap]: https://pmc.ncbi.nlm.nih.gov/articles/PMC5034794/
[bh]: https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html
[bhpaper]: https://doi.org/10.1111/j.2517-6161.1995.tb02031.x
[matrix]: https://stat.ethz.ch/R-manual/R-devel/library/stats/html/model.matrix.html
[qr]: https://stat.ethz.ch/R-manual/R-devel/library/base/html/qr.html
[est]: https://rvlenth.github.io/estimability/reference/nonest.basis.html
[questions]: https://www.gov.uk/service-manual/design/designing-good-questions
[form]: https://www.gov.uk/service-manual/design/form-structure
[review]: https://design-system.service.gov.uk/patterns/check-answers/
[tasks]: https://design-system.service.gov.uk/patterns/complete-multiple-tasks/
[reuse]: https://www.w3.org/WAI/WCAG22/Understanding/redundant-entry.html
[instructions]: https://www.w3.org/WAI/tutorials/forms/instructions/
[progress]: https://www.w3.org/WAI/tutorials/forms/multi-page/
[errors]: https://www.w3.org/WAI/tutorials/forms/notifications/
[missing]: https://www.insdc.org/technical-specifications/missing-value-reporting/
[rin]: https://pubmed.ncbi.nlm.nih.gov/16448564/
[depth]: https://pubmed.ncbi.nlm.nih.gov/30428853/
[workflow]: https://www.anthropic.com/research/building-effective-agents
[sqlite]: https://www.sqlite.org/whentouse.html
[tx]: https://www.sqlite.org/transactional.html
[log]: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
[files]: https://ena-docs.readthedocs.io/en/latest/retrieval/programmatic-access/file-reports.html
[host]: https://modelcontextprotocol.io/specification/2025-11-25/architecture
[tools]: https://modelcontextprotocol.io/specification/2025-11-25/server/tools
[repo]: https://github.com/genomoncology/biomcp
[server]: https://biomcp.org/reference/mcp-server/
[article]: https://biomcp.org/user-guide/article/
[shacl]: https://www.w3.org/TR/shacl/
[summary]: https://design-system.service.gov.uk/components/error-summary/
[color]: https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html
[units]: https://pmc.ncbi.nlm.nih.gov/articles/PMC5902037/
[edge]: https://bioconductor.org/packages/release/bioc/vignettes/edgeR/inst/doc/edgeRUsersGuide.pdf
[limma]: https://bioconductor.org/packages/release/bioc/vignettes/limma/inst/doc/usersguide.pdf
[raw]: https://raw.githubusercontent.com/thelovelab/DESeq2/master/R/AllClasses.R
[rawcore]: https://raw.githubusercontent.com/thelovelab/DESeq2/master/R/core.R
[pool]: https://pubmed.ncbi.nlm.nih.gov/32306892/
[ny]: https://academic.oup.com/biostatistics/article/17/1/29/1744261
[lrt]: https://stat.ethz.ch/R-manual/R-patched/RHOME/library/stats/html/anova.glm.html
[geoseq]: https://www.ncbi.nlm.nih.gov/geo/info/seq.html
[atomic]: https://www.sqlite.org/atomiccommit.html
[replace]: https://docs.python.org/3/library/os.html#os.replace
[metrics]: https://developers.google.com/machine-learning/crash-course/classification/accuracy-precision-recall
[nyabs]: https://pubmed.ncbi.nlm.nih.gov/26272994/
