# Text-to-SQL GRPO

An experimental project exploring reinforcement learning for Text-to-SQL: fine-tuning a small language model to generate SQLite queries from natural-language questions and database schemas using execution-based rewards.

## Project Overview

The goal is to investigate whether **Group Relative Policy Optimization (GRPO)** can improve a small language model's ability to translate natural-language questions into SQL.

Rather than requiring the model to reproduce the exact reference SQL, the planned reward compares the execution results of the generated and reference queries against the same database. Different SQL queries can produce equivalent results.

The project uses **Spider** as its primary dataset and SQLite as its execution environment. The selected training framework is Foresight RL Core, with direct TRL integration as a fallback if needed.

**Current status:** Spider dataset preparation is complete. SQL execution infrastructure is in progress. No GRPO training or model evaluation has been performed yet.

## How It Works

The planned pipeline consists of:

1. **Dataset preparation:** Load Spider questions, database schemas and reference SQL. Filter eligible training examples and create database-disjoint training and validation splits.
2. **SQL generation:** Provide the model with a natural-language question and the corresponding database schema.
3. **Database execution:** Execute the generated and reference SQL against the same existing SQLite database under read-only restrictions.
4. **Reward calculation:** Compare execution results rather than SQL text. SQL parsing, string matching and LLM judging are not intended to determine correctness.
5. **GRPO training:** Sample multiple responses per prompt and optimize the model using relative rewards within each group.
6. **Evaluation:** Compare the untuned base model and the fine-tuned model using execution accuracy under consistent evaluation conditions.

The reward function, result-comparison logic, task integration and training pipeline are still in development. The exact reward scale and result-equivalence rules have not yet been finalized.

## Current Progress

### Completed

- Set up the Python project and dependency management using `uv`.
- Set up Foresight RL Core locally and validated its example configuration without GPU training.
- Audited SQaLe 2 as an initial dataset candidate and selected Spider instead.
- Downloaded and prepared Spider using its original questions, reference SQL and SQLite databases.
- Audited gold SQL execution and defined training eligibility criteria.
- Created database-disjoint internal training and validation splits.
- Verified dataset preparation outputs and database integrity.
- Documented the eligibility policy and preparation results.
- Established SQLite read-only execution restrictions using URI read-only mode, `PRAGMA query_only` and an operation allowlist.

### Spider preparation results

| Metric | Result |
| --- | ---: |
| Original Spider training examples | 7,000 |
| Eligible examples | 6,695 |
| Excluded examples | 305 |
| Unresolved examples | 0 |
| Training examples | 5,292 |
| Validation examples | 1,403 |
| Training databases before splitting | 140 |
| Database overlap between internal splits | 0 |

Exclusions:

| Reason | Examples |
| --- | ---: |
| Empty result | 254 |
| Result exceeds 1,000 rows | 38 |
| All-NULL result | 10 |
| Gold SQL execution error | 3 |

The internal validation split contains approximately 21% of eligible examples. Splitting was performed by database ID to avoid sharing databases between training and validation.

The official Spider development set contains 1,034 examples across 20 databases and remains separate from the prepared internal splits. It has not been used to tune training eligibility criteria.

Phase 1 dataset preparation is complete and merged.

### In progress

- Reusable SQLite execution infrastructure for training and evaluation.
- Connection setup and read-only execution restrictions.
- Structured query execution results and result-size handling.
- Execution timeout handling.
- Adapting executor tests to the production implementation.
- Integration of SQL execution into the reward pipeline.

The executor currently targets existing SQLite database files rather than reconstructing databases from SQL statements. Connection-level read-only restrictions and result-size handling are in place. Hard execution timeouts with worker isolation are required for training rollouts and have not yet been implemented. The current query execution implementation should not be treated as a fully isolated sandbox.

### Not implemented yet

- Completed execution-based reward function.
- Finalized result-equivalence logic.
- Model prompt construction.
- Foresight task module and project-specific GRPO training configuration.
- Hard timeout enforcement for training rollouts.
- GPU training runs.
- Base-model and fine-tuned-model evaluation.

## Dataset

### Spider

Spider is the primary dataset for this project. It provides natural-language questions, database schemas, reference SQL queries and populated relational databases across multiple domains.

The project uses the original SQLite database files. Training eligibility is determined by executing reference SQL under read-only restrictions.

The initial training eligibility policy excludes examples whose reference queries:

- Fail to execute successfully.
- Return no rows.
- Return only NULL values.
- Return more than 1,000 rows.

Empty and all-NULL results are excluded from training as an initial reward-design decision, not because they are necessarily invalid SQL results. These restrictions are not automatically applied to official development evaluation.

