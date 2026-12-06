# Scripts

Scripts used for dataset audits and project preparation.

## Script index

| Script | Dataset | Status | Purpose |
|---|---|---|---|
| `audit_sqale2_query_types.py` | SQaLe 2 | Historical | Inspects query types in the SQaLe 2 training data. |
| `audit_sqale2_fidelity.py` | SQaLe 2 | Historical | Audits database reconstruction using the official SQaLe builder. |
| `audit_experiment_4.py` | Gretel | Legacy | Initial audit of 100 examples using streaming access and shuffle seed `42`. |
| `audit_experiment_5.py` | Gretel | Legacy | Follow-up audit of 100 examples using shuffle seed `2026`. |

The Spider integrity, gold SQL execution, result-size, and all-NULL
audits were run as diagnostic commands during dataset investigation.
Their results are documented in `data/spider/AUDIT_REPORT.md`.

The Spider preparation script will be added here after its
implementation and verification.

## Notes

- **Historical:** Retained for decisions and investigations involving
  earlier dataset candidates.
- **Legacy:** Retained for historical reference and not part of the
  current data pipeline.
- Add new scripts to the table with their dataset, status, and purpose.
