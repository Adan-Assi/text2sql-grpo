# Spider Dataset Audit Report

Original audit date: 2026-12-05  
Preparation status: Completed  
Dataset: Original Spider benchmark  
Training source: `train_spider.json`  
Development source: `dev.json`

## 1. Summary

The Spider integrity and gold SQL execution audits are complete. Dataset preparation and the internal training/validation split have also been completed and verified.

### Original audit results

| Metric | Result |
|---|---:|
| Original training samples | 7,000 |
| Gold SQL executions successful | 6,997 |
| Confirmed SQL execution errors | 3 |
| Empty results | 254 |
| All-NULL results | 10 |
| Results exceeding 1,000 rows | 38 |
| Read-only authorizer denials | 0 |
| Unresolved samples | 0 |
| Total execution attempts | 7,003 |
| Eligible training samples | 6,695 |
| Training eligibility rate | 95.64% |

The four exclusion categories are disjoint. Therefore, 305 samples are excluded and 6,695 remain eligible.

### Preparation results

| Metric | Result |
|---|---:|
| Eligible samples processed | 6,695 |
| Training samples | 5,292 |
| Internal validation samples | 1,403 |
| Training databases | 112 |
| Validation databases | 28 |
| Database overlap | 0 |
| Unresolved samples | 0 |

The preparation process produced the eligible datasets, execution log, exclusion manifest, unresolved-sample file, and database-level split information.

The results support proceeding with Spider as the initial dataset for the project's execution-based Text-to-SQL training pipeline.

## 2. Dataset integrity audit

**Status: PASSED**

| Check | Result |
|---|---:|
| Training examples | 7,000 |
| Development examples | 1,034 |
| Unique training databases | 140 |
| Unique development databases | 20 |
| Train/dev database overlap | 0 |
| Schema metadata entries | 166 |
| Duplicate schema IDs | 0 |
| Train IDs missing from schema metadata | 0 |
| Dev IDs missing from schema metadata | 0 |
| Missing referenced SQLite files | 0 |
| Successfully queried databases | 160 |
| Database query failures | 0 |
| Missing questions or gold SQL | 0 |
| Schema mismatches after correction | 0 |

The first schema comparison reported three mismatches involving `sqlite_sequence`. The audit script had excluded SQLite internal tables. Follow-up inspection confirmed that the table and its expected `name` and `seq` columns existed. The corrected comparison included internal tables and found zero mismatches.

A SHA-256 manifest was generated at:

`data/spider/spider_database_sha256.json`

It contains hashes for all 160 referenced train/dev databases.

The downloaded archive SHA-256 was:

`00636695dabed6b5f4b8328a16b13e069a2f16591d5efcce57660669c85b121b`

It matched the expected checksum used during download.

## 3. Gold SQL execution audit

**Training scope:** all 7,000 records in `train_spider.json`.

Gold SQL was executed against the corresponding original SQLite databases under the project's read-only restrictions. Result sizes were counted exactly rather than inferred from the executor's 1,000-row fetch limit.

### 3.1 Execution outcomes

| Outcome | Samples |
|---|---:|
| Successful execution | 6,997 |
| Confirmed SQL execution errors | 3 |
| Unresolved | 0 |

The execution audit made 7,003 attempts in total, including retries.

No read-only authorizer denials were recorded.

### 3.2 Result characteristics

| Result characteristic | Samples |
|---|---:|
| Empty results | 254 |
| All-NULL results | 10 |
| More than 1,000 rows | 38 |
| Largest result | 18,228 rows |

The all-NULL and oversized categories do not overlap. The empty result category is also separate from both.

The 1,000-row threshold is retained for the initial implementation. A result of exactly 1,000 rows is permitted; a result larger than 1,000 rows is excluded from training.

### 3.3 Confirmed SQL errors

Three training records reproducibly failed SQL execution:

| Record index | Database | Finding |
|---:|---|---|
| 3153 | `assets_maintenance` | Gold SQL references `Ref_Company_Types`, which is absent from the database. |
| 4513 | `document_management` | Invalid placement of `ORDER BY` before `INTERSECT`. |
| 4514 | `document_management` | Invalid placement of `ORDER BY` before `INTERSECT`. |

The database schema metadata was checked for the affected databases. The source gold SQL and database files were not modified.

These records are excluded as `gold_sql_execution_error`.

### 3.4 Development-set diagnostic

The initial development-set execution check covered all 1,034 records.

