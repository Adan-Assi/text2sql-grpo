import sqlite3
from dataclasses import dataclass

MAX_RESULT_ROWS = 1000  # maximum number of rows to return in the result set

# Set up a read-only authorizer for the SQLite connection.
def _read_only_authorizer(action, arg1, arg2, db_name, source, denied_operations=None):
    """ This function is called by SQLite for each SQL operation,
        to determine if it should be allowed.

        action: the type of SQL operation (e.g., SELECT, INSERT)
        arg1: the first argument (e.g., table name)
        arg2: the second argument (e.g., column name)
        db_name: the database name
        source: the source of the SQL statement

        Returns SQLITE_OK to allow the operation, or SQLITE_DENY to block it.
        """
    allowed_actions = { # since its read-only, we only allow SELECT, READ, and FUNCTION operations
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
    }

    # Allow recursive SQL operations (e.g., recursive CTEs) if supported.
    if hasattr(sqlite3, "SQLITE_RECURSIVE"):
        allowed_actions.add(sqlite3.SQLITE_RECURSIVE)

    if action in allowed_actions:
        return sqlite3.SQLITE_OK

    # This does not block any additional SQL operations.
    # It allows the caller to distinguish a read-only violation from an ordinary SQL execution error.
    if denied_operations is not None:
        denied_operations.append({
            "action": action,
            "arg1": arg1,
            "arg2": arg2,
            "database": db_name,
            "source": source
        })

    return sqlite3.SQLITE_DENY


# Enable read-only mode for the database connection.
def set_read_only(conn: sqlite3.Connection, denied_operations: list | None = None) -> None:
    
    # Prevents modifications to the current database (e.g., INSERT, UPDATE, DELETE).
    # However, it does not prevent every operation with external side effects.
    # Example: a later VACUUM INTO 'copy.db' query can still create a new database file,
    #          and it would be allowed because the original database remains unchanged.
    conn.execute("PRAGMA query_only = ON") # sets the connection to read-only mode (changes a connection setting)

    # SQLite expects an authorizer callback that accepts exactly five arguments.
    # Our _read_only_authorizer() now accepts a sixth optional argument,
    # denied_operations, so we cannot pass it directly to SQLite.
    # Instead, this wrapper receives SQLite's five arguments and passes them
    # along with denied_operations to _read_only_authorizer().
    def authorizer(action, arg1, arg2, db_name, source):
        return _read_only_authorizer(
            action,
            arg1,
            arg2,
            db_name,
            source,
            denied_operations
        )

    # Adds a stricter restriction: SQLite checks every SQL operation before executing it.
    # Only explicitly allowed operations (SELECT, READ, FUNCTION, RECURSIVE) are permitted.
    # Any other operation is rejected before execution.
    # For example, VACUUM INTO requires a disallowed operation, so it cannot create a file.
    # If denied_operations was provided, the rejected operation is also recorded there.
    conn.set_authorizer(authorizer)


# Class used for a consistent format of execution results.
@dataclass
class ExecResult:
    """Stores the outcome of executing a SQL query."""
    success: bool # indicates whether the SQL execution was successful
    data: list[tuple] | None = None # the returned rows, or None if there are no rows to return or execution failed
    columns: list[str] | None = None # the names of the columns in the returned rows, or None if there are no rows to return or execution failed
    error: str | None = None # an error message, or None if the execution was successful


# Execute a SQL query and return an ExecResult object containing the outcome.
def execute_query(conn: sqlite3.Connection, query: str) -> ExecResult:
    try:
        cursor = conn.execute(query)

        # Execution succeeds but the statement doesn't return a result set,
        # (e.g. INSERT, UPDATE, DELETE), return a successful result without rows or columns.
        if cursor.description is None:
            return ExecResult(success=True)

        # For queries that return a result set, cursor.description contains
        # metadata about each result column, represented as a 7-item tuple:
        # (name, type_code, display_size, internal_size, precision, scale, null_ok).
        # We only need the column names, which are the first item in each tuple.
        column_names = [column[0] for column in cursor.description]

        # fetchmany(num) = fetches up to 'num' rows from the result set. If there are more than 'num' rows, it returns only the first 'num' rows.
        rows = cursor.fetchmany(MAX_RESULT_ROWS + 1)

        # The (MAX_RESULT_ROWS + 1) is to check if the result set exceeds the maximum allowed rows. If it does, we return an error.
        if len(rows) > MAX_RESULT_ROWS:
            return ExecResult(
                success=False,
                error=f"Query result exceeded the maximum allowed limit of {MAX_RESULT_ROWS} rows."
            )

        # Reaching this point means:
        # - execution succeeded, and
        # - the query returned a result set, so `rows` is a list (possibly empty).
        return ExecResult(
            success=True,
            data=rows,
            columns=column_names
        )

    except sqlite3.Error as e: # an SQLite error occurred during execution
        return ExecResult(
            success=False,
            error=str(e) # convert the error to a string for easier display and logging
            # Note: data and columns are None by default.
        )