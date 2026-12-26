
import argparse
import csv
import json
import math
import sqlite3
import statistics
from collections import defaultdict
from pathlib import Path

import pyarrow.dataset as ds
from sqale import build_database

from text2sql_grpo.executor import set_read_only


BATCH_SIZE = 10_000


def load_queries(queries_dir: Path) -> dict[str, list[dict]]:
    """Group gold SQL queries by their schema_id."""

    dataset = ds.dataset(queries_dir, format="parquet")
    scanner = dataset.scanner(
        columns=["question_id", "schema_id", "sql"],
        batch_size=8192,
    )

    queries_by_schema = defaultdict(list)

    for batch in scanner.to_batches():
        for row in batch.to_pylist():
            schema_id = row["schema_id"]
            sql = row["sql"]

            if not schema_id or not sql or not sql.strip():
                continue

            queries_by_schema[str(schema_id)].append({
                "question_id": str(row["question_id"]),
                "sql": sql,
            })

    return queries_by_schema


def count_result_rows(conn: sqlite3.Connection, sql: str) -> int:
    """
    Execute a gold SQL query and count all returned rows.

    Fetching in batches avoids loading the entire result into memory.
    """

    cursor = conn.execute(sql)

    if cursor.description is None:
        return 0

    row_count = 0

    while True:
        rows = cursor.fetchmany(BATCH_SIZE)

        if not rows:
            break

        row_count += len(rows)

    return row_count


