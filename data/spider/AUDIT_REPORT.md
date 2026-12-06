# Spider Dataset Audit Report

Date: 2026-12-05
Dataset: Original Spider benchmark
Training split: `train_spider.json`
Development split: `dev.json`

## 1. Summary

The Spider integrity and gold SQL execution audits are complete.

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

The four exclusion categories are disjoint. Therefore, 305 samples are
excluded and 6,695 remain eligible.

The audit supports proceeding with Spider as the initial dataset for
the project's execution-based Text-to-SQL training pipeline.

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

The first schema comparison reported three mismatches involving
`sqlite_sequence`. The audit script had excluded SQLite internal
tables. Follow-up inspection confirmed that the table and its
expected `name` and `seq` columns existed. The corrected comparison
included internal tables and found zero mismatches.

A SHA-256 manifest was generated at:

`data/spider/spider_database_sha256.json`

It contains hashes for all 160 referenced train/dev databases.

The downloaded archive SHA-256 was:

`00636695dabed6b5f4b8328a16b13e069a2f16591d5efcce57660669c85b121b`

It matched the expected checksum used during download.

## 3. Gold SQL execution audit

**Training scope:** all 7,000 records in `train_spider.json`.

Gold SQL was executed against the corresponding original SQLite
databases under the project's read-only restrictions. Result sizes
were counted exactly rather than inferred from the executor's
1,000-row fetch limit.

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

The all-NULL and oversized categories do not overlap. The empty
result category is also separate from both.

The 1,000-row threshold is retained for the initial implementation.
A result of exactly 1,000 rows is permitted; a result larger than
1,000 rows is excluded from training.

### 3.3 Confirmed SQL errors

Three training records reproducibly failed SQL execution:

| Record index | Database | Finding |
|---:|---|---|
| 3153 | `assets_maintenance` | Gold SQL references `Ref_Company_Types`, which is absent from the database. |
| 4513 | `document_management` | Invalid placement of `ORDER BY` before `INTERSECT`. |
| 4514 | `document_management` | Invalid placement of `ORDER BY` before `INTERSECT`. |

The database schema metadata was checked for the affected databases.
The source gold SQL and database files were not modified.

These records are excluded as `gold_sql_execution_error`.

### 3.4 Development-set diagnostic

The initial development-set execution check covered all 1,034
records.

| Finding | Samples |
|---|---:|
| Queries exceeding the 1,000-row executor limit | 12 |
| Other execution failures | 0 |

The 12 oversized queries were not treated as SQL syntax or execution
errors. The official development set remains unchanged.

The development set follows its separate evaluation policy in
`ELIGIBILITY_POLICY.md`. The training exclusion rules are not
applied to it.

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

These are audit baseline counts. The preparation script must apply
the policy independently and calculate its own counts. Its output
must be checked against this baseline rather than hardcoding it.

## 5. Decisions and limitations

- Use `train_spider.json` as the initial training candidate set.
- Do not include `train_others.json` in the initial experiment.
- Preserve the official `dev.json` unchanged.
- Use original SQLite database files.
- Do not repair gold SQL or modify source databases.
- Exclude empty, all-NULL, oversized, and confirmed SQL-error
  training examples according to the documented policy.
- Keep the 1,000-row maximum for the initial implementation.
- Keep training and internal validation databases disjoint.

This audit establishes technical eligibility, not semantic correctness.
It does not guarantee that every gold annotation is correct, that
execution matches prove semantic equivalence, or that all eligible
samples provide equally useful GRPO training signals.

## 6. Remaining work

1. Implement the reproducible dataset preparation script.
2. Generate eligible training data and an exclusion manifest.
3. Create a seeded internal validation split grouped by `db_id`.
4. Verify source database hashes remain unchanged.
5. Record prepared dataset statistics.
6. Complete reward/comparator tests.
7. Run the training-signal smoke test.
