
# Project Concepts and Architecture

This document is intended as a reference while developing the Text-to-SQL GRPO project. It focuses on understanding why things are structured the way they are, not just what each component does.

---

# 1. Why Do We Need a Python Package?

Our project contains several Python modules that work together to implement the Text-to-SQL system.

We could place all of them directly inside `src/`:

```text
src/
├── executor.py
├── data_prep.py
├── prompts.py
└── reward.py
```

However, as the project grows, having all modules directly inside `src/` becomes less organized, while packaging them is more useful for several reasons:

1. **Organization:** The package groups code that belongs to the same system **under one namespace.**
    This becomes increasingly useful as we add more modules.

2. **Imports:** Modules need to use functions defined in other modules.
    For example, `data_prep.py` needs functions from `executor.py`.
    With the package structure, it can import them using:

    ```python
    from text2sql_grpo.executor import execute_query
    ```

    This tells Python to:

    - find the `text2sql_grpo` package.
    - find the `executor` module inside it.
    - import the requested functions.


3. **Reusability:** The package can be installed as a Python package, allowing its modules to be imported consistently from different parts of the project.



So, we group related modules inside a package:

```text
src/
└── text2sql_grpo/
    ├── __init__.py
    ├── executor.py
    ├── data_prep.py
    ├── prompts.py
    └── reward.py
```

#### Q: Why use `src/` at all? Why not put the package directly in the project root?

#### A: The `src/` layout separates the actual installable package from other project files.

For example:

- `src/`: application code.
- `scripts/`: standalone scripts used to run experiments or tasks.
- `tests/`: automated tests.
- `docs/`: documentation.
- `reports/`: generated reports.

This separation makes the project easier to maintain and helps ensure that the package is imported from its installed location rather than accidentally from the project root.

---

# 2. Understanding the Package Modules

We're following the principle of **separation of concerns**: instead of putting all the project's logic into one large file, we divide it into components that handle different tasks.

The package:

```text
src/
└── text2sql_grpo/
    ├── __init__.py
    ├── executor.py
    ├── data_prep.py
    └── prompts.py
```

## How the modules work together

We'll use a simplified example to illustrate how the modules work together:

**Question:**

"Which salesperson generated the highest total sales?"

**Database context (`sql_context`):**

```sql
CREATE TABLE sales (
    salesperson TEXT,
    amount REAL
);

INSERT INTO sales VALUES ('Ali', 100);
INSERT INTO sales VALUES ('Sara', 250);
INSERT INTO sales VALUES ('Omar', 150);
```

**Gold SQL (`sql`):**

```sql
SELECT salesperson, SUM(amount)
FROM sales
GROUP BY salesperson
ORDER BY SUM(amount) DESC
LIMIT 1;
```

**Expected result:**

```text
Sara | 250
```
---

### A. `executor.py`: Executing SQL Safely

The executor provides reusable Python functions for executing SQL queries against existing SQLite databases.

Its responsibility is to receive a database connection and a SQL query, execute the query safely, and return the result.

### Understanding the separation of responsibilities: A restaurant analogy

To better understand how the responsibilities in our project are divided between modules, let's use a restaurant analogy:

- The **database** is the kitchen. It contains all the ingredients and resources needed to prepare an order.
- The **SQL query** is the customer's order. It specifies what information is being requested.
- The **executor** is the kitchen worker who receives the order, processes it, and returns the requested result.

However, for the restaurant to operate, someone first needs to **build the kitchen, organize it, and stock it with ingredients.** Once the kitchen is ready, workers can start receiving and processing orders.

The workers aren't responsible for building the kitchen they work in. They need access to an already-prepared kitchen so they can focus on receiving and processing orders. Similarly, the executor **isn't responsible for building the database;** its responsibility is to receive and execute SQL queries against an existing database.

This illustrates two distinct responsibilities:

- **Preparing the kitchen:** Making sure the kitchen exists, is properly organized, and has everything needed to operate.
- **Processing orders:** Receiving customers' orders, preparing what they requested, and returning the finished meals.