| Finding | Samples |
|---|---:|
| Queries exceeding the 1,000-row executor limit | 12 |
| Other execution failures | 0 |

The 12 oversized queries were not treated as SQL syntax or execution errors. The official development set remains unchanged.

The development set follows its separate evaluation policy in `ELIGIBILITY_POLICY.md`. The training exclusion rules are not applied to it.

## 4. Training eligibility

The policy is defined in `ELIGIBILITY_POLICY.md`.

| Primary exclusion reason | Samples |
|---|---:|
| `gold_sql_execution_error` | 3 |
| `empty_result` | 254 |
| `all_null_result` | 10 |
| `result_too_large` | 38 |
| **Total excluded** | **305** |
| **Eligible** | **6,695** |

Eligibility rate:

`6,695 / 7,000 = 95.64%`

The preparation script applied the documented policy independently. Its resulting eligibility counts were checked against the audit baseline.

All 6,695 eligible samples were assigned to either the training or internal validation split. No unresolved samples remained.

## 5. Dataset preparation and split verification

**Status: COMPLETED — VERIFICATION PASSED**

Dataset preparation was performed using the documented eligibility policy and a database-disjoint split strategy.

### 5.1 Preparation configuration

| Setting | Value |
|---|---|
| Random seed | 42 |
| Target validation fraction | 0.20 |
| Execution timeout | 30 seconds |
| Maximum result rows | 1,000 |
| Maximum attempts | 3 |
| Split strategy | Database-disjoint (`db_id`) |

### 5.2 Prepared dataset statistics

| Split | Examples | Percentage | Databases |
|---|---:|---:|---:|
| Training | 5,292 | 79.0% | 112 |
| Internal validation | 1,403 | 21.0% | 28 |
| **Total** | **6,695** | **100%** | **140** |

The split is database-disjoint: no database appears in both training and internal validation.

The 20% validation fraction is a target. Because assignment is performed at the database level, the resulting example-level proportion is approximately 21%.

### 5.3 Exclusion results

| Exclusion reason | Samples |
|---|---:|
| `empty_result` | 254 |
| `result_too_large` | 38 |
| `all_null_result` | 10 |
| `gold_sql_execution_error` | 3 |
| **Total** | **305** |

All exclusion categories are disjoint. No eligible examples were excluded, and no unresolved examples remained.

### 5.4 Generated outputs

Prepared files are stored under `data/spider/prepared/`:

| File | Purpose |
|---|---|
| `train.jsonl` | Eligible training examples |
| `validation.jsonl` | Internal validation examples |
| `execution_log.jsonl` | Execution and eligibility outcomes |
| `exclusions.jsonl` | Excluded examples and reason codes |
| `unresolved.jsonl` | Examples that could not be resolved |
| `splits.json` | Database-level split information |
| `summary.json` | Preparation status, record counts, exclusion statistics, database integrity, and reproducibility metadata |

### 5.5 Verification checks

The prepared outputs and split were checked for:

- Database disjointness between training and validation.
- Duplicate example indexes.
- Assignment of every eligible example.
- Correct training and validation record counts.
- Preservation of original example records.
- Agreement between the validation database list and the generated split.

**Overall verification result: PASSED.**

The official Spider `dev.json` was not modified or included in the internal split.

## 6. Decisions and limitations

The following decisions define the initial dataset preparation:

- Use `train_spider.json` as the initial training candidate set.
- Do not include `train_others.json` in the initial experiment.
- Preserve the official `dev.json` unchanged.
- Use original SQLite database files.
- Do not repair gold SQL or modify source databases.
- Exclude empty, all-NULL, oversized, and confirmed SQL-error training examples according to the documented policy.
- Keep the 1,000-row maximum for the initial implementation.
- Use a seeded, database-disjoint training/validation split.

This audit establishes technical eligibility, not semantic correctness.

It does not guarantee that every gold annotation is correct, that execution matches prove semantic equivalence, or that all eligible samples provide equally useful GRPO training signals.

## 7. Remaining work

Dataset integrity auditing, gold SQL execution auditing, eligibility filtering, and internal split preparation are complete.

Remaining project work includes:

1. Complete reward/comparator implementation and tests.
2. Validate the training pipeline and GRPO integration.
3. Run the training-signal smoke test.
4. Establish an untuned baseline.
5. Run and evaluate GRPO training experiments.

These tasks are tracked in `docs/ROADMAP.md`.