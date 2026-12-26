# SQaLe 2 Training-Split Result-Size Analysis

## 1. Purpose

This analysis measures the number of rows returned by executing the gold SQL queries in the SQaLe 2 training split against databases reconstructed using the official SQaLe database builder.

The main objectives are:
- Understand the distribution of gold-query result sizes.
- Identify queries that exceed the proposed execution result-row limit.
- Identify gold SQL queries that cannot be executed successfully.
- Inform the choice of a result-row limit for the execution environment.

The analysis executes the gold SQL directly rather than relying on the stored `execution_result` field, whose contents may be truncated.

## 2. Scope and Methodology

- Dataset: SQaLe 2
- Split: Training
- Analysis date: 2026-12-02
- Schemas processed: 8,836
- Gold queries attempted: 169,277
- Database reconstruction: Official `sqale==0.2.0` builder
- Query execution: SQLite, with the project's read-only restrictions enabled
- Result counting: Results were counted in batches, without imposing the proposed 1,000-row result limit during this analysis.

Each schema was reconstructed once, and its associated gold SQL queries were executed against the reconstructed database.

## 3. Execution Results

| Metric | Result |
|---|---:|
| Schemas processed | 8,836 |
| Gold queries attempted | 169,277 |
| Successful executions | 169,088 |
| Failed executions | 189 |
| Database reconstruction failures | 0 |
| Successful executions returning zero rows | 123 |

All 8,836 databases were reconstructed successfully. The 189 failures occurred during gold SQL execution, not database reconstruction.

## 4. Gold Query Result-Size Distribution

The following statistics describe successfully executed gold queries:

| Metric | Result rows |
|---|---:|
| Mean | 223.47 |
| Median | 2 |
| 90th percentile | 37 |
| 95th percentile | 58 |
| 99th percentile | 185 |
| Maximum | 21,741,300 |

Additional observations:

- 2,815 queries returned more than 100 rows.
- 110 queries returned more than 1,000 rows.
- The 110 queries exceeding 1,000 rows represent approximately 0.065% of successful executions.

The difference between the mean and median, together with the very large maximum, indicates a highly skewed result-size distribution.

## 5. Implications for the Execution Result-Row Limit

The analysis provides evidence for retaining `MAX_RESULT_ROWS = 1000` as the initial execution limit.

Only 110 of the 169,088 successfully executed gold queries returned more than 1,000 rows. This represents approximately 0.065% of successful executions.

The limit should reject oversized results rather than silently truncate them. Truncation could conceal differences between generated and gold query results and lead to incorrect reward calculations.

This limit remains a provisional engineering choice. The oversized queries should be inspected to understand their characteristics before finalizing the execution policy.

## 6. Gold SQL Execution Failures

A total of 189 gold queries failed during execution, representing approximately 0.112% of all attempted queries.

The failures were classified by their SQLite error messages:

| Error category | Count |
|---|---:|
| RIGHT and FULL OUTER JOINs unsupported | 81 |
| Incomplete input | 62 |
| Malformed JSON | 20 |
| A GROUP BY clause is required before HAVING | 7 |
| `json_each` virtual table constructor failed | 5 |
| Syntax error near DISTINCT | 5 |
| No such function: CONCAT | 4 |
| Syntax error near `>>` | 3 |
| No such function: STRING_AGG | 1 |
| No such function: concat | 1 |
| **Total** | **189** |

### 6.1 Investigation of Incomplete SQL

The 62 queries classified as `incomplete input` were retrieved directly from the original training query Parquet file.

All 62 SQL strings contained `--` and none contained newline characters.

SQLite interprets `--` as the beginning of a line comment. Since these SQL strings contain no newline characters, the comment extends to the end of the input. Consequently, SQL text following the first comment marker is ignored, which can leave the remaining statement syntactically incomplete.

This strongly indicates that the failures are associated with the formatting of the SQL strings in the dataset, specifically the absence of line breaks around SQL line comments.

The original dataset entries have not been modified or repaired.

### 6.2 Remaining Failures

The other 127 failures have not yet been individually investigated.

Their error messages suggest several possible causes, including SQLite version or feature compatibility, unavailable SQL functions or extensions, malformed JSON encountered during execution, and SQL dialect differences.

These categories should not be treated as confirmed root causes until the corresponding SQL statements and, where relevant, database contents have been inspected.

### 6.3 Eligibility Implications

Under the project's eligibility criteria, a query whose gold SQL cannot execute under the configured execution environment is not eligible for training.

The failures should therefore be excluded from the eligible training set unless a separate, justified policy is established. The original source queries should remain unchanged.

## 7. Limitations

- The analysis measures execution result sizes, not the semantic correctness of the gold SQL.
- Successful execution does not establish that the reconstructed database perfectly represents the original database.
- The analysis uses the configured SQLite runtime. A different SQLite version or build may produce different execution results.
- The result-size distribution describes the training split and should not be assumed to represent the test split.
- The 62 `incomplete input` failures are strongly associated with SQL line comments in single-line SQL strings, but the origin of this formatting issue has not yet been established.
- The remaining 127 execution failures require further investigation before their causes can be fully characterized.


## 8. Output Files

The raw analysis outputs are stored in:

- `audit_out/sqale2_result_sizes/summary.json`
- `audit_out/sqale2_result_sizes/query_results.csv`