# Spider Training Eligibility Policy

## 1. Purpose

This document defines the eligibility criteria for selecting training samples from the original Spider dataset for the Text-to-SQL GRPO project.

The goal is to retain samples that:

- Contain a natural-language question paired with a gold SQL query.
- Reference an available SQLite database.
- Can be executed against the original database under read-only restrictions.
- Produce a result that can be used meaningfully by the project's execution-based reward mechanism.

The policy is applied during dataset preparation. The original Spider dataset and database files must remain unchanged.

## 2. Eligibility Criteria

A sample is eligible only if it satisfies all the requirements below.

### 2.1 Required fields

- `question` must exist and contain non-whitespace text.
- `query` must exist and contain non-whitespace SQL.
- `db_id` must identify a database included in the dataset.

### 2.2 Database availability

- The corresponding SQLite database file must exist.
- The database must open successfully.
- The database must be readable.

### 2.3 Gold SQL execution

- The gold SQL must execute successfully against its corresponding original SQLite database.
- Execution must use the project's read-only restrictions.
- The query must produce a result set.
- The result must contain at least one row.
- The result must not consist entirely of NULL values.
- The result must contain no more than 1,000 rows.

### 2.4 Read-only requirement

The project trains models to retrieve information from existing databases, not modify them.

Both gold SQL and generated SQL must therefore execute under the same read-only restrictions.

The executor uses:

- `PRAGMA query_only = ON`
- A SQLite authorizer that permits the required read operations and denies prohibited operations.

Queries attempting database modifications or other prohibited operations are not eligible.

### 2.5 Result requirements

**Empty results**

Queries returning zero rows are excluded with reason code `empty_result`.

Although an empty result can be valid SQL output, excluding these samples is an initial training decision intended to provide a more meaningful execution-based reward signal.

**All-NULL results**

Queries returning at least one row where every cell in every row is NULL are excluded with reason code `all_null_result`.

Results containing some NULL values but at least one non-NULL value are not excluded on this basis.

This rule is intended to avoid samples where a trivial query producing NULL values could match the gold result.

**Result size**

The maximum permitted result size is 1,000 rows.

- Results containing 1 to 1,000 rows are eligible with respect to result size.
- Results containing more than 1,000 rows are excluded with reason code `result_too_large`.

The implementation must inspect enough of the result to distinguish
exactly 1,000 rows from more than 1,000. It may use batched fetching
rather than loading the entire result into memory.

This limit is an initial implementation constraint, not a claim that larger SQL results are inherently invalid.

## 3. Exclusion Reasons

Each excluded sample receives one primary exclusion reason.

| Reason code | Description |
|---|---|
| `missing_question` | Question is missing or empty. |
| `missing_gold_sql` | Gold SQL is missing or empty. |
| `missing_database` | Referenced database is unavailable. |
| `database_open_error` | Database exists but cannot be opened. |
| `gold_sql_not_read_only` | Gold SQL attempts an operation prohibited by the read-only authorizer. |
| `gold_sql_execution_error` | Gold SQL produces the same SQL-related error on two executions. |
| `empty_result` | Gold SQL executes successfully but returns zero rows. |
| `all_null_result` | Gold SQL returns at least one row and every cell in every row is NULL. |
| `result_too_large` | Gold SQL returns more than 1,000 rows. |

### 3.1 Rule precedence

If a sample violates multiple requirements, the first failed requirement in the following order determines its primary exclusion reason:

1. `missing_question`
2. `missing_gold_sql`
3. `missing_database`
4. `database_open_error`
5. `gold_sql_not_read_only`
6. `gold_sql_execution_error`
7. `empty_result`
8. `all_null_result`
9. `result_too_large`

Each sample is counted only once in the exclusion summary.

### 3.2 Execution errors, retries, and unresolved samples

Execution failures must be distinguished from problems with the executor or environment.

**Authorizer denials**

- An authorizer denial is deterministic and is not retried.
- It must be identified from the authorizer's recorded denial, not by interpreting the SQLite error message alone.
- It is classified as `gold_sql_not_read_only`.

**SQL-related errors**

