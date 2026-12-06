# Spider Dataset

## 1. Purpose

This directory contains the original Spider Text-to-SQL benchmark,
selected as the initial dataset for the project's execution-based
GRPO training pipeline.

Spider provides natural-language questions, gold SQL queries,
schema metadata, and original SQLite database files. Gold and
model-generated SQL are executed against the same underlying
databases.

This README records the dataset selection, scope, and organization.
The detailed integrity and execution findings are in
[`AUDIT_REPORT.md`](AUDIT_REPORT.md). The training filtering rules
are in [`ELIGIBILITY_POLICY.md`](ELIGIBILITY_POLICY.md).

## 2. Dataset selection

SQaLe 2 was investigated first. Its database reconstruction process
and gold SQL execution were audited. The investigation identified
limitations involving reconstruction fidelity and some stored SQL
statements. The project therefore moved to Spider as its initial
dataset.

Reasons for selecting Spider:

- It is an established cross-domain Text-to-SQL benchmark.
- It provides original SQLite database files rather than requiring
  database reconstruction from schema descriptions.
- Its training and development splits are database-disjoint.
- It provides a suitable starting point for validating the
  execution-based training and reward pipeline.

This is a project-scoping decision, not a claim that Spider is
error-free or universally superior to other datasets.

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

The original dataset files and SQLite databases are preserved.
Gold SQL statements and source database contents must not be
manually repaired or modified.

## 4. Audit status

**Integrity audit: PASSED**

- 7,000 training examples and 1,034 development examples checked.
- 140 unique training databases and 20 unique development databases.
- No train/dev database overlap.
- All 160 referenced train/dev databases were present and queryable.
- No schema mismatches after correcting the audit to include
  SQLite internal tables.
- Database SHA-256 hashes recorded in
  `spider_database_sha256.json`.

**Gold SQL execution audit: COMPLETED**

- 6,997 of 7,000 training gold queries executed successfully.
- 3 confirmed SQL execution errors.
- 254 empty results.
- 10 all-NULL results.
- 38 results exceeded the 1,000-row limit.
- No read-only authorizer denials.
- No unresolved samples.

The exclusion categories are disjoint. Applying the documented
training policy gives 6,695 eligible samples (95.64%).

The initial development diagnostic found 12 queries exceeding
the 1,000-row limit and no other execution failures. The official
development set remains unchanged.

See [`AUDIT_REPORT.md`](AUDIT_REPORT.md) for the full results.

## 5. Preparation and evaluation

The preparation script will apply `ELIGIBILITY_POLICY.md` to
`train_spider.json`, retaining original fields and recording
exclusions with reason codes.

An internal validation split will be created from eligible training
samples, grouped by `db_id` to prevent database overlap.

The official `dev.json` will remain separate and unchanged. Its
evaluation policy is defined independently in
`ELIGIBILITY_POLICY.md`.

## 6. Known limitations

- Execution accuracy can produce false positives when different
  SQL queries return the same results on a particular database.
- Gold SQL annotations may contain errors.
- Some questions may have multiple valid SQL formulations.
- Base models may have encountered Spider during pretraining.
- Database-level separation does not rule out similarities between
  domains or questions across splits.

These limitations must be considered when interpreting experimental
results.