The same separation applies to our project:

- **Database construction:** Reconstructing and preparing the SQLite databases using SQaLe's official builder.
- **SQL execution:** Executing SQL queries against those already-constructed databases and returning the results.

This distinction helps us understand why database construction belongs to the data preparation process, while SQL execution belongs to `executor.py`.


#### 1. Building the database vs. executing SQL

Originally, our executor included a `build_database()` function that created an in-memory SQLite database from a SQL context string.

For example, the context might contain:

```sql
CREATE TABLE sales (
    salesperson TEXT,
    amount REAL
);

INSERT INTO sales VALUES ('Ali', 100);
INSERT INTO sales VALUES ('Sara', 250);
INSERT INTO sales VALUES ('Omar', 150);
````

The function used:

```
conn = sqlite3.connect(":memory:")conn.executescript(context)
```

This created an actual database and populated it with the supplied records.

That approach made sense when we thought our project needed to construct databases directly from SQL context strings.

However, our selected dataset, SQaLe 2, already provides an official database reconstruction mechanism through the `sqale` package.

We therefore use the official SQaLe builder to construct the databases instead of maintaining our own competing implementation.

**This changes the executor's responsibility:**

- Database construction belongs to the dataset preparation process.
- SQL execution belongs to the executor.

There is no need for the executor to reconstruct databases independently.

#### **2. How does the executor access the database?**

The executor receives an existing SQLite connection. Before executing queries, the caller configures the connection with the required read-only restrictions using set_read_only().

A connection is the interface Python uses to communicate with a particular SQLite database.

Conceptually:

```
set_read_only(conn)
result = execute_query(conn, query)
```

Here:

- `conn` provides access to the already-constructed database.
- `query` contains the SQL statement to execute.
- `execute_query()` runs the statement and returns its result.

The executor does not need to know how the database was originally constructed or which dataset it came from. It only needs a valid connection.


#### 3. Why does SQL execution need restrictions?

In our project, SQL queries will come from two sources:

1. Gold SQL queries supplied by Spider, which we execute during dataset preparation.
2. SQL queries generated by the language model during training.

We cannot assume that every query will be safe or return a manageable result.

For example, a generated query might attempt to:

- Insert, update, or delete records.
- Change the database structure.
- Access or attach another database.
- Return an excessively large result.
- Consume excessive processing resources.

We therefore need to restrict what queries can do.

The executor currently implements the following protections:

| Protection | Purpose |
|---|---|
| Read-only restrictions | Prevent modifications to the database. |
| SQLite authorizer | Explicitly allow permitted SQL operations and reject prohibited ones. |
| Result-size limit | Prevent excessively large query results from being returned. |

**Additional execution protection:** Time limits and hard-kill isolation for generated SQL are separate requirements that will be addressed as the training executor is developed.

These protections are important because the executor will eventually process many model-generated queries during training.


#### **4. Executing a SQL query**

Let's return to our sales example.

Suppose the database already exists and contains:

| salesperson | amount |
| ----------- | ------ |
| Ali         | 100    |
| Sara        | 250    |
| Omar        | 150    |

We want to find the salesperson with the highest total sales.

The SQL query is:

```
SELECT salesperson, SUM(amount)
FROM sales
GROUP BY salesperson
ORDER BY SUM(amount) DESC
LIMIT 1;
```

The executor receives the existing connection and the query:

```
result = execute_query(conn, query)
```

SQLite executes the query and returns:

| salesperson | SUM(amount) |
| ----------- | ----------- |
| Sara        | 250         |

The executor then packages the outcome into an `ExecResult` object.

Conceptually:

```
ExecResult(    success=True,    data=[("Sara", 250)],    columns=["salesperson", "SUM(amount)"],    error=None)
```

The result object provides a consistent way for other project components to understand what happened.

For example:

- `success=True`: The query executed successfully.
- `data`: The rows returned by SQLite.
- `columns`: The names of the result columns.
- `error`: An error message if execution failed.

An important distinction:

- A successful query returning zero rows is still a successful execution.
- A query that fails to execute is an execution failure.

We need to preserve this distinction during dataset preparation and reward computation.

#### **5. What exactly is the executor responsible for?**

The executor's responsibilities are:

1. Receive an existing SQLite database connection.
2. Apply read-only and other execution restrictions.
3. Execute a supplied SQL query.
4. Enforce resource and result-size limits.
5. Return a structured execution result.
6. Close database connections when they are no longer needed.

It does not:

- Load or filter the original dataset.
- Reconstruct databases from SQaLe 2.
- Decide which examples should be retained.
- Decide whether a generated query deserves a positive reward.

Those responsibilities belong to other project components.

**In short:** The executor does not build the kitchen. It safely processes orders using a kitchen that has already been built.

---


### B. `data_prep.py`: Preparing and Filtering the Dataset

The original Spider dataset contains 7,000 training examples. However, not all examples necessarily satisfy the requirements of our execution-based training pipeline.

The responsibility of `data_prep.py` is to apply the project's training eligibility policy, retain eligible examples, and record excluded or unresolved examples.

Unlike the previous SQaLe 2 approach, Spider already provides SQLite database files. We therefore do not need to reconstruct databases during preparation.

#### 1. Reading the dataset and locating databases

The preparation process reads the original `train_spider.json` file.

Each example contains:
- A natural-language question (`question`).
- Its gold SQL query (`query`).
- The identifier of the database it references (`db_id`).

The corresponding SQLite database is located using its `db_id`.

The original dataset records and database files are treated as source data and must remain unchanged.

#### 2. Gold SQL validation

For each example, `data_prep.py` checks whether the required fields and corresponding database are available.

It then executes the gold SQL against the original SQLite database under the project's read-only restrictions.

This is where `data_prep.py` uses functionality from `executor.py`.

The executor provides the read-only database setup and authorizer. The preparation process examines the execution outcome and result to determine whether the example satisfies the eligibility policy.

The preparation process reuses the executor's read-only setup and authorizer. It also performs result inspection according to the eligibility policy.

In particular, it must inspect the complete result while streaming rows, because the policy requires distinguishing all-NULL results from oversized results. The existing `execute_query()` result cap alone is not sufficient for this classification.


#### 3. Eligibility filtering

An example is retained only if it satisfies all the requirements in `data/spider/ELIGIBILITY_POLICY.md`.

The main requirements are:

- The question and gold SQL must be present and non-empty.
- The referenced database must exist and be readable.
- The gold SQL must execute successfully under the read-only restrictions.
- The query must produce a result set containing at least one row.
- The result must not consist entirely of NULL values.
- The result must contain no more than 1,000 rows.

Examples that fail these requirements are excluded with a corresponding reason code.

Execution failures are handled according to the policy's retry rules. If the outcome cannot be established after the permitted attempts, the example is classified as unresolved rather than automatically excluded.

Unresolved examples are reported separately and prevent preparation from completing successfully.

The original Spider examples are not manually repaired or modified.

#### 4. Creating the prepared datasets

After applying the eligibility policy, `data_prep.py` produces:

1. **Prepared training dataset:** eligible examples, retaining their original Spider fields.
2. **Exclusion manifest:** excluded examples, their original record indexes, and their primary exclusion reasons.
3. **Unresolved-sample report:** examples whose eligibility could not be established.
4. **Preparation summary:** original, eligible, excluded, and unresolved counts, including exclusion counts by reason.
5. **Internal validation split:** a split of eligible examples created by grouping on `db_id`, preventing database overlap between training and validation.
6. **Reproducibility information:** dataset checksum, SQLite version, policy version, preparation settings, and database hashes before and after preparation.

The official Spider development set (`dev.json`) is not filtered or modified by this process. It remains separate for development evaluation.

The preparation process must also verify that the original dataset and database files remain unchanged.

**The distinction between the modules:**

- `data_prep.py` applies the eligibility policy, filters training examples, creates the internal validation split, and records preparation results.
- `executor.py` provides the functionality to execute SQL safely against existing SQLite databases.
- `prompts.py` uses the prepared question and relevant database schema to construct the model's input.

---

### C. `prompts.py`: Preparing Instructions for the Language Model

After preparing the dataset, we need to construct the input that will be given to the language model.

For our sales example, we need two pieces of information:

**Question:**

```text
Which salesperson generated the highest total sales?
```

**Database schema:**

```sql
CREATE TABLE sales (
    salesperson TEXT,
    amount REAL
);
```

The `prompts.py` module combines these into a consistent instruction for the model.

For example:

```text
You are a SQL assistant.

Generate a SQL query that answers the question
using the provided SQLite database schema.

Database schema:
CREATE TABLE sales (
    salesperson TEXT,
    amount REAL
);

Question:
Which salesperson generated the highest total sales?

Return only the SQL query.
```

The model receives this prompt and generates a SQL query.

The purpose of `prompts.py` is to centralize prompt construction so that the model receives instructions in a consistent format.

---

### D. `__init__.py`: The Package Initializer

The `__init__.py` file marks the directory as a regular Python package.

It can also expose selected functions at the package level, but we do not need that for now. It can remain empty.

We can still import functions directly from their modules:

```python
from text2sql_grpo.executor import execute_query
```

---

### E. `reward.py`: Evaluating Model-Generated SQL

This module becomes important during model training.

Unlike dataset preparation, where we execute the gold SQL, during training the model generates its own SQL. We need to evaluate whether its output is correct.

For our sales example, the gold SQL returns:

| salesperson | total |
|---|---:|
| Sara | 250 |

Suppose the model generates a different query:

```sql
SELECT salesperson, SUM(amount) AS total_sales
FROM sales
GROUP BY salesperson
ORDER BY total_sales DESC
LIMIT 1;
```

Although the SQL is written differently, it produces the same result.

We can execute both queries against the same database and compare their results instead of comparing their SQL text.

If the results match, the generated query can receive a positive reward. If they differ or the generated query fails, its reward can be lower.

**The distinction between the modules:**

- `executor.py` executes SQL and returns results.
- `reward.py` uses those results to evaluate generated SQL and calculate a reward.

The exact reward rules will be developed in a later phase.

---

# 3. How Everything Fits Together

Using our sales example, the overall project flow is:

![image](media/diagram.png)


> The official Spider development set (`dev.json`) is kept separate from this process. It is not filtered during training data preparation and is reserved for development evaluation.


Each module has a separate responsibility:

| Module | Responsibility |
|---|---|
| `executor.py` | Execute SQL safely against existing SQLite databases and return structured execution results. |
| `data_prep.py` | Reconstruct databases using the official SQaLe builder, validate gold SQL, filter examples, and save the prepared datasets. |
| `prompts.py` | Construct instructions for the language model using the prepared question and database schema. |
| `reward.py` | Evaluate model-generated SQL and calculate rewards based on execution results. |
| `__init__.py` | Mark the directory as a Python package. |

---

# 4. Important Notes

- **Successful execution does not guarantee correctness.** A gold or generated query might execute successfully but still fail to answer the natural-language question accurately.

- **An empty result is not necessarily an execution failure.** A query can execute successfully and return zero rows. However, examples whose gold SQL returns an empty result are excluded from the training dataset because they do not provide a useful execution-based training signal. Evaluation examples may be handled separately.

- **Execution-based comparison has limitations.** Comparing query results requires decisions about details such as row ordering, duplicate rows, and data types. These considerations will be addressed when implementing the reward function.

- **Database availability and SQL execution are separate concerns.** Spider provides existing SQLite databases. The preparation process locates these databases and determines which training examples are eligible, while the executor handles SQL execution against existing databases.

- **Training and development evaluation use different dataset handling.** The training dataset is filtered according to the eligibility policy. The official Spider development set remains unchanged, and examples with empty or all-NULL results are not automatically excluded from evaluation.

- **Execution-based comparison has limitations.** Comparing query results requires decisions about details such as row ordering, duplicate rows, and data types. These considerations will be addressed when implementing the reward function.