See [Spider dataset documentation](/data/spider/README.md) and [training eligibility policy](/data/spider/ELIGIBILITY_POLICY.md) for details.

### SQaLe 2

SQaLe 2 was investigated and audited as an initial dataset candidate. Spider was selected instead. SQaLe-related audit scripts and dependencies, where present, belong to that earlier investigation and do not indicate that SQaLe 2 is the primary dataset.

## SQL Execution

The executor is designed to run both reference and model-generated SQL against existing SQLite databases.

Current execution restrictions include:

- Opening database files using SQLite URI read-only mode (`mode=ro`).
- Enabling `PRAGMA query_only = ON`.
- Allowing only the required SQLite read operations through an authorizer.
- Returning structured execution outcomes rather than propagating ordinary SQL execution errors.
- Detecting results exceeding the 1,000-row limit by fetching one additional row.

The executor does not extract SQL from model responses, compare results or assign rewards. These responsibilities belong to other components.

A cooperative SQLite progress-handler timeout is being developed. Training rollouts additionally require hard timeout enforcement through worker isolation. A progress handler alone does not guarantee a strict wall-clock limit. These mechanisms are not yet presented as completed training infrastructure.

## Technology Stack

| Component | Choice |
| --- | --- |
| Language | Python 3.12 |
| Database | SQLite via Python's `sqlite3` |
| Dataset | Spider |
| Reinforcement learning | GRPO |
| Training framework | Foresight RL Core |
| Model family (planned) | Qwen3 |
| Parameter-efficient fine-tuning (planned) | LoRA |
| Testing | pytest |
| Dependency management | uv |
| Version control | Git and GitHub |

The initial planned model is Qwen3-1.7B, with Qwen3-0.6B as a fallback. Thinking mode is planned to be disabled. Training is intended to use a single GPU, with Foresight's local GRPO backend as the primary approach and direct TRL as a fallback. Hardware fit and project-specific training behavior have not yet been verified.

## Project Structure

Main project modules:

```text
src/text2sql_grpo/
├── __init__.py
├── data_prep.py
├── executor.py
└── prompts.py
```

- `data_prep.py`: Spider dataset preparation, gold SQL eligibility filtering and database-disjoint splitting.
- `executor.py`: Controlled SQLite execution utilities for existing databases.
- `prompts.py`: Planned model prompt construction.

Other project areas include:

- [`docs/`](docs/) for design decisions, roadmap and experiment documentation.
- [`tests/`](tests/) for project tests.
- [`scripts/`](scripts/) for supporting scripts.
- [`notebooks/`](notebooks/) for exploratory analysis and dataset audits, including [`audit_dataset_split.ipynb`](notebooks/data_preparation/audit_dataset_split.ipynb), which documents the prepared Spider dataset and verifies the database-disjoint train/validation split.
- [`data/`](data/) for local datasets and generated artifacts.
- [`third_party/`](third_party/) for the local Foresight RL Core integration.

Not all local data or third-party files are necessarily tracked by Git.


## Setup

The project uses Python 3.12 and [uv](https://docs.astral.sh/uv/).

Clone the repository and install the project dependencies:

```bash
git clone https://github.com/Adan-Assi/text2sql-grpo.git
cd text2sql-grpo
uv sync
```

Activate the virtual environment if needed:

```bash
source .venv/bin/activate
```

Foresight RL Core was set up separately as a local integration under `third_party/`. Installing the root project dependencies alone should not be assumed to reproduce that integration unless the current project configuration explicitly provides it.

The Spider dataset and populated SQLite databases must be available locally to run dataset preparation or query execution against them. Prepared local data and database files are not included in the basic setup instructions.

## Testing

The project uses pytest for executor safety and execution-related tests. Existing safety tests include earlier prototype logic and are being adapted to exercise the production executor directly.

Installing pytest or running prototype tests should not be interpreted as verification of the complete reward or training pipeline.

## Evaluation and Results

The intended primary metric is execution accuracy. The planned comparison is between the untuned base model and the GRPO fine-tuned model under consistent prompting, execution and evaluation settings.

Execution-result matching is a practical signal, but does not guarantee semantic equivalence: an incorrect query can return the same result as the reference query by coincidence.

No model training or evaluation results are available yet.

## Documentation

- [Roadmap](docs/ROADMAP.md)
- [Design decisions](docs/DECISIONS.md)
- [Experiment log](docs/EXPERIMENT_LOG.md)
- [Spider dataset documentation](data/spider/README.md)
- [Spider eligibility policy](data/spider/ELIGIBILITY_POLICY.md)

This project is under active development. Phase 1 dataset preparation is complete; the current focus is SQL execution and GRPO training integration.