def calculate_statistics(row_counts: list[int]) -> dict:
    """Calculate descriptive statistics for successful query results."""

    if not row_counts:
        return {}

    sorted_counts = sorted(row_counts)
    n = len(sorted_counts)

    def percentile(p: float) -> int:
        """Calculate a percentile using the nearest-rank method."""
        index = max(0, math.ceil(p * n) - 1)
        return sorted_counts[index]

    return {
        "count": n,
        "mean": round(statistics.mean(row_counts), 2),
        "median": statistics.median(row_counts),
        "p90": percentile(0.90),
        "p95": percentile(0.95),
        "p99": percentile(0.99),
        "minimum": sorted_counts[0],
        "maximum": sorted_counts[-1],
        "exceeding_100": sum(count > 100 for count in row_counts),
        "exceeding_1000": sum(count > 1000 for count in row_counts),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyze SQaLe 2 gold SQL result sizes."
    )

    parser.add_argument(
        "--split",
        choices=["train", "test"],
        default="train",
        help="Dataset split to analyze (default: train).",
    )

    parser.add_argument(
        "--schemas-dir",
        type=Path,
        help="Directory containing the schema Parquet files.",
    )

    parser.add_argument(
        "--queries-dir",
        type=Path,
        help="Directory containing the query Parquet files.",
    )

    parser.add_argument(
        "--limit-schemas",
        type=int,
        help="Maximum number of schemas to process (default: all).",
    )

    parser.add_argument(
        "--limit-queries-per-schema",
        type=int,
        help="Maximum number of queries to process per schema (default: all).",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("audit_out/sqale2_result_sizes"),
        help="Directory for the analysis outputs.",
    )

    args = parser.parse_args()

    if args.split == "train":
        schemas_name = "schemas"
        queries_name = "queries"
    else:
        schemas_name = "schemas_test"
        queries_name = "queries_test"

    schemas_dir = args.schemas_dir or (
        Path("data/sqale2") / schemas_name / "data"
    )
    queries_dir = args.queries_dir or (
        Path("data/sqale2") / queries_name / "data"
    )

    if not schemas_dir.exists():
        parser.error(f"Schema directory does not exist: {schemas_dir}")

    if not queries_dir.exists():
        parser.error(f"Query directory does not exist: {queries_dir}")

    if args.limit_schemas is not None and args.limit_schemas <= 0:
        parser.error("--limit-schemas must be greater than zero.")

    if (
        args.limit_queries_per_schema is not None
        and args.limit_queries_per_schema <= 0
    ):
        parser.error("--limit-queries-per-schema must be greater than zero.")

    args.output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Split: {args.split}")
    print(f"Schema directory: {schemas_dir}")
    print(f"Query directory: {queries_dir}")

    # Load and group queries by schema.
    print("\nLoading gold SQL queries...")
    queries_by_schema = load_queries(queries_dir)

    total_queries_available = sum(
        len(queries) for queries in queries_by_schema.values()
    )

    print(f"Schemas with queries: {len(queries_by_schema):,}")
    print(f"Gold SQL queries loaded: {total_queries_available:,}")

    # Prepare the schema dataset.
    schema_dataset = ds.dataset(schemas_dir, format="parquet")
    schema_scanner = schema_dataset.scanner(
        columns=["schema_id", "full_schema", "schema_content"],
        batch_size=1,
    )

    row_counts = []
    total_attempted = 0
    total_successful = 0
    total_failed = 0
    total_empty = 0
    total_database_failures = 0
    schemas_processed = 0

    results_path = args.output_dir / "query_results.csv"

    with results_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=[
                "schema_id",
                "question_id",
                "status",
                "result_rows",
                "error",
            ],
        )
        writer.writeheader()

        for batch in schema_scanner.to_batches():
            for schema_row in batch.to_pylist():
                schema_id = str(schema_row["schema_id"])

                queries = queries_by_schema.get(schema_id)

                if not queries:
                    continue

                if (
                    args.limit_schemas is not None
                    and schemas_processed >= args.limit_schemas
                ):
                    break

                if args.limit_queries_per_schema is not None:
                    queries = queries[:args.limit_queries_per_schema]

                schemas_processed += 1
                conn = None

                try:
                    # Reconstruct the database using the official SQaLe builder.
                    conn = build_database(schema_row)

                    # Apply the same read-only restrictions used by the executor.
                    set_read_only(conn)

                except Exception as exc:
                    total_database_failures += 1

                    for query in queries:
                        total_attempted += 1
                        total_failed += 1

                        writer.writerow({
                            "schema_id": schema_id,
                            "question_id": query["question_id"],
                            "status": "database_build_failed",
                            "result_rows": "",
                            "error": str(exc),
                        })

                    if conn is not None:
                        conn.close()

                    continue

                try:
                    for query in queries:
                        total_attempted += 1

                        try:
                            result_rows = count_result_rows(
                                conn,
                                query["sql"],
                            )

                            row_counts.append(result_rows)
                            total_successful += 1

                            if result_rows == 0:
                                total_empty += 1

                            writer.writerow({
                                "schema_id": schema_id,
                                "question_id": query["question_id"],
                                "status": "success",
                                "result_rows": result_rows,
                                "error": "",
                            })

                        except sqlite3.Error as exc:
                            total_failed += 1

                            writer.writerow({
                                "schema_id": schema_id,
                                "question_id": query["question_id"],
                                "status": "execution_failed",
                                "result_rows": "",
                                "error": str(exc),
                            })

                finally:
                    conn.close()

                if schemas_processed % 100 == 0:
                    print(
                        f"Processed {schemas_processed:,} schemas | "
                        f"Successful queries: {total_successful:,} | "
                        f"Failed queries: {total_failed:,}"
                    )

            if (
                args.limit_schemas is not None
                and schemas_processed >= args.limit_schemas
            ):
                break

    # Calculate statistics for all successful executions.
    all_statistics = calculate_statistics(row_counts)

    # Also calculate statistics excluding successful empty results.
    nonempty_statistics = calculate_statistics([
        count for count in row_counts if count > 0
    ])

    summary = {
        "split": args.split,
        "schemas_processed": schemas_processed,
        "queries_attempted": total_attempted,
        "successful_queries": total_successful,
        "failed_queries": total_failed,
        "database_build_failures": total_database_failures,
        "empty_results": total_empty,
        "nonempty_results": total_successful - total_empty,
        "all_successful_results": all_statistics,
        "nonempty_successful_results": nonempty_statistics,
    }

    summary_path = args.output_dir / "summary.json"

    with summary_path.open("w", encoding="utf-8") as json_file:
        json.dump(summary, json_file, indent=4)

    print("\n" + "=" * 55)
    print("SQaLe 2 RESULT SIZE ANALYSIS")
    print("=" * 55)

    print(f"Schemas processed:       {schemas_processed:,}")
    print(f"Queries attempted:       {total_attempted:,}")
    print(f"Successful queries:      {total_successful:,}")
    print(f"Failed queries:          {total_failed:,}")
    print(f"Database build failures: {total_database_failures:,}")
    print(f"Empty results:           {total_empty:,}")

    print("\nALL SUCCESSFUL RESULTS")
    print("-" * 55)

    if all_statistics:
        for key, value in all_statistics.items():
            print(f"{key:20}: {value}")
    else:
        print("No successful query results to analyze.")

    print("\nNONEMPTY RESULTS ONLY")
    print("-" * 55)

    if nonempty_statistics:
        for key, value in nonempty_statistics.items():
            print(f"{key:20}: {value}")
    else:
        print("No nonempty query results to analyze.")

    print("\nOutput files:")
    print(f"  {summary_path}")
    print(f"  {results_path}")


if __name__ == "__main__":
    main()