- Retry once on a fresh database connection.
- If both executions produce the same SQL-related error, exclude the sample as `gold_sql_execution_error`.
- If the second execution succeeds or produces a different error, classify the sample as unresolved.

**Timeouts**

- Allow up to three attempts in total, using a fresh database connection and the same time budget for each attempt.
- If any attempt succeeds, use its result and record that retries were needed.
- If all three attempts time out, classify the sample as unresolved.

**Environment and unexpected errors**

Examples include database locks, disk I/O errors, out-of-memory errors, decoding errors, and unexpected exceptions.

- Retry up to two times, for three attempts in total, using a fresh connection each time.
- If an attempt succeeds, use its result and record the retries.
- If all attempts fail, classify the sample as unresolved.

Unresolved samples are not automatically excluded or included. They must be written to a separate report and block completion of dataset preparation. The preparation script must exit with a non-zero status if unresolved samples remain.

### 3.3 Execution metadata

For each sample processed, record:

- Number of execution attempts.
- Elapsed execution time.
- Final execution outcome.
- Relevant error information, if any.
- Outcome and relevant error information for each individual attempt.


**Timeout implementation:** \
During dataset preparation, gold SQL queries may use a soft timeout implemented through SQLite's progress handler. This is sufficient for the initial eligibility audit and does not guarantee a strict wall-clock execution limit.

During training rollouts, model-generated SQL must use hard execution timeouts with worker isolation, allowing execution to be forcibly terminated if it exceeds its deadline. This is a separate requirement for the training executor.


## 4. Non-Exclusion Conditions

The following characteristics do not independently make a sample ineligible:

- Use of particular SQL constructs, including joins, subqueries, CTEs, and aggregations.
- Scalar results, including `0` or `1`.
- Results containing some NULL values.
- Duplicate rows in the result.
- Complex or unusually long SQL queries.
- Unusual questions or SQL formulations, provided they satisfy the eligibility criteria.

The policy does not involve manually judging the semantic quality of every training sample.

## 5. Dataset Preparation

The preparation script applies this policy to the original `train_spider.json` split.

It produces:

1. **Prepared training dataset:** samples satisfying the eligibility criteria, retaining their original Spider fields.
2. **Exclusion manifest:** excluded samples with their original record indexes, database IDs, primary exclusion reasons, and relevant error information.
3. **Unresolved-sample report:** samples whose execution outcome could not be established. Any unresolved samples block completion.
4. **Preparation summary:** original sample count, eligible sample count, excluded sample count, and counts by exclusion reason.
5. **Internal validation split:** created from eligible samples after filtering, using a fixed random seed and grouping by `db_id` to prevent database overlap between training and validation.
6. **Reproducibility information:** dataset checksum, SQLite version, policy version, preparation settings, and database SHA-256 hashes before and after preparation.
7. **Execution log:** one record for each processed source sample,
   including its eligibility outcome and execution metadata.
8. **Split manifest:** the original record indexes assigned to training
   and validation, together with the validation database IDs.

The original dataset files and database files must remain unchanged.

Database hashes before and after preparation must match.

## 6. Development Evaluation

Training eligibility rules are not automatically applied to the official Spider development set.

- The original `dev.json` remains unchanged.
- Gold SQL queries are evaluated under the same read-only execution restrictions.
- Executable queries are included in evaluation, including queries returning empty or all-NULL results.
- Queries whose gold SQL cannot be executed are reported as unscorable.
- Queries exceeding the evaluator's result-handling limit are also reported as unscorable, separately from SQL execution failures.
- Evaluation reports must include the number of scorable and unscorable examples.

The development set must not be used to tune the training eligibility criteria.

## 7. Scope and Limitations

This policy establishes whether a sample is technically suitable for the project's initial execution-based training pipeline.

It does not guarantee that:

- Every dataset-provided gold SQL query is semantically correct.
- Every question has only one valid SQL formulation.
- Matching execution results always indicate semantic equivalence.
- Every executable sample provides an equally useful training signal.

These limitations are acknowledged as properties of execution-based Text-to-SQL training and evaluation.
