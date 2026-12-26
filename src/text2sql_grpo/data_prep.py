"""Prepare the Spider training split under ELIGIBILITY_POLICY.md."""

import argparse
import hashlib
import json
import random
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from time import monotonic

from text2sql_grpo.executor import MAX_RESULT_ROWS, set_read_only

POLICY_VERSION = "1.0"
SEED = 42
VALIDATION_FRACTION = 0.20
TIMEOUT_SECONDS = 30
MAX_ATTEMPTS = 3
BATCH = 1000
DEFAULT_OUTPUT_DIR = "data/spider/prepared"
ENV_MARKERS = ("locked", "busy", "disk i/o", "out of memory", "unable to open",
               "disk image is malformed", "malformed database schema", "decode")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def hash_databases(database_dir, db_ids):
    """db_id -> SHA-256, or None for a missing file, so a missing file is never silently skipped."""
    paths = {d: database_dir / d / f"{d}.sqlite" for d in db_ids}
    return {d: sha256_file(p) if p.is_file() else None for d, p in paths.items()}


def positive_int(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return value


def connect_ro(db_path):
    return sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)


def open_error(db_path):
    """Return an error string if the file is not a readable SQLite database, else None."""
    try:
        conn = connect_ro(db_path)
        try:
            conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
        finally:
            conn.close()
    except sqlite3.Error as e:
        return str(e)


def classify(message, denials):
    low = message.lower()
    if denials:  # taken from the authorizer's record, not from the error text
        return "denied"
    if "interrupted" in low:
        return "timeout"
    if any(m in low for m in ENV_MARKERS):
        return "env"
    return "sql_error"


def run_once(db_path, sql):
    """One execution on a fresh connection. The result is streamed in batches and never held in memory."""
    denials, conn, start = [], None, monotonic()
    out = {"kind": "ok", "error": None, "n_rows": 0, "all_null": True}
    try:
        conn = connect_ro(db_path)
        set_read_only(conn, denials)
        deadline = start + TIMEOUT_SECONDS
        conn.set_progress_handler(lambda: int(monotonic() > deadline), 10_000)
        cursor = conn.execute(sql)
        if cursor.description is None:
            out["kind"] = "no_result_set"
        else:
            while batch := cursor.fetchmany(BATCH):
                out["n_rows"] += len(batch)
                if out["all_null"]:
                    out["all_null"] = all(c is None for row in batch for c in row)
                if out["n_rows"] > MAX_RESULT_ROWS and not out["all_null"]:
                    break
    except sqlite3.Error as e:
        out.update(kind=classify(str(e), denials), error=str(e))
    except Exception as e:
        out.update(kind="env", error=f"{type(e).__name__}: {e}")
    finally:
        if conn is not None:
            conn.close()
    out["elapsed"] = monotonic() - start
    return out


def run_gold(db_path, sql):
    """Retry rules of policy 3.2, selected by the kind of the first outcome.
    -> (verdict, reason, last outcome, metadata); verdict: ok | excluded | unresolved."""
    outcomes = [run_once(db_path, sql)]
    first = outcomes[0]["kind"]
    if first == "sql_error":
        outcomes.append(run_once(db_path, sql))
        again = outcomes[1]
        same = again["kind"] == "sql_error" and again["error"] == outcomes[0]["error"]
        verdict = ("excluded", "gold_sql_execution_error") if same else ("unresolved", "sql_error_not_reproduced")
    elif first in ("timeout", "env"):
        while outcomes[-1]["kind"] in ("timeout", "env") and len(outcomes) < MAX_ATTEMPTS:
            outcomes.append(run_once(db_path, sql))
        last = outcomes[-1]["kind"]
        if last == "ok":
            verdict = ("ok", None)
        elif last in ("timeout", "env"):
            verdict = ("unresolved", f"transient_failure_after_{MAX_ATTEMPTS}_attempts")
        else:
            verdict = ("unresolved", "inconsistent_outcomes")
    elif first == "denied":
        verdict = ("excluded", "gold_sql_not_read_only")
    elif first == "no_result_set":
        verdict = ("unresolved", "no_result_set")
    else:
        verdict = ("ok", None)
    meta = {"attempts": len(outcomes),
            "retried": len(outcomes) > 1,
            "elapsed_s": round(sum(o["elapsed"] for o in outcomes), 3),
            "error": outcomes[-1]["error"],
            "attempt_outcomes": [{"kind": o["kind"], "error": o["error"]} for o in outcomes]
            }
    return (*verdict, outcomes[-1], meta)


def process(rec, database_dir, db_checked):
    """Apply the policy to one record -> (outcome, reason, details). Precedence follows policy 3.1."""
    if not str(rec.get("question") or "").strip():
        return "excluded", "missing_question", {}
    sql = rec.get("query")
    if not str(sql or "").strip():
        return "excluded", "missing_gold_sql", {}
    db_id = rec.get("db_id")
    db_path = database_dir / str(db_id) / f"{db_id}.sqlite" if db_id else None
    if db_path is None or not db_path.is_file():
        return "excluded", "missing_database", {}
    if db_id not in db_checked:
        db_checked[db_id] = open_error(db_path)
    if db_checked[db_id]:
        return "excluded", "database_open_error", {"error": db_checked[db_id]}

    verdict, reason, out, meta = run_gold(db_path, sql)
    if verdict != "ok":
        return verdict, reason, meta
    if out["n_rows"] == 0:
        reason = "empty_result"
    elif out["all_null"]:
        reason = "all_null_result"
    elif out["n_rows"] > MAX_RESULT_ROWS:
        reason = "result_too_large"
    else:
        return "eligible", None, meta
    return "excluded", reason, meta


def split_by_database(eligible):
    """Seeded split of (index, record) pairs; a db_id never appears on both sides."""
    sizes = Counter(rec["db_id"] for _, rec in eligible)
    db_ids = sorted(sizes)
    random.Random(SEED).shuffle(db_ids)
    validation_dbs, count = set(), 0
    for db_id in db_ids:
        if count >= VALIDATION_FRACTION * len(eligible):
            break
        validation_dbs.add(db_id)
        count += sizes[db_id]
    train = [(i, r) for i, r in eligible if r["db_id"] not in validation_dbs]
    validation = [(i, r) for i, r in eligible if r["db_id"] in validation_dbs]
    return train, validation, sorted(validation_dbs)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--spider-dir", default="data/spider/spider_data")
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--limit", type=positive_int,
                        help="smoke test: process only the first N records (not a valid prepared dataset)")
    args = parser.parse_args()
    if args.limit and args.output_dir == DEFAULT_OUTPUT_DIR:
        parser.error("--limit is a smoke test; pass an explicit --output-dir instead of the default")

    root, out_dir = Path(args.spider_dir), Path(args.output_dir)
    if out_dir.exists() and any(out_dir.iterdir()):
        sys.exit(f"Refusing to write into non-empty directory: {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    source = root / "train_spider.json"
    all_records = json.loads(source.read_text(encoding="utf-8"))
    records = all_records[: args.limit]
    smoke_test = args.limit is not None
    database_dir = root / "database"
    db_ids = sorted({r["db_id"] for r in records if r.get("db_id")})

    hashes_before = hash_databases(database_dir, db_ids)
    log, eligible, excluded, unresolved, db_checked = [], [], [], [], {}
    for index, rec in enumerate(records):
        outcome, reason, details = process(rec, database_dir, db_checked)
        entry = {"record_index": index, "db_id": rec.get("db_id"), "outcome": outcome, "reason": reason, **details}
        log.append(entry)
        if outcome == "eligible":
            eligible.append((index, rec))
        else:
            (excluded if outcome == "excluded" else unresolved).append(entry)
    hashes_after = hash_databases(database_dir, db_ids)
    changed = [d for d in db_ids if hashes_before[d] != hashes_after[d]]
    failed = bool(unresolved) or bool(changed)

    summary = {
        "status": "FAILED" if failed else ("SMOKE_TEST_OK" if smoke_test else "OK"),
        "full_run": not smoke_test, "source_records": len(all_records), "processed": len(records),
        "eligible": len(eligible), "excluded": len(excluded), "unresolved": len(unresolved),
        "exclusions_by_reason": dict(Counter(e["reason"] for e in excluded)),
        "unresolved_by_reason": dict(Counter(e["reason"] for e in unresolved)),
        "samples_needing_retries": sum(e.get("retried", False) for e in log),
        "databases_unchanged": not changed, "databases_changed": changed,
        "reproducibility": {
            "policy_version": POLICY_VERSION, "sqlite_version": sqlite3.sqlite_version,
            "python_version": sys.version.split()[0], "source_file": str(source),
            "source_sha256": sha256_file(source), "seed": SEED,
            "validation_fraction": VALIDATION_FRACTION, "timeout_seconds": TIMEOUT_SECONDS,
            "max_attempts": MAX_ATTEMPTS, "max_result_rows": MAX_RESULT_ROWS, "limit": args.limit,
            "database_sha256_before": hashes_before, "database_sha256_after": hashes_after,
        },
    }
    write_jsonl(out_dir / "execution_log.jsonl", log)
    write_jsonl(out_dir / "exclusions.jsonl", excluded)
    write_jsonl(out_dir / "unresolved.jsonl", unresolved)
    if not failed:
        train, validation, validation_dbs = split_by_database(eligible)
        write_jsonl(out_dir / "train.jsonl", [r for _, r in train])
        write_jsonl(out_dir / "validation.jsonl", [r for _, r in validation])
        (out_dir / "splits.json").write_text(json.dumps({
            "train_indexes": [i for i, _ in train], "validation_indexes": [i for i, _ in validation],
            "validation_db_ids": validation_dbs}, indent=2) + "\n", encoding="utf-8")
        summary.update(train=len(train), validation=len(validation))
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(json.dumps({k: v for k, v in summary.items() if k != "reproducibility"}, indent=2))
    if smoke_test:
        print(f"SMOKE TEST: processed {len(records)} of {len(all_records)} records; "
              "this output is NOT a valid prepared dataset.", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())