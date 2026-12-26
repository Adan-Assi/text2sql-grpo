# Spider Dataset

## 1. Purpose

This directory contains the original Spider Text-to-SQL benchmark, selected as the initial dataset for the project's execution-based GRPO training pipeline.

Spider provides natural-language questions, gold SQL queries, schema metadata, and original SQLite database files. Gold and model-generated SQL are executed against the same underlying databases.

This README records the dataset selection, scope, preparation, and organization. The detailed integrity and execution findings are in [ `AUDIT_REPORT.md` ](AUDIT_REPORT.md). The training filtering rules are in [ `ELIGIBILITY_POLICY.md` ](ELIGIBILITY_POLICY.md).

## 2. Dataset selection

SQaLe 2 was investigated first. Its database reconstruction process and gold SQL execution were audited. The investigation identified limitations involving reconstruction fidelity and some stored SQL statements. The project therefore moved to Spider as its initial dataset.

Reasons for selecting Spider:

- It is an established cross-domain Text-to-SQL benchmark.
- It provides original SQLite database files rather than requiring database reconstruction from schema descriptions.
- Its training and development splits are database-disjoint.
- It provides a suitable starting point for validating the execution-based training and reward pipeline.

This is a project-scoping decision, not a claim that Spider is error-free or universally superior to other datasets.

## 3. Dataset scope

| File | Records | Project usage |
|---|---:|---|
| `train_spider.json` | 7,000 | Training candidates |
| `dev.json` | 1,034 | Official development/evaluation |
| `tables.json` | 166 | Train/dev schema metadata |

Not included in the initial training scope:

| File | Records | Reason |
|---|---:|---|
| `train_others.json` | 1,659 | Excluded from the initial experiment |
| `test.json` | 2,147 | Separate benchmark test split |
| `test_tables.json` | 206 | Test-only schema metadata |

The original dataset files and SQLite databases are preserved. Gold SQL statements and source database contents must not be manually repaired or modified.

## 4. Audit status

**Integrity audit: PASSED**

- 7,000 training examples and 1,034 development examples checked.
- 140 unique training databases and 20 unique development databases.
- No train/dev database overlap.
- All 160 referenced train/dev databases were present and queryable.
- No schema mismatches after accounting for SQLite internal tables.
- Database SHA-256 hashes recorded in `spider_database_sha256.json`.

**Gold SQL execution audit: COMPLETED**

- 6,997 of 7,000 training gold queries executed successfully.
- 3 confirmed SQL execution errors.
- 254 empty results.
- 10 all-NULL results.
- 38 results exceeded the 1,000-row limit.
- No read-only authorizer denials.
- No unresolved samples.

The exclusion categories are disjoint. Applying the documented training policy gives 6,695 eligible samples (95.64%).

The initial development diagnostic found 12 queries exceeding the 1,000-row limit and no other execution failures. The official development set remains unchanged.

See [ `AUDIT_REPORT.md` ](AUDIT_REPORT.md) for the detailed findings.

## 5. Training data preparation

Training data preparation has been completed using the documented rules in `ELIGIBILITY_POLICY.md`.

The preparation process:

1. Executes the original gold SQL against the corresponding SQLite database under read-only restrictions.
2. Applies the eligibility policy to determine which examples can be used for training.
3. Records excluded examples with their corresponding reason codes.
4. Splits eligible examples into training and internal validation sets, grouped by database ID to prevent database overlap.
5. Preserves the original Spider development set separately.

### Data preparation flow

Each original Spider training record is processed individually. The
preparation function returns its eligibility outcome, reason code
(if applicable), and execution metadata.

For an eligible record, the processing flow is:

```text
train_spider.json
        │
        │ Load original records
        ▼
   (index, record)
        │
        │ process(record, database_dir, db_checked)
        ▼
  Eligibility decision
  + reason
  + execution metadata
        │
        ├── Record outcome in execution log
        │
        └── Preserve eligible original record
                    │
                    ▼
           split_by_database()
                    │
                    ├── train.jsonl
                    └── validation.jsonl
```

The execution log stores the processing outcome and execution
metadata. Eligible records retain their original Spider fields,
such as `db_id`, `question`, `query`, and `sql`.

### Preparation results


| Result | Examples | Percentage |
|---|---:|---:|
| Original training candidates | 7,000 | 100% |
| Eligible | 6,695 | 95.64% |
| Excluded | 305 | 4.36% |
| Unresolved | 0 | 0% |

Excluded examples by reason:

| Exclusion reason | Examples |
|---|---:|
| `empty_result` | 254 |
| `result_too_large` | 38 |
| `all_null_result` | 10 |
| `gold_sql_execution_error` | 3 |
| **Total** | **305** |

### Internal training/validation split

The 6,695 eligible examples were divided into two database-disjoint subsets:

| Split | Examples | Percentage | Databases |
|---|---:|---:|---:|
| Training | 5,292 | 79.0% | 112 |
| Internal validation | 1,403 | 21.0% | 28 |
| **Total** | **6,695** | **100%** | **140** |

No database appears in both subsets.

**Important distinction:** The internal validation set was created from the original 7,000 Spider training examples. It is separate from the official Spider `dev.json` development set (1,034 examples), which remains unchanged.

### Preparation configuration

| Setting | Value |
|---|---|
| Random seed | 42 |
| Target validation fraction | 0.20 |
| Execution timeout | 30 seconds |
| Maximum result rows | 1,000 |
| Maximum attempts | 3 |
| Split strategy | Database-disjoint (`db_id`) |

### Preparation outputs

Generated files are stored under `prepared/`:

| File | Purpose |
|---|---|
| `train.jsonl` | Eligible training examples |
| `validation.jsonl` | Internal validation examples |
| `execution_log.jsonl` | Execution and eligibility outcomes |
| `exclusions.jsonl` | Excluded examples and reason codes |
| `unresolved.jsonl` | Examples that could not be resolved |
| `splits.json` | Database-level split information |

The preparation process is illustrated below.

![Spider data preparation process](figures/data_prep_diagram.svg)

The preparation outputs are derived artifacts. The original Spider source files and database contents remain unchanged.

## 6. Evaluation considerations

The official Spider `dev.json` is kept separate from the internal training/validation split. Its evaluation policy is defined independently in `ELIGIBILITY_POLICY.md`.

The internal validation set supports development and monitoring during model training. The official development set provides a separate benchmark evaluation reference.

## 7. Known limitations

- Execution accuracy can produce false positives when different SQL queries return the same results on a particular database.
- Gold SQL annotations may contain errors.
- Some questions may have multiple valid SQL formulations.
- Base models may have encountered Spider during pretraining.
- Database-level separation does not rule out similarities between domains or questions across splits.

These limitations must be considered when interpreting experimental results.