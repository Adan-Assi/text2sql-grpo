# Roadmap

Last updated: 2026-12-26

This roadmap tracks the project's progress across nine phases (0–8), ordered by dependency.

- **[DECISIONS.md](DECISIONS.md):** Decisions and their reasoning.
- **[CONCEPTS.md](CONCEPTS.md):** Background concepts and explanations.
- **[EXPERIMENT_LOG.md](EXPERIMENT_LOG.md):** Experiment configurations, results, and observations.

## Status rules

| Status | Meaning |
|---|---|
| Not started | No work begun |
| In progress | Work has begun, but verification criteria are not all met |
| Blocked | Waiting on a decision or external factor |
| Done (verified) | All verification criteria met and evidence recorded |

## Overview

| Phase | Goal | Environment | Status |
|---|---|---|---|
| 0 | Project setup and framework validation | Laptop | In progress |
| 1 | Dataset preparation and validation | Laptop | Done (verified) |
| 2 | SQL execution, safety, and reward implementation | Laptop | In progress |
| 3 | Foresight task module and training configuration | Laptop | Not started |
| 4 | GPU setup, baseline evaluation, and pipeline smoke test | GPU | Not started |
| 5 | Short training run | GPU | Not started |
| 6 | Main training run | GPU | Not started |
| 7 | Final evaluation and analysis | GPU / Laptop | Not started |
| 8 | Documentation and cleanup | Laptop | In progress |

## Phase 0: Project setup and framework validation

**Status:** In progress

**Objective:** Establish the development environment and verify that the Foresight RL Core framework can run on the laptop.

**Completed:**
- Created the project repository and initial directory structure.
- Initialized the Python project using `uv`.
- Set up the virtual environment and installed initial dependencies.
- Cloned Foresight RL Core into `third_party/`.
- Installed Foresight RL Core as an editable local dependency.
- Verified that the `rl-train` CLI works inside the project environment using `uv run`.
- Successfully validated the shipped `local_example.yaml` configuration using `rl-train validate`.
- Recorded the framework commit hash: `705d8e40ee57ff91f4461cca5fb5303981123db1`.

**Remaining:**
- [ ] Review the shipped example task implementation and configuration to understand how they connect to the framework.
- [ ] Record the setup and validation results in the project documentation.

**Verification criteria:**
- Framework CLI runs inside the project environment.
- A shipped example configuration passes validation.
- Framework version and setup details are recorded.

## Phase 1: Dataset preparation and validation

**Status:** Done (verified)

**Objective:** Prepare the original Spider dataset for the initial
execution-based Text-to-SQL GRPO experiment without modifying source
questions, gold SQL, or SQLite databases.

**Completed:**
- Investigated SQaLe 2 and documented why Spider was selected instead.
- Downloaded and extracted the Spider dataset.
- Verified dataset record counts and train/dev database separation.
- Verified the availability and queryability of all 160 referenced
  train/dev databases.
- Compared database schemas with `tables.json`, including SQLite
  internal tables, and found zero mismatches.
- Recorded SHA-256 hashes for the referenced databases.
- Audited all 7,000 training gold SQL queries under read-only
  restrictions.
- Defined and documented the Spider training eligibility policy.
- Implemented and tested the dataset preparation script.
- Ran the preparation script on all 7,000 training records.
- Generated the eligible dataset, exclusion manifest, execution log,
  unresolved-sample report, database-level split, and summary.
- Independently verified record counts, database separation, and
  database integrity.

**Preparation results:**

| Metric | Count |
|---|---:|
| Source training records | 7,000 |
| Eligible records | 6,695 |
| Excluded records | 305 |
| Unresolved records | 0 |
| Training records | 5,292 |
| Internal validation records | 1,403 |

**Exclusions:**

| Reason | Count |
|---|---:|
| `empty_result` | 254 |
| `result_too_large` | 38 |
| `all_null_result` | 10 |
| `gold_sql_execution_error` | 3 |

**Output directory:** `data/spider/prepared/`

**Documentation:**
- `data/spider/README.md` – Dataset scope, preparation process, and results.
- `data/spider/ELIGIBILITY_POLICY.md` – Training eligibility and exclusion rules.
- `data/spider/AUDIT_REPORT.md` – Integrity, execution, and preparation audit findings.

**Key artifacts:**
- `train.jsonl`
- `validation.jsonl`
- `exclusions.jsonl`
- `unresolved.jsonl`
- `execution_log.jsonl`
- `splits.json`
- `summary.json`

**Verification:**
- All 7,000 source records were processed.
- Eligible, excluded, and unresolved records account for all 7,000 source records.
- No unresolved records remain.
- Training and validation splits are database-disjoint.
- All 140 training database files independently match their recorded pre-preparation SHA-256 hashes.
- The preparation summary reports `status: OK` and `full_run: true`.

**Remaining:**
- None.

## Phase 2: SQL executor and reward

**Status:** In progress

**Objective:** Implement a reliable, read-only SQL execution component and a deterministic execution-based reward function for Text-to-SQL GRPO training, using the prepared Spider dataset.

**Completed:**
- Implemented SQLite database connection and query execution utilities.
- Added read-only protections using SQLite's `query_only` setting and an authorizer allowlist.
- Set a maximum result size of 1,000 rows.
- Implemented initial executor tests covering permitted queries and prohibited operations.
- Reviewed the executor's read-only protections, including write operations, schema modifications, `ATTACH`, and other prohibited statements.

**Remaining:**
- [ ] Complete and run the executor safety tests against the current implementation.
- [ ] Verify that permitted queries work and prohibited operations are rejected.
- [ ] Ensure gold and model-generated SQL are subject to the same read-only execution restrictions.
- [ ] Ensure gold and generated SQL are executed against the same database instance for each example.
- [ ] Implement and verify appropriate execution limits, including timeout handling and protection against long-running generated queries.
- [ ] Implement SQL extraction from model completions.
- [ ] Implement result comparison and the execution-based reward function.
- [ ] Test reward behavior on representative prepared examples, including empty and non-empty results.
- [ ] Integrate the executor and reward function with the GRPO training pipeline.

**Verification criteria:**
- Valid SELECT queries execute correctly.
- Invalid SQL and prohibited operations are handled safely.
- Query execution has appropriate resource limits and timeout protections.
- Gold and generated SQL use the same database instance and execution restrictions.
- Result comparison and reward calculation are deterministic.
- Gold queries receive the expected maximum reward.
- Executor and reward tests pass without requiring a GPU.
- The executor and reward function integrate successfully with the selected GRPO training framework.

## Phase 3: Framework task module and configuration

**Status:** Not started

**Objective:** Integrate the dataset and reward function with Foresight RL Core.

**Planned work:**
- Implement the Text-to-SQL task module.
- Connect the dataset loader and reward function to the framework.
- Create training configurations.
- Support mock-reward execution for pipeline testing.

**Verification criteria:**
- Task module imports successfully on a CPU-only machine.
- Dataset loader provides data in the expected format.
- Reward function receives the required example fields.
- Training configurations pass framework validation.

## Phase 4: GPU setup and pipeline smoke test

**Status:** Not started

**Objective:** Set up the training environment, evaluate the base model, and verify the complete pipeline before a real training run.

**Planned work:**
- Set up the selected GPU environment and dependencies.
- Run baseline evaluation on the held-out evaluation set.
- Inspect base-model performance on training examples.
- Run a short mock-reward training session.
- Record runtime, memory usage, and setup details.

**Verification criteria:**
- GPU environment is operational.
- Baseline evaluation completes and results are recorded.
- Mock-reward training completes successfully.
- Training outputs and environment details are saved.

## Phase 5: Short training run

**Status:** Not started

**Objective:** Run a short training experiment with the actual reward function before committing resources to the main run.

**Planned work:**
- Run approximately 50 training steps.
- Inspect reward trends and generated SQL samples.
- Check for unstable training behavior or reward exploitation.
- Decide whether the setup is ready for the main run.

**Verification criteria:**
- Training completes successfully.
- Reward values and generated samples are inspected.
- No critical training or execution issues remain unresolved.

## Phase 6: Main training run

**Status:** Not started

**Objective:** Run the main GRPO fine-tuning experiment.

**Planned work:**
- Run the planned training configuration.
- Monitor training metrics and generated samples.
- Save checkpoints and training logs.
- Preserve the final model adapter and experiment configuration.

**Verification criteria:**
- Training completes or any interruption is documented.
- Model artifacts and logs are saved.
- Training behavior and final checkpoint are reviewed.

## Phase 7: Final evaluation and analysis

**Status:** Not started

**Objective:** Compare the fine-tuned model against the base model and analyze the results.

**Planned work:**
- Evaluate both models on the same held-out examples.
- Compare execution accuracy and SQL validity.
- Analyze common failure cases.
- Inspect whether the reward function encouraged unintended behavior.
- Generate result tables and plots.

**Verification criteria:**
- Both models are evaluated under consistent conditions.
- Evaluation results are recorded and reproducible.
- Performance differences and limitations are analyzed.
- Relevant failure cases are documented.

## Phase 8: Documentation and cleanup

**Status:** In progress

**Objective:** Prepare the repository and project documentation to clearly explain the implementation, experiments, and findings.

**Completed:**
- Updated the README to reflect the project's current direction and progress.
- Reviewed and corrected the documented project structure.

**Remaining:**
- [ ] Document the final implementation and setup instructions.
- [ ] Add experiment results and analysis to the README.
- [ ] Complete the experiment log.
- [ ] Remove outdated or unused files and documentation.
- [ ] Review dependency and licensing requirements.

**Verification criteria:**
- README accurately reflects the final project.
- Setup and reproduction instructions are documented.
- Reported results can be traced to experiment records.
- Repository structure and documentation are consistent.